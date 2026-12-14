"""What the lights show, tried on many made-up inputs (tests/props.py).

- Every scene the engine can show, the three themes and their new looks on trial among
  them, paints numbers a light can show, for any show time, any frame step and any turn
  of the knobs; the three themes never black a light out; and a scene with a keyboard look
  draws it from the time whenever it is asked.
- The looks that must match across machines take their colours only from the show time
  and where a light is (docs/THEMES.md, "What every look keeps"; docs/MULTI_MACHINE.md, "The
  timetable rule"): the same show time gives the same colours on a fresh look, after any
  other frames, at any frame rate and whichever lights are asked for; and a slave's picture
  is the same bytes for the same settings and show time (follow.py).
- A new look on trial that fails gives way to the kept theme in that same frame
  (engine.Guarded).
- looks.py's palettes are the plain blend of their stops.

The rig themes stand a PC's twelve fans where the page's saved layout has them
(fan-layout.json in the state folder). This file points the state folder at an empty
folder of its own, so the PC's own file is never read and every theme stands its fans on
its own copy of the layout. Each property's number of tries is set low where a try draws
many frames, so the file stays near five seconds; PROPS_RUNS asks for more. The other names
here are helpers a PC's own tests import."""
import contextlib
import inspect
import io
import math
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import patch

from orchestratorgb.themes import anims, kb_looks, looks, rig
from orchestratorgb.engine import engine, state
from orchestratorgb.link import beat, follow
from orchestratorgb.map import kinds
from orchestratorgb.themes.beads import cooler_screen as rig_beads_screen
from orchestratorgb.themes.ember import cooler_screen as rig_ember_screen
from orchestratorgb.themes.firefly import cooler_screen as rig_firefly_screen
from orchestratorgb.devices.deck.controls import Dials
from orchestratorgb.engine.engine import DESK_LIGHTS, Frame, desk_hooks
from orchestratorgb.map.linkmap import STRAND_LEN
from tests.props import Gen, booleans, colours, floats, forall, ints, just, lists, one_of, sampled, steps, times, tuples


def setUpModule():
    folder = tempfile.TemporaryDirectory()
    unittest.addModuleCleanup(folder.cleanup)
    empty = patch.object(state, 'STATE_DIR', Path(folder.name))
    empty.start()
    unittest.addModuleCleanup(empty.stop)


# -- what the tries are made of ------------------------------------------------------------

# The show time on 2026-11-16 00:00 UTC: seconds since beat.EPOCH (2026-01-01). props.times()
# reaches today and the ten years after it; the beat's clock goes on to a hundred years.
SHOW_TODAY = 27_561_600.0


def show_times():
    """A show time on the beat's clock: about today's, any moment of the hundred years it
    allows (beat.SHOW_MOST), and times()'s first seconds, days, years and spots where fine
    steps are lost."""
    near = times()
    return Gen(lambda rnd: rnd.choice((near(rnd), SHOW_TODAY + rnd.uniform(-1e7, 3.2e8),
                                       rnd.uniform(0.0, float(beat.SHOW_MOST)))),
               [0.0, SHOW_TODAY, SHOW_TODAY + 0.5, float(beat.SHOW_MOST), float(beat.SHOW_MOST) - 0.001])


def knob_frames(most=6):
    """Frames as engine.run draws them: (dt, the two dials' levels 0..1, clicks turned on each
    knob, whether each was pressed, whether the keyboard is drawn this frame)."""
    level = floats(0.0, 1.0)
    clicks = one_of(just(0), just(0), ints(-40, 40))
    return lists(tuples(steps(), tuples(level, level), tuples(clicks, clicks), tuples(booleans(), booleans()),
                        booleans()), min_size=1, max_size=most)


_RANDOM = random.Random


@contextlib.contextmanager
def dice(seed):
    """Every die a scene rolls from one seed: the global stream and each stream of its own
    that it makes with random.Random(), which would seed itself from the system. The kept
    themes roll dice by design (docs/MULTI_MACHINE.md), and a try must be the same try when
    it is run again."""
    seeds = _RANDOM(seed)

    def made(*args):
        return _RANDOM(*args) if args else _RANDOM(seeds.getrandbits(64))
    saved = random.getstate()
    random.seed(seed)
    try:
        with patch.object(random, 'Random', made):
            yield
    finally:
        random.setstate(saved)


def quiet():
    """The cycle scene and a failing look say so on stdout: kept out of the test's output."""
    return contextlib.redirect_stdout(io.StringIO())


def makers():
    """{name: its class} for every scene the engine can show: anims.SCENES (the three
    themes among them), and each theme's new look on trial as `new <theme>` (rig.scene_class)."""
    out = dict(anims.SCENES)
    for theme in rig.THEMES:
        made = rig.scene_class(theme)
        if made is not None:
            out['new ' + theme] = made
    return out


SCENES = makers()
SLOTS = ('buf', 'kb', 'deck_keys', 'mouse', 'stand', 'pad', 'towers', 'rings')
SIZES = {slot: len(getattr(Frame(), slot)) for slot in SLOTS}


def play(scene, t, show, frames, dials=None):
    """Draw `scene` through `frames` (knob_frames()) as engine.run draws one: the knobs
    stepped, the frame cleared and given its show time, the fans, then each desk light, the
    keyboard only on the frames that say so (run() draws it only while something reads it).
    Yields (t, show, frame) after each."""
    frame, dials = Frame(), Dials() if dials is None else dials
    hooks = desk_hooks(scene)
    for dt, levels, turns, presses, kb in frames:
        t, show = t + dt, show + dt
        for e in (0, 1):
            if turns[e]:
                dials.turn(e, turns[e])
            if presses[e]:
                dials.press(e)
        knobs = frame.dials = dials.step(dt, levels)
        frame.clear()
        frame.show = show
        scene.render(frame, t, dt)
        for name, _, _ in DESK_LIGHTS:
            if name != 'kb' or kb:
                hooks[name](frame, t, dt, *((knobs,) if name == 'rings' else ()))
        yield t, show, frame


def not_a_light(frame):
    """The first colour in the frame that is not three finite numbers of 0 or more, as
    (list, index, colour), or None. Everything a scene paints goes out through
    engine.pack_colors, which limits a colour over 255 without changing its hue but writes
    a channel only when it is above 0: a NaN, an infinity or a number below 0 shows as a
    dark channel, which no look means."""
    for slot in SLOTS:
        lights = getattr(frame, slot)
        if len(lights) != SIZES[slot]:
            return slot, 'length', len(lights)
        for i, c in enumerate(lights):
            if len(c) != 3 or not all(math.isfinite(v) and v >= 0.0 for v in c):
                return slot, i, c
    return None


def blacked_out(frame, kb):
    """The first light of a theme's look that is sent dark at full brightness, as (list,
    index, colour), or None: every channel under 1, which engine.pack_colors sends as 0. A
    look dims and never blacks a light out, a rule for every look (docs/THEMES.md, "No light is
    blacked out to make a point"); and kb_looks.py: "the legends stay readable, so no key is
    ever left fully dark". The
    lights a scene paints: its fans, the keyboard's keys and its top bar (on frames it was
    drawn), the mouse, the stand, the pad, the dial rings and the deck's free keys."""
    lists_ = [('buf', range(SIZES['buf'])), ('mouse', range(SIZES['mouse'])), ('stand', range(SIZES['stand'])),
              ('pad', range(SIZES['pad'])), ('rings', range(SIZES['rings'])), ('deck_keys', anims.DECK_KEYS)]
    if kb:
        lists_.append(('kb', [slot for slot, _, _ in kb_looks.KEYS] + [slot for slot, _ in kb_looks.BAR]))
    for slot, lit in lists_:
        lights = getattr(frame, slot)
        for i in lit:
            if max(lights[i]) < 1.0:
                return slot, i, lights[i]
    return None


# the scenes that are the three themes, as kept and in their new looks on trial
THEME_SCENES = frozenset(name for name in SCENES if name.split()[-1] in rig.THEMES)


class SceneFrameProps(unittest.TestCase):
    """Every scene, for any start, frame steps from none to a five-second jump, and the
    knobs turned and pressed as they come: each list keeps its length and every light is a
    colour (not_a_light); and the three themes never black a light out
    (blacked_out). Four tries a scene of up to six frames each: there are sixteen scenes and a
    frame of one costs up to half a millisecond with its desk lights."""


def _frames_property(name):
    @forall(ints(0, 2**32 - 1), times(), show_times(), knob_frames(), runs=4)
    def test(self, seed, t, show, frames):
        with dice(seed), quiet():
            scene = SCENES[name]()
            for at, ((t, s, frame), (*_, kb)) in enumerate(zip(play(scene, t, show, frames), frames)):
                self.assertIsNone(not_a_light(frame), (name, 'frame', at, t, s))
                if name in THEME_SCENES:
                    self.assertIsNone(blacked_out(frame, kb), (name, 'frame', at, t, s))
    test.__name__ = 'test_every_light_of_%s_is_a_colour' % name.replace(' ', '_')
    return test


for _name in SCENES:
    _test = _frames_property(_name)
    setattr(SceneFrameProps, _test.__name__, _test)


# -- the looks that must match across machines ---------------------------------------------

HUB_IDS = ('34CD', 'AB12', '7550', '0C1E')
KINDS = (('qx', 34), ('lx', 18), ('rx', 8), ('titan', 20), ('cap', 24), ('aorus', 5), ('other', 0), ('other', 7))
CASE_PLACES = {case: tuple(places) for case, places in sorted(kinds.CASES.items())}     # every kind of case the project knows


def machines():
    """A machine's map as a master keeps its copy (rig.told_lights): up to sixteen devices of
    every kind, placed anywhere in its case (the 7000D, or the plain case for one nobody has
    drawn) or not placed, facing either way, turned any whole number of degrees, on either
    layer; now and then a case nothing here knows, which leaves every light without a place. An entry the map would refuse (an inner cooler)
    leaves its device's lights without a place, as on the machine itself."""
    def draw(rnd):
        devices, case = [], rnd.choice(sorted(CASE_PLACES))
        for n in range(rnd.randint(1, 16)):
            kind, count = rnd.choice(KINDS)
            device = {'name': f'{rnd.choice(HUB_IDS)}-{n + 1}', 'kind': kind, 'lights': count,
                      'place': None, 'facing': None, 'turn': None, 'layer': None}
            if kind not in ('aorus', 'other') and rnd.random() < 0.85:
                device.update(place=rnd.choice(CASE_PLACES[case]), facing=rnd.choice(('in', 'out')),
                              turn=rnd.randint(0, 359), layer=rnd.choice(('outer', 'inner')))
            devices.append(device)
        return {'case': case if rnd.random() < 0.9 else 'a-case-of-tomorrow', 'devices': devices}
    return Gen(draw)


def theme_looks():
    """Each theme's Look for a mapped machine (rig.py's contract), by theme."""
    out = {}
    for theme in rig.THEMES:
        made = rig._class(theme)
        if made is not None:
            out[theme] = made
    return out


LOOKS = theme_looks()


def ask(look, t, devices, chosen):
    """look.frame as rig.Machine asks it: told `chosen` only when its frame() takes it."""
    if 'chosen' in inspect.signature(look.frame).parameters:
        return look.frame(t, devices, chosen=chosen)
    return look.frame(t, devices)


def chosen_times():
    """When the theme was chosen, as the beat carries it, for a show time t: not known
    (None), some seconds before t (or a moment after it: a beat from a clock a little
    ahead), or any show time at all. As (how, number); chosen() turns it into the time."""
    return one_of(just((None, 0.0)), tuples(just('ago'), one_of(floats(0.0, 400.0), floats(-0.5, 0.0))),
                  tuples(just('at'), show_times()))


def chosen(t, how):
    kind, value = how
    return None if kind is None else t - value if kind == 'ago' else value


class LookProps(unittest.TestCase):
    """A theme's look for a mapped machine (rig.py): handed every light with its place, it
    gives colours "from the show time alone", "no memory from one frame to the next", asked by
    several threads at once each for its own devices; and none blacks a light out
    (blacked_out). Twelve tries a theme: a try makes a look (up to 8 ms for firefly's) and
    asks it for nine frames."""

    def check(self, theme, told, t, how, picks, others):
        lights, chosen_at = rig.told_lights(told), chosen(t, how)
        names = sorted({light.device for light in lights})
        asked = frozenset(name for name, pick in zip(names, picks * len(names)) if pick)
        look = LOOKS[theme](lights)
        first = ask(look, t, asked, chosen_at)
        # rig.py: a colour for each light of the devices asked (their range: RangeProps)
        count = sum(light.device in asked for light in lights)
        self.assertEqual(len(first), count, (theme, sorted(asked)))
        self.assertTrue(all(len(colour) == 3 for colour in first))
        # no light is blacked out (blacked_out): every one keeps a channel of 1 or more
        self.assertTrue(all(max(colour) >= 1.0 for colour in first), theme)
        # no memory: the same answer after any other frames, for any devices, at other times
        for dt, every, again in others:
            ask(look, max(0.0, t + dt), None if every else asked, chosen_at if again else t)
        self.assertEqual(ask(look, t, asked, chosen_at), first, theme)
        # a light's colour is its own: the same whichever other devices are asked with it, so
        # a hub's row (keeper.py) and the whole machine on the page (fan_map.py) agree
        whole = ask(look, t, None, chosen_at)
        self.assertEqual(len(whole), len(lights))
        self.assertEqual([c for light, c in zip(lights, whole) if light.device in asked], first, theme)
        # and a fresh look, made the same, says the same
        self.assertEqual(ask(LOOKS[theme](lights), t, asked, chosen_at), first, theme)

    others = lists(tuples(one_of(floats(-5.0, 5.0), floats(-1e6, 1e6)), booleans(), booleans()), max_size=5)


def _look_property(theme):
    @forall(machines(), show_times(), chosen_times(), lists(booleans(), min_size=1, max_size=8), LookProps.others, runs=12)
    def test(self, told, t, chosen, picks, others):
        self.check(theme, told, t, chosen, picks, others)
    test.__name__ = f'test_the_{theme}_look_is_the_show_time_alone_on_any_machine'
    return test


for _theme in LOOKS:
    _test = _look_property(_theme)
    setattr(LookProps, _test.__name__, _test)


class RangeProps(unittest.TestCase):
    """rig.py: frame() gives "a list of (r, g, b), numbers from 0 to 255, at full brightness",
    for any machine and show time, exactly (255.00000000000003 is over).
    Twenty tries a theme: a try makes a look and asks it at up to twelve show times."""


def _range_property(theme):
    @forall(machines(), lists(show_times(), min_size=1, max_size=12), chosen_times(), runs=20)
    def test(self, told, shows, how):
        look = LOOKS[theme](rig.told_lights(told))
        for t in shows:
            for colour in ask(look, t, None, chosen(t, how)):
                self.assertTrue(all(math.isfinite(v) and 0.0 <= v <= 255.0 for v in colour), (t, colour))
    test.__name__ = f'test_the_{theme}_look_gives_numbers_from_0_to_255'
    return test


for _theme in LOOKS:
    _test = _range_property(_theme)
    setattr(RangeProps, _test.__name__, _test)


def device(name, kind, lights, place, facing='in', turn=0, layer='outer'):
    return {'name': name, 'kind': kind, 'lights': lights, 'place': place, 'facing': facing, 'turn': turn,
            'layer': layer}


class BeadsGatherProps(unittest.TestCase):
    """The smallest map where beads' look once broke "a colour comes only from t and from
    where the light is" (rig.py): a cooler, a QX lying flat right over it (the eave) and another
    flat QX along the top. A light of that other QX asked alone was not the one the whole machine
    shows while a bead gathers (at show time 0.5 its first light was (2.9, 209.2, 252.9) alone
    and (4.5, 191.1, 252.9) in the whole machine); so beads.look.Look.frame draws the radiator's
    run whenever any of the radiator is asked. Twenty show times: a bead gathers at about two in
    five."""
    TOLD = {'case': '7000d', 'devices': [device('AB12-1', 'qx', 34, 'top-1', 'in', 16, 'inner'),
                                         device('0C1E-4', 'titan', 20, 'cpu-cap', 'in', 123),
                                         device('34CD-7', 'qx', 34, 'top-3', 'in', 79, 'inner')]}

    @forall(show_times(), runs=20)
    def test_a_radiator_fan_asked_alone_is_what_the_whole_machine_shows(self, t):
        lights = rig.told_lights(self.TOLD)
        look = LOOKS['beads'](lights)
        whole = look.frame(t)
        self.assertEqual(look.frame(t, {'AB12-1'}), [c for light, c in zip(lights, whole) if light.device == 'AB12-1'])


class MachineRowProps(unittest.TestCase):
    """rig.Machine, which lights a mapped machine and draws it on the page: its row is always
    one colour a light, and none of the three looks fails on any machine (a row a look
    cannot give is the plain picture in its place, which only `faults` would tell: rig.py).
    Eight tries: a try makes the three looks."""

    @forall(machines(), show_times(), chosen_times(), runs=8)
    def test_every_theme_lights_every_light_of_any_machine(self, told, t, how):
        lights = rig.told_lights(told)
        machine = rig.Machine(lights)
        for theme in rig.THEMES:
            row = machine.row(theme, t, None, chosen(t, how))
            self.assertEqual(len(row), len(lights), theme)
            self.assertEqual(machine.faults, {}, theme)


class ScreenPickerProps(unittest.TestCase):
    """Which picture a cooler's screen shows (rig.screen_frame): "the answer comes from its
    arguments alone", a whole number from 0 to count - 1. Each theme's own picker is asked
    directly, so a picker that fails or answers out of range is seen here and not hidden by
    the plain loop rig.screen_frame falls back to."""
    PICKERS = {'ember': rig_ember_screen, 'beads': rig_beads_screen, 'firefly': rig_firefly_screen}

    @forall(sampled(tuple(PICKERS)), show_times(), chosen_times(), booleans(), ints(1, 1000), ints(1, 60),
            lists(tuples(show_times(), chosen_times()), max_size=4), runs=150)
    def test_a_screen_picks_a_picture_it_has_from_its_arguments_alone(self, theme, t, how, own, count, rate, others):
        module = self.PICKERS[theme]
        if own:                                     # the pictures it was made for
            count, rate = module.COUNT, module.RATE
        first = module.screen_frame(t, chosen(t, how), count, rate)
        self.assertIs(type(first), int)
        self.assertTrue(0 <= first < count, (first, count))
        for other_t, other_how in others:
            module.screen_frame(other_t, chosen(other_t, other_how), count, rate)
        self.assertEqual(module.screen_frame(t, chosen(t, how), count, rate), first)


class KeyboardProps(unittest.TestCase):
    """docs/ENGINE.md: the keyboard is drawn only when something reads it, "so render_kb is
    not called every frame: a look is worked out from the time handed in and the scene's own
    state, never added up from one call to the next". Two scenes made alike are drawn through
    the same frames; one draws its keyboard every frame, the other on some of them only. Where
    both drew it, it is the same; and the scene that drew it less goes on as the other does.
    Three tries a scene that has a keyboard look: a try draws up to sixteen frames twice."""


def _keyboard_property(name):
    @forall(ints(0, 2**32 - 1), times(), show_times(), knob_frames(8), runs=3)
    def test(self, seed, t, show, frames):
        every = [(dt, levels, turns, presses, True) for dt, levels, turns, presses, _ in frames]

        def drawn(frames):
            """Each frame's fans and keyboard, from a scene made from `seed`, its dice the same
            on every run (the kept themes roll the global stream as they draw)."""
            with quiet():
                with dice(seed):
                    scene = SCENES[name]()
                with dice(seed + 1):
                    return [(frame.buf[:], frame.kb[:]) for _, _, frame in play(scene, t, show, frames)]
        for at, ((fans, kb), (fans_too, kb_too), (*_, asked)) in enumerate(zip(drawn(every), drawn(frames), frames)):
            self.assertEqual(fans, fans_too, (name, at))
            if asked:
                self.assertEqual(kb, kb_too, (name, at))
    test.__name__ = 'test_%s_draws_its_keyboard_from_the_time_whenever_it_is_asked' % name.replace(' ', '_')
    return test


for _name, _made in SCENES.items():
    if 'render_kb' in dir(_made):
        _test = _keyboard_property(_name)
        setattr(KeyboardProps, _test.__name__, _test)


# The kept ember's and firefly's keyboards read their scene's own state, which rolls its dice at
# each start, so two engines would show two keyboards. docs/THEMES.md ("A look that must
# match across machines ...") records it as known: "One engine draws the one keyboard, so
# nothing shows it". They are left out of KeyboardEnginesProps.
KEPT_STATE = ('ember', 'firefly')


def _engines_property(name):
    @forall(ints(0, 2**31), ints(0, 2**31), show_times(), sampled((1.0, 2.5)), times(), runs=2)
    def test(self, one, two, show, dt, other_t):
        frames = [(dt, (1.0, 0.5), (0, 0), (False, False), True)] * int(150 / dt)

        def keyboards(seed, t):
            with quiet():
                with dice(seed):
                    scene = SCENES[name]()
                with dice(seed):
                    return [frame.kb[:] for _, _, frame in play(scene, t, show, frames)]
        own_t = other_t if name.startswith('new ') else 0.0     # kept beads' keyboard goes by t itself
        for at, (a, b) in enumerate(zip(keyboards(one, 0.0), keyboards(two + (one == two), own_t))):
            self.assertEqual(a, b, (name, 'frame', at))
    test.__name__ = 'test_two_engines_show_the_same_%s_keyboard' % name.replace(' ', '_')
    return test


def _fans_property(theme):
    made = rig.scene_class(theme)

    @forall(show_times(), lists(steps(), min_size=1, max_size=7), times(), times(), runs=5)
    def test(self, chosen, dts, t, other_t):
        def draw(scene, frame, t, show, dt):
            frame.clear()
            frame.show = show
            scene.render(frame, t, dt)
            return frame.buf[:]
        long_way, frame = made(), Frame()               # frame.dials stays empty: no knobs
        draw(long_way, frame, t, chosen, 0.0)            # its first frame: the moment it was chosen
        show = chosen
        for dt in dts:
            t, show = t + dt, show + dt
            fans = draw(long_way, frame, t, show, dt)
        straight = made()
        other = Frame()
        draw(straight, other, other_t, chosen, 0.0)
        self.assertEqual(draw(straight, other, other_t + 1.0, show, show - chosen), fans, (theme, show))
    test.__name__ = f'test_the_new_{theme}_fans_are_the_show_time_alone'
    return test


# -- what the looks share (looks.py) ------------------------------------------------------

def plain_palette(stops, t):
    """make_palette by hand: t clamped to 0..1 (a NaN counts as above 1), the first segment
    that ends at or past t, a + (b - a) * f a channel; past the last stop, the last colour."""
    t = 0.0 if t < 0.0 else t if t <= 1.0 else 1.0
    for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
        if t <= t1:
            f = (t - t0) / (t1 - t0) if t1 > t0 else 0.0
            return tuple(a + (b - a) * f for a, b in zip(c0, c1))
    return stops[-1][1]


def stops():
    """A palette's stops, (t, (r, g, b)): two to eight, going up as every palette here does,
    or in any order, with stops at the same t now and then."""
    stop = tuples(floats(0.0, 1.0), colours())
    return lists(stop, min_size=2, max_size=8).map(lambda found: (found, sorted(found, key=lambda s: s[0])))


class LooksProps(unittest.TestCase):
    """looks.py, which every look draws with. make_palette: "t is clamped to 0..1 and the
    color interpolated linearly between the stops around it", "the arithmetic per call is the
    same as the plain `a + (b - a) * f` per channel, so the colors are exactly the same". hashf:
    "A number in [0, 1) from two integers, the same on every run". flash: "0..1..0 over
    `length` s ... 0 up to age 0 and from `length` on", with a window "the mean of 4 samples".
    toward: "c blended toward target by w (clamped to 0..1)"."""

    @forall(stops(), booleans(), lists(floats(-2.0, 3.0, nan=True, inf=True), min_size=1, max_size=8), runs=300)
    def test_a_palette_is_the_plain_blend_of_its_stops(self, made, up, ts):
        found = made[1] if up else made[0]
        pal = looks.make_palette(found)
        for t in ts:
            self.assertEqual(pal(t), plain_palette(found, t), (found, t))


# -- a slave's picture (follow.py) ----------------------------------------------------------

FOLLOWED = ('ember', 'beads', 'firefly', 'theme', 'a-theme-from-next-year')


def told(theme, at, brightness=1.0, warp=False, colour=(0, 0, 0), picture=None):
    """The master's settings as a beat carries them (beat.SETTINGS)."""
    out = {'theme': theme, 'theme_at': at, 'brightness': brightness, 'warp': warp, 'warp_colour': colour,
           'warp_turn': 0, 'version': '1.0.0'}
    if picture is not None:
        out['warp_picture'] = picture
    return out


def settings():
    return tuples(sampled(FOLLOWED), show_times(), floats(0.0, 1.0), booleans(), colours(),
                  one_of(just(None), show_times())).map(lambda v: told(*v))


def held_runs():
    """The fans a slave holds in Time Warp, ((first light, how many), ...), within 60 lights."""
    return lists(tuples(ints(0, 59), ints(0, 34)), max_size=3).map(
        lambda runs: tuple((first, min(n, 60 - first)) for first, n in runs))


def told_look(theme, show, count, chosen):
    """A machine's own look as picture() hands it in (rig.row_of): one that is told when its
    theme was chosen and begins with it, which plain() never reads."""
    return follow.plain(theme, show - chosen, count)


# what a picture kept for one set of arguments may differ in from another's, one at a time
NEAR = ('warp_picture', 'theme_at', 'theme', 'held', 'count', 'made_up')


class FollowPictureProps(unittest.TestCase):
    """follow.py: "a light's colour comes only from the show time, the settings and where the
    light is in the row. No dice and no memory between frames"; "Pure: no network, no device,
    no clock of its own"; and still(): "The same arguments give the same bytes, always". A
    picture held for Time Warp is kept (picture's `kept`) by everything it is made from: the
    pictures kept first are for other settings, and for these settings with one thing changed
    (NEAR), with plain() or with a look of the machine's own (told_look)."""

    @forall(settings(), one_of(just(None), settings()), show_times(), ints(0, 60), one_of(just(None), floats(0.0, 1.0)),
            held_runs(), booleans(), lists(tuples(settings(), show_times()), max_size=3), booleans(),
            lists(tuples(sampled(NEAR), show_times(), sampled(FOLLOWED), held_runs()), max_size=4), runs=150)
    def test_the_same_settings_and_show_time_give_the_same_bytes(self, now, before, show, count, brightness, held,
                                                                   made_up, others, own, near):
        row_of = told_look if own else follow.plain
        first = follow.picture(now, before, show, count, brightness, row_of, held, made_up)
        self.assertEqual(len(first), 3 * count)
        kept = {}
        for other, at in others:                   # pictures kept from other settings change nothing
            follow.picture(other, None, at, count, row_of=row_of, held=held, made_up=made_up, kept=kept)
        for field, at, theme, runs in near:        # nor do those of these settings with one thing changed
            changed, n, h, m = dict(now), count, held, made_up
            if field in ('warp_picture', 'theme_at'):
                changed[field] = at
            elif field == 'theme':
                changed['theme'] = theme
            elif field == 'held':
                h = runs
            elif field == 'count':
                n = count + 1
            else:
                m = not made_up
            follow.picture(changed, before, show, n, brightness, row_of, h, m, kept)
        for _ in range(2):
            self.assertEqual(follow.picture(now, before, show, count, brightness, row_of, held, made_up, kept), first)


def changes(gap_lo, most=3):
    """The master's theme changes: (themes, when the first was chosen, the gap before each
    next one, the delay each reached a slave after it was chosen, a second slave's delays).
    The gaps fall in each of the stretches that act differently: before the change before
    could begin to show (follow.ROLL), while it fades (follow.FADE), and after; none shorter
    than `gap_lo`. A beat brings a change within half a second (follow.py), and a slave hears
    each change before it would begin to show (within follow.ROLL)."""
    roll, fade = follow.ROLL, follow.ROLL + follow.FADE
    bands = [floats(max(lo, gap_lo), hi) for lo, hi in ((0.01, roll), (roll, fade), (fade, fade + 1.5)) if hi > gap_lo]
    late = floats(0.0, follow.ROLL - 1e-6)
    return tuples(lists(sampled(FOLLOWED), min_size=2, max_size=most), show_times(),
                  lists(one_of(*bands), min_size=most, max_size=most),
                  lists(late, min_size=most, max_size=most), lists(late, min_size=most, max_size=most))


# three themes whose plain pictures differ (beads, 'theme' and a theme the slave does not know share one)
DISTINCT = ('ember', 'firefly', 'beads')


def deciding_changes():
    """Three changes where follow.Following.take's rule decides what a slave fades from: the
    third chosen within ROLL of the second, and two slaves hearing it on either side of the
    moment the second would begin to show (one before, one after, either way round), each
    0.01 s clear of it. The first two from themes whose pictures differ, so it shows. In the
    shape changes() gives."""
    roll = follow.ROLL

    def made(first, second, third, start, g2, g3, near, far, d1, d2, swap):
        early = near * (roll - g3 - 0.01)                       # heard before the second began to show
        late = roll - g3 + 0.01 + far * (g3 - 0.02 - 1e-6)      # after it, before the third would
        one, two = [d1[0], d1[1], early], [d2[0], d2[1], late]
        return [first, second, third], start, [0.0, g2, g3], *((two, one) if swap else (one, two))
    late = floats(0.0, roll - 1e-6)
    return tuples(sampled(DISTINCT), sampled(DISTINCT), sampled(FOLLOWED), show_times(), floats(0.01, 3.0),
                  floats(0.021, roll - 0.02), floats(0.0, 1.0), floats(0.0, 1.0), tuples(late, late),
                  tuples(late, late), booleans()).filter(lambda v: v[0] != v[1]).map(lambda v: made(*v))


def quick_changes():
    """Three changes that catch a slave in a fade: the third chosen while the second fades in
    (0.05 to 0.4 s after it began to show) and heard within a tenth of a second, the first two
    from themes whose pictures differ. In the shape changes() gives."""
    roll, soon = follow.ROLL, floats(0.0, follow.ROLL - 1e-6)
    return tuples(sampled(DISTINCT), sampled(DISTINCT), sampled(FOLLOWED), show_times(), floats(0.01, 3.0),
                  floats(roll + 0.05, roll + 0.4), tuples(soon, soon, floats(0.0, 0.1))
                  ).filter(lambda v: v[0] != v[1]).map(lambda v: ([v[0], v[1], v[2]], v[3], [0.0, v[4], v[5]],
                                                                   list(v[6]), None))


def schedule(themes, start, gaps, delays):
    """[(arrival, settings)] in the order a slave hears them: beats come in order on one line."""
    out, at, heard = [], start, -math.inf
    for n, theme in enumerate(themes):
        if n:
            at += gaps[n]
        heard = max(heard, at + delays[n])
        out.append((heard, told(theme, at, 0.8)))
    return out


def watch(heard, shows, count):
    """What a slave shows at each of `shows`, hearing `heard` [(arrival, settings)] as they
    come: [(how many changes it has heard, its row's bytes)]."""
    slave, queue, out = follow.Following(), list(heard), []
    for show in shows:
        while queue and queue[0][0] <= show:
            slave.take(queue[0][1], queue[0][0])
            queue.pop(0)
        out.append((len(heard) - len(queue), slave.frame(show, count)))
    return out


def fade_bound(themes, a, b, dt, count, k, fading=1):
    """How far a slave's light may move from show time a to b: as far as any theme's own
    picture moved it, plus what each fade's curve adds: smoothstep rises at most 1.5 times
    as fast as its argument, which runs over follow.FADE, so at most 1.5 * dt / FADE of the
    largest difference (255) for each of the `fading` fades in motion between a and b (a
    change replaced while it still fades goes on under the next one's fade, as on the
    master's fans, so two can move at once), times the brightness, and one for the rounding
    to bytes. A step, a light leaving the mix it showed, is no fade's: it fails this
    however many fade."""
    own = [0.0] * (3 * count)
    for theme in set(themes):
        for i, (x, y) in enumerate(zip(follow.plain(theme, a, count), follow.plain(theme, b, count))):
            for c in range(3):
                own[3 * i + c] = max(own[3 * i + c], abs(x[c] - y[c]) * k)
    return [o + max(1, fading) * 1.5 * dt / follow.FADE * 255.0 * k + 1.0 + 1e-9 for o in own]


def fading(chosen, a, b):
    """How many changes chosen at `chosen` fade at some moment between show times a and b."""
    return sum(1 for at in chosen if at + follow.ROLL < b and at + follow.ROLL + follow.FADE > a)


# -- the change of theme on this PC (engine.Switch) -----------------------------------------

class Still:
    """A scene whose every light stands still in a colour of its own, made up from a seed:
    whatever moves while it is switched to or from is the switch."""

    def __init__(self, seed):
        rnd = _RANDOM(seed)

        def some(n):
            return [(rnd.uniform(0, 255), rnd.uniform(0, 255), rnd.uniform(0, 255)) for _ in range(n)]
        self.lights = {slot: some(SIZES[slot]) for slot in SLOTS}

    def render(self, frame, t, dt):
        frame.buf[:] = self.lights['buf']

    def _desk(self, slot, frame):
        getattr(frame, slot)[:] = self.lights[slot]

    def render_kb(self, frame, t, dt):
        self._desk('kb', frame)

    def render_mouse(self, frame, t, dt):
        self._desk('mouse', frame)

    def render_stand(self, frame, t, dt):
        self._desk('stand', frame)

    def render_pad(self, frame, t, dt):
        self._desk('pad', frame)

    def render_towers(self, frame, t, dt):
        self._desk('towers', frame)

    def render_rings(self, frame, t, dt, dials):
        self._desk('rings', frame)

    def render_deck(self, frame, t, dt):
        for k in anims.DECK_KEYS:
            frame.deck_keys[k] = self.lights['deck_keys'][k]


def switching(scenes, presses, dts, start):
    """The frames of a run of theme switches as engine.run makes them: scenes[0] from the
    start, scenes[n] pressed in at frame presses[n - 1]. Yields (now, copies of the lights
    as shown, the show times of the presses so far)."""
    frame, dials = Frame(), Dials()
    scene, hooks, switch, pressed = scenes[0], desk_hooks(scenes[0]), None, []
    now = start
    for k, dt in enumerate(dts):
        now += dt
        if k in presses:
            switch = engine.Switch(scene, hooks, now, switch)
            scene = scenes[len(pressed) + 1]
            hooks = desk_hooks(scene)
            pressed.append(now)
        knobs = frame.dials = dials.step(dt, (1.0, 0.5))
        frame.clear()
        frame.show = now
        scene.render(frame, now, dt)
        if switch is not None and switch.over(now):
            switch = None
        if switch is not None:
            switch.fans(frame, now, dt, now)
        for name, _, _ in DESK_LIGHTS:
            args = (knobs,) if name == 'rings' else ()
            hooks[name](frame, now, dt, *args)
            if switch is not None:
                switch.light(frame, name, now, dt, now, *args)
        yield now, {slot: [tuple(c) for c in getattr(frame, slot)] for slot in SLOTS}, list(pressed)


FADES = {'buf': engine.FADE_S, 'kb': engine.DESK_FADE_S, 'mouse': engine.DESK_FADE_S, 'stand': engine.DESK_FADE_S,
         'pad': engine.DESK_FADE_S, 'towers': engine.DESK_FADE_S, 'rings': engine.DESK_FADE_S}


def press_runs(step=steps()):
    """A run of switches: the scenes' seeds, the frames' steps, at which frames a theme key is
    pressed (any of them, the first frame too, presses frames apart or on frames in a row),
    and when the run starts."""
    def run(seeds, dts, keys, start):
        return seeds, dts, sorted({k for k in keys if k < len(dts)}), start
    return tuples(lists(ints(0, 2**31), min_size=4, max_size=4), lists(step, min_size=2, max_size=40),
                  lists(ints(0, 39), min_size=1, max_size=3), times()).map(lambda v: run(*v))


def folded(scenes, pressed, now):
    """{slot: its lights} `now`, worked out the plain way: scenes[0] from the start, and each
    press (pressed[n], which chose scenes[n + 1]) fading its scene over the whole mix under it,
    press after press, each light by its own delay and its own length. The deck's keys are left
    out: they turn through a painter."""
    out = {}
    for slot, fade in FADES.items():
        delays = engine._LED_DELAY if slot == 'buf' else [engine.SWITCH_DELAYS[slot]] * SIZES[slot]
        mix = list(scenes[0].lights[slot])
        for n, at in enumerate(pressed):
            new = scenes[n + 1].lights[slot]
            for i, delay in enumerate(delays):
                x = (now - at - delay) / fade
                if x >= 1.0:
                    mix[i] = new[i]
                elif x > 0.0:
                    x = x * x * (3 - 2 * x)
                    mix[i] = tuple(a * (1.0 - x) + b * x for a, b in zip(mix[i], new[i]))
        out[slot] = mix
    return out


class Counted(Still):
    """A Still scene that counts how often each of its hooks is asked."""

    def __init__(self, seed):
        super().__init__(seed)
        self.asked = dict.fromkeys(SLOTS, 0)

    def render(self, frame, t, dt):
        self.asked['buf'] += 1
        super().render(frame, t, dt)

    def _desk(self, slot, frame):
        self.asked[slot] += 1
        super()._desk(slot, frame)

    def render_deck(self, frame, t, dt):
        self.asked['deck_keys'] += 1
        super().render_deck(frame, t, dt)


def choosing(seeds, chosen, dts, start):
    """The frames of a run of theme switches as engine.run makes them, between themes that go
    by their number: theme 0 from the start, and chosen[k] chosen at frame k. A theme chosen
    while its scene still fades out under a switch comes back as that scene (Switch.still),
    any other is made new (a Counted of its theme's seed). Yields (now, copies of the lights
    as shown, the scene shown, every scene made so far as (theme, scene), the presses so far
    as (when, theme), and when each scene was last left, by its id)."""
    frame, dials = Frame(), Dials()
    made, pressed, left_at = [(0, Counted(seeds[0]))], [], {}
    theme, scene, switch = 0, made[0][1], None
    hooks = desk_hooks(scene)
    now = start
    for k, dt in enumerate(dts):
        now += dt
        if chosen.get(k, theme) != theme:
            left, left_hooks, left_theme = scene, hooks, theme
            left_at[id(left)] = now
            theme = chosen[k]
            scene = None if switch is None else switch.still(theme, now)
            if scene is None:
                scene = Counted(seeds[theme])
                made.append((theme, scene))
            switch = engine.Switch(left, left_hooks, now, switch, scene, left_theme)
            hooks = desk_hooks(scene)
            pressed.append((now, theme))
        knobs = frame.dials = dials.step(dt, (1.0, 0.5))
        frame.clear()
        frame.show = now
        scene.render(frame, now, dt)
        if switch is not None and switch.over(now):
            switch = None
        if switch is not None:
            switch.fans(frame, now, dt, now)
        for name, _, _ in DESK_LIGHTS:
            args = (knobs,) if name == 'rings' else ()
            hooks[name](frame, now, dt, *args)
            if switch is not None:
                switch.light(frame, name, now, dt, now, *args)
        yield (now, {slot: [tuple(c) for c in getattr(frame, slot)] for slot in SLOTS}, scene, list(made),
               list(pressed), dict(left_at))


def mashes():
    """Theme keys pressed fast: (the three themes' seeds, {frame: the theme chosen at it}, the
    frames' steps, when it starts). Up to twenty-four presses a frame or a few apart, at 95 or
    36 frames a second, then two and a half seconds for every fade to run out."""
    def run(seeds, gaps, themes, dt, start):
        chosen, k = {}, 0
        for gap, theme in zip(gaps, themes):
            k += gap
            chosen[k] = theme
        return seeds, chosen, [dt] * (k + 1 + round(2.5 / dt)), start
    return tuples(lists(ints(0, 2**31), min_size=3, max_size=3), lists(ints(1, 12), min_size=2, max_size=24),
                  lists(ints(0, 2), min_size=24, max_size=24), sampled((1 / 95, 1 / 36)), times()).map(lambda v: run(*v))


class SwitchSharesProps(unittest.TestCase):
    """engine.Switch: "However many presses still fade, each scene that still shows is drawn once
    a frame, and a light is each scene's share of it ... which is the same light as fading each
    press over the mix under it. So a frame costs what the scenes that show cost, not what the
    presses were." Between still scenes, so that all that moves is the switch."""

    @forall(press_runs(), runs=30)
    def test_a_light_is_what_fading_each_press_over_the_mix_under_it_gives(self, run):
        seeds, dts, presses, start = run
        dts = dts + [1 / 36] * 72
        scenes = [Still(seed) for seed in seeds[:len(presses) + 1]]
        for now, shown, pressed in switching(scenes, presses, dts, start):
            want = folded(scenes, pressed, now)
            for slot in FADES:
                for i, (a, b) in enumerate(zip(shown[slot], want[slot])):
                    for c in range(3):
                        self.assertAlmostEqual(a[c], b[c], delta=1e-9, msg=(slot, i, now - start, pressed))

    @forall(mashes(), runs=8)
    def test_keys_pressed_fast_draw_each_theme_once_a_frame_and_the_same_lights(self, run):
        """A theme chosen again while it still fades out is the scene it was: so however fast the
        keys go there is one scene a theme at most, each asked for its fans once a frame and for a
        desk light once at most, and the lights are what a scene made new at every press would
        have shown (the themes stand still here: a theme's scene shows the same, new or not). A
        scene is drawn while it is shown, and for engine.SWITCH_S after it was last left, and not
        a frame longer: which scenes those are is worked out here from the presses alone."""
        seeds, chosen, dts, start = run
        before, frames = {}, 0
        stills = [Still(seed) for seed in seeds]        # what a scene of each theme shows, new or not
        for now, shown, scene, made, pressed, left_at in choosing(seeds, chosen, dts, start):
            frames += 1
            live = [s for theme, s in made if s is scene or now - left_at.get(id(s), -math.inf) < engine.SWITCH_S]
            themes = {id(s): theme for theme, s in made}
            self.assertEqual(len(live), len({themes[id(s)] for s in live}), 'Two scenes of one theme are drawn at once')
            for theme, s in made:
                asked = dict(s.asked)
                was = before.get(id(s), dict.fromkeys(SLOTS, 0))
                self.assertEqual(asked['buf'] - was['buf'], 1 if any(s is x for x in live) else 0, (theme, now - start))
                for slot in SLOTS:
                    self.assertLessEqual(asked[slot] - was[slot], 1, (slot, theme, now - start))
                before[id(s)] = asked
            if frames % 7 and frames - 1 not in chosen:    # the lights: at each press, and one frame in seven
                continue
            fading = [(at, theme) for at, theme in pressed if now - at < 2 * engine.SWITCH_S]
            under = pressed[len(pressed) - len(fading) - 1][1] if len(fading) < len(pressed) else 0
            anew = [stills[under]] + [stills[theme] for _, theme in fading]
            want = folded(anew, [at for at, _ in fading], now)
            for slot in FADES:
                for i, (a, b) in enumerate(zip(shown[slot], want[slot])):
                    for c in range(3):
                        self.assertAlmostEqual(a[c], b[c], delta=1e-9, msg=(slot, i, now - start, pressed))
        self.assertLessEqual(len(made), 1 + len(pressed))

    def test_a_theme_gone_from_the_lights_is_made_new_and_one_still_fading_comes_back(self):
        seeds = [1, 2, 3]
        dt = 1 / 36
        gone = round(engine.SWITCH_S / dt) + 2          # frames until a switch is over
        chosen = {5: 1, 10: 0, 10 + gone: 1, 10 + 2 * gone: 0}
        rows = list(choosing(seeds, chosen, [dt] * (12 + 2 * gone), 50.0))
        made = rows[-1][3]
        # theme 0 at the start, theme 1 at frame 5, theme 0 again at frame 10 while it still fades
        # out: the same scene. Then each after the switch before it was over: made new.
        self.assertEqual([theme for theme, _ in made], [0, 1, 1, 0])
        self.assertIs(rows[10][2], made[0][1])
        self.assertIsNot(rows[10 + gone][2], made[1][1])
        self.assertIsNot(rows[-1][2], made[0][1])

    def test_a_theme_gone_while_the_keys_went_on_is_made_new_and_drawn_no_longer(self):
        """Theme 0 is left, and the keys go on between the other two for three seconds: every
        press of those finds its theme still fading out, and theme 0's scene is gone a switch
        after it was left though a switch has faded ever since. Chosen then, it is made new."""
        dt = 1 / 36
        chosen = {4 + 10 * n: 1 + n % 2 for n in range(11)}     # a press every 0.28 s: themes 1 and 2 by turns
        last = max(chosen)
        chosen[last + 10] = 0
        first, drawn_at = None, []
        for now, _, scene, made, pressed, left_at in choosing([1, 2, 3], chosen, [dt] * (last + 40), 80.0):
            first = first or made[0][1]
            drawn_at.append((now, first.asked['buf']))
        self.assertEqual([theme for theme, _ in made], [0, 1, 2, 0], 'Themes 1 and 2 came back each time; theme 0 was made anew')
        left = 80.0 + 5 * dt                                    # when theme 0 was left (frame 4, the fifth)
        after = [count for now, count in drawn_at if now - left >= engine.SWITCH_S]
        self.assertGreater(len(after), 60)
        self.assertEqual(len(set(after)), 1, 'The scene that was left is drawn no longer once its switch is over')

    def test_a_scene_left_finds_the_fans_in_its_frame_as_they_showed_with_it_on_top(self):
        """A desk hook may read the fans from its frame. While its scene is shown they are the fans
        as they show; once it is left they are its own over the scenes left before it, press after
        press, as if no key had been pressed since (engine.Switch._desk)."""
        found = {}

        class Peeks(Still):
            def render_kb(self, frame, t, dt):
                found[self.n] = list(frame.buf)
                super().render_kb(frame, t, dt)
        dt = 1 / 36
        scenes = [Peeks(seed) for seed in (5, 6, 7, 8)]
        for n, scene in enumerate(scenes):
            scene.n = n
        looked = 0
        for now, shown, pressed in switching(scenes, {4, 14, 22}, [dt] * 60, 30.0):
            for n, fans in found.items():
                want = folded(scenes[:n + 1], pressed[:n], now)['buf']
                looked += n < len(pressed)
                for i, (a, b) in enumerate(zip(fans, want)):
                    for c in range(3):
                        self.assertAlmostEqual(a[c], b[c], delta=1e-9, msg=(n, i, now - 30.0, pressed))
            found.clear()
        self.assertGreater(looked, 40, 'Scenes that were left were asked for their keyboards')


class BroughtBackTests(unittest.TestCase):
    """What engine.run() knows a scene by while it fades out (engine.scene_key), and a new look
    on trial being told that it was chosen again (engine.Guarded.chosen_again)."""

    def test_a_scene_is_known_by_its_theme_its_look_and_what_it_is_made_from(self):
        class Kept:
            pass

        class One:
            pass

        class Two:
            pass
        self.assertEqual(engine.scene_key('ember', False, Kept), ('ember', False, Kept))
        with patch.object(rig, 'scene_class', return_value=One):
            first = engine.scene_key('ember', True, Kept)
        with patch.object(rig, 'scene_class', return_value=Two):      # its file was read again, and had changed
            again = engine.scene_key('ember', True, Kept)
        self.assertEqual(first, ('ember', True, One))
        self.assertNotEqual(first, again)
        with patch.object(rig, 'scene_class', side_effect=SyntaxError('its file does not load')):
            self.assertIsNone(engine.scene_key('ember', True, Kept))
        switch = engine.Switch(Still(1), {}, 10.0, None, Still(2), None)
        self.assertIsNone(switch.still(None, 10.5), 'No scene is known by None')

    def test_a_new_look_is_told_it_was_chosen_again_inside_its_guard(self):
        told, fell = [], []

        class Takes(Still):
            def chosen_again(self):
                told.append(self)

        class Raises(Still):
            def chosen_again(self):
                raise ZeroDivisionError('as it was told')
        with contextlib.redirect_stdout(io.StringIO()):
            plain = engine.Guarded(Still(1), lambda: Still(9), 'ember')
            plain.chosen_again()                                        # a look that has none: nothing happens
            takes = engine.Guarded(Takes(2), lambda: Still(9), 'ember')
            takes.chosen_again()
            raises = engine.Guarded(Raises(3), lambda: Still(9), 'ember', lambda name, why: fell.append((name, why)))
            raises.chosen_again()
        self.assertIsNone(plain.failed)
        self.assertEqual(told, [takes.scene])
        self.assertIn('as it was told', raises.failed)
        self.assertEqual([name for name, _ in fell], ['ember'])
        frame = Frame()
        raises.render(frame, 0.0, 0.0)
        self.assertEqual(frame.buf, Still(9).lights['buf'], 'The kept theme shows from then on')


class Painted:
    """An old scene for a switch's fans and crossfade: every fan light a colour from a seed."""

    def __init__(self, seed):
        rnd = _RANDOM(seed)
        self.buf = [(rnd.uniform(0, 255), rnd.uniform(0, 255), rnd.uniform(0, 255)) for _ in range(STRAND_LEN)]

    def render(self, frame, t, dt):
        frame.buf[:] = self.buf


# -- a new look on trial (engine.Guarded, engine.trial_scene) ------------------------------

class Breaks(Still):
    """A new look on trial whose hook `where` ('fans' or a desk light) raises on frame `at`."""

    def __init__(self, seed, where, at):
        super().__init__(seed)
        self.where, self.at, self.frame = where, at, -1

    def render(self, frame, t, dt):
        self.frame += 1
        if self.where == 'fans' and self.frame == self.at:
            raise ZeroDivisionError('its fans broke')
        super().render(frame, t, dt)

    def _desk(self, slot, frame):
        name = {'deck_keys': 'deck'}.get(slot, slot)
        if self.where == name and self.frame == self.at:
            raise KeyError('its ' + name + ' broke')
        super()._desk(slot, frame)

    def render_deck(self, frame, t, dt):
        if self.where == 'deck' and self.frame == self.at:
            raise ValueError('its deck broke')
        super().render_deck(frame, t, dt)


class GuardedProps(unittest.TestCase):
    """engine.Guarded: "The first time anything of the new one fails (its fans' render or one
    desk light's), the kept theme takes its place in that same frame and stays; `failed` then
    says why". Whichever hook fails on whichever frame, nothing reaches the engine, the kept
    theme is made once, every light it draws from then on is its own, and the new look is
    never asked again."""

    @forall(ints(0, 2**31), ints(0, 2**31), sampled(('fans',) + tuple(name for name, _, _ in DESK_LIGHTS)),
            ints(0, 7), lists(steps(), min_size=1, max_size=10), runs=60)
    def test_a_new_look_that_fails_gives_way_to_the_kept_one_in_the_same_frame(self, seed, kept_seed, where, at, dts):
        made = []

        def kept():
            made.append(Still(kept_seed))
            return made[-1]
        new = Breaks(seed, where, at)
        with quiet():
            guarded = engine.Guarded(new, kept, 'ember')
            hooks, frame, dials, now = desk_hooks(guarded), Frame(), Dials(), 0.0
            for k, dt in enumerate(dts):
                now += dt
                knobs = frame.dials = dials.step(dt, (1.0, 0.5))
                frame.clear()
                guarded.render(frame, now, dt)
                drawn = {'buf': list(frame.buf)}
                for name, slot, _ in DESK_LIGHTS:
                    hooks[name](frame, now, dt, *((knobs,) if name == 'rings' else ()))
                    drawn[slot] = list(getattr(frame, slot))
                order = ['fans'] + [name for name, _, _ in DESK_LIGHTS]
                for light, slot in zip(order, ['buf'] + [slot for _, slot, _ in DESK_LIGHTS]):
                    fell = k > at or (k == at and order.index(light) >= order.index(where))
                    whose = made[0] if fell else new
                    want = whose.lights[slot]
                    if slot == 'deck_keys':
                        self.assertEqual([drawn[slot][i] for i in anims.DECK_KEYS], [want[i] for i in anims.DECK_KEYS])
                    else:
                        self.assertEqual(drawn[slot], want, (k, light))
                self.assertEqual(guarded.failed is not None, k >= at, k)
                self.assertEqual(len(made), 1 if k >= at else 0)
        if guarded.failed is not None:
            self.assertIn('broke', guarded.failed)
        self.assertEqual(new.frame, min(at, len(dts) - 1))      # never drawn again once it failed

    @forall(sampled(rig.THEMES + ('os', 'a-theme-from-next-year', '')), sampled(('none', 'breaks', 'works')), runs=40)
    def test_a_theme_whose_new_look_cannot_be_made_shows_the_kept_one(self, theme, how):
        """engine.trial_scene: "its new look, guarded, or the kept one when it has none. A new
        look whose file does not load, or that cannot even be made, has failed as surely as one
        that fails as it plays": the kept one shows, and the trial is told why."""
        class Works(Still):
            def __init__(self):
                super().__init__(1)

        class Fails:
            def __init__(self):
                raise RuntimeError('cannot be made')
        found = {'none': None, 'breaks': Fails, 'works': Works}[how]
        told = []
        with quiet(), patch.object(rig, 'scene_class', lambda name: found):
            got = engine.trial_scene(theme, lambda: 'the kept one', lambda name, why: told.append((name, why)))
        if how == 'works':
            self.assertIsInstance(got, engine.Guarded)
            self.assertIsInstance(got.scene, Works)
            self.assertIsNone(got.failed)
        elif how == 'breaks':
            self.assertIsInstance(got, engine.Guarded)
            self.assertEqual(got.scene, 'the kept one')
            self.assertIn('cannot be made', got.failed)
        else:
            self.assertEqual(got, 'the kept one')
        self.assertEqual(told, [(theme, got.failed)] if how == 'breaks' else [])


if __name__ == '__main__':
    unittest.main()
