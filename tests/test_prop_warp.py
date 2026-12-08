"""Property checks for Time Warp: what a fan may be asked for (ledlab/timewarp.py,
valid and the hub's holds), what the scenes' way to the hub keeps track of
(timewarp.Link: the hub's holder plays its part here, asking what is due and
saying how a made-up hub answered, so nothing is sent anywhere), and the
deck's Time Warp page on the fans (ledlab/fanhold.py, Hold) over any run of
frames, presses, fans taken over and given back, theme switches and dial turns.
The rules are the two files' own words; above all fanhold.py's: "A fan in Time
Warp must be sent exactly the same numbers every frame, from the frame it is
asked for until timewarp.RELEASE_S after it is let go"."""
from collections import namedtuple
import json
import types
import unittest
from unittest.mock import patch

from ledlab import timewarp
from ledlab.anims import smoothstep
from ledlab.fanhold import FADE_IN_S, FADE_OUT_S, FROZEN, SPANS, Hold, _Still
from ledlab.linkmap import FAN_LEDS, STRAND_LEN
from ledlab.warp_page import TURNS

from tests.props import Gen, booleans, forall, ints, lists, one_of, sampled, tuples
from tests.test_prop_state import json_values

ALL = frozenset(FAN_LEDS)
RELEASE_S = timewarp.RELEASE_S
MODES = (timewarp.FROZEN, timewarp.CLOCKWISE, timewarp.COUNTER)
SPEEDS = (timewarp.SLOW, timewarp.MEDIUM, timewarp.FAST)

# One part of a setting, as a scene might get it wrong: the numbers the hub takes,
# numbers it does not, and things that are no number.
PART = one_of(sampled(MODES + SPEEDS + (timewarp.OFF,)), sampled((4, -1, 3.0, 1.0, 2.5, True, False, None, '1', [1])), ints(-3, 6))
settings = one_of(tuples(PART, PART, one_of(booleans(), PART)), json_values(1),
                  sampled((timewarp.frozen(), timewarp.frozen(True), *TURNS)))


class SettingTests(unittest.TestCase):
    @forall(settings, runs=1000)
    def test_valid_answers_for_anything_and_takes_only_a_mode_a_speed_and_blades(self, setting):
        """timewarp.valid: "True for what frame.warp may hold for a fan: (mode, speed,
        double), double only on a frozen fan"; for anything else False, and never a fault."""
        said = timewarp.valid(setting)
        self.assertIsInstance(said, bool)
        if said:
            mode, speed, double = setting
            self.assertIn(mode, MODES)
            self.assertIn(speed, SPEEDS)
            self.assertIsInstance(double, bool)
            self.assertTrue(mode == timewarp.FROZEN or not double)

    @forall(booleans(), booleans(), sampled(SPEEDS), runs=50)
    def test_every_setting_the_helpers_make_is_valid(self, double, clockwise, speed):
        self.assertTrue(timewarp.valid(timewarp.frozen(double)))
        self.assertTrue(timewarp.valid(timewarp.turning(clockwise, speed)))
        self.assertTrue(all(timewarp.valid(setting) for setting in TURNS))

    @forall(settings, runs=1000)
    def test_a_setting_valid_takes_is_one_the_hubs_door_takes(self, setting):
        """A door these settings once went through (a hub service's) read mode and speed
        as whole numbers and double as a bool, and refused the whole request, every fan in
        it, for JSON's true or 1.0 there: so valid() takes those types only (True == 1 and
        1.0 == 1 in Python)."""
        if timewarp.valid(setting):
            mode, speed, double = setting
            self.assertEqual((type(mode), type(speed), type(double)), (int, int, bool), json.dumps(list(setting)))


class HoldBudgetTests(unittest.TestCase):
    @forall(ints(0, 12), ints(0, 12), runs=300)
    def test_a_hold_costs_more_with_more_fans_and_one_request_less_than_two(self, a, b):
        """timewarp.hold_ms: "the hub takes about HOLD_BASE_MS + HOLD_FAN_MS for every
        fan in the request ... no fan gets a new color for that long", none for no
        fan; "the engine only ever sends the fans that changed", since one request for
        them all holds less than one each."""
        self.assertEqual(timewarp.hold_ms(0), 0.0)
        if a:
            self.assertEqual(timewarp.hold_ms(a), timewarp.HOLD_BASE_MS + timewarp.HOLD_FAN_MS * a)
        if a < b:
            self.assertLess(timewarp.hold_ms(a), timewarp.hold_ms(b))
        if a and b:
            self.assertLess(timewarp.hold_ms(a + b), timewarp.hold_ms(a) + timewarp.hold_ms(b))

    def test_the_figures_the_file_gives_and_what_fits_the_budget(self):
        """"One fan is about 45 ms, three about 90, all twelve about 270", and "the holds
        of any BUDGET_WINDOW_S add up to this at most": two changes of every fan fit
        in a window, three do not."""
        for fans, about in ((1, 45), (3, 90), (12, 270)):
            self.assertLess(abs(timewarp.hold_ms(fans) - about) / about, 0.05, fans)
        self.assertLessEqual(2 * timewarp.hold_ms(len(FAN_LEDS)), timewarp.BUDGET_MS)
        self.assertGreater(3 * timewarp.hold_ms(len(FAN_LEDS)), timewarp.BUDGET_MS)


def _wish(rnd):
    """What a frame asks of Time Warp: some fans (and now and then a channel that is
    no fan) with a setting each, mostly valid ones."""
    fans = sorted(FAN_LEDS)
    return {rnd.choice(fans + [7, 25, 0]): rnd.choice(TURNS + (timewarp.frozen(True),)) if rnd.random() < 0.85 else settings(rnd)
            for _ in range(rnd.randint(0, 6))}


def _step(rnd):
    roll = rnd.random()
    if roll < 0.55:
        return ('show', _wish(rnd), rnd.choice(('hub-1', 'hub-1', 'hub-1', 'hub-2', None)))
    if roll < 0.9:
        return ('answered',)
    return ('refused',)


class LinkTests(unittest.TestCase):
    """timewarp.Link as the engine and the hub's holder have it: show() every frame; and
    behind a frame the holder asks what is due for what that frame asked, and says how
    the hub answered (keeper.Keeper.play does so on the real hub)."""

    @forall(lists(Gen(_step), min_size=1, max_size=30), runs=400)
    def test_only_what_changed_is_sent_and_only_what_was_answered_is_held(self, steps):
        """Link: "Only the fans whose setting changed are named"; "the first request then
        names every fan, off included" when what the hub holds is not known (the app
        starting, the hub back); "While there is no hub nothing is due"; holding: "A fan
        just asked for is not in it until the hub has answered"; a refused request
        changes nothing it holds, and "the same is due again RETRY_S later"."""
        link, held, held_for, now = timewarp.Link(), None, None, 0.0
        for step in steps:
            now += 1.0
            if step[0] == 'show':
                link.show(step[1], step[2])
                self.assertEqual(link.wanted, {ch: s for ch, s in step[1].items() if ch in FAN_LEDS and timewarp.valid(s)})
            if step[0] in ('answered', 'refused') and link.connection is not None:
                # a frame the hub of this connection took, asked with what the engine last showed
                wanted, before = link.wanted, link.requests
                due = link.due(wanted, link.connection, now)
                if now < link.not_before:
                    self.assertEqual(due, [])                           # a refusal is not asked again at once
                    now = link.not_before
                    due = link.due(wanted, link.connection, now)
                if held is None or held_for != link.connection:
                    self.assertEqual(due, [(ch, wanted.get(ch)) for ch in sorted(FAN_LEDS)])
                else:
                    self.assertEqual(due, [(ch, wanted.get(ch)) for ch in sorted(FAN_LEDS) if wanted.get(ch) != held.get(ch)])
                if due:
                    with patch.object(timewarp, 'print', create=True):
                        link.answered(due, link.connection, None if step[0] == 'answered' else 'the hub refused it', now)
                    self.assertEqual(link.requests, before + 1)
                    if step[0] == 'answered':
                        if held is None or held_for != link.connection:
                            held, held_for = {}, link.connection
                        held.update(due)
                        self.assertEqual(link.due(wanted, link.connection, now), [])
                    else:
                        self.assertEqual(link.due(wanted, link.connection, now), [])
                        self.assertEqual(link.due(wanted, link.connection, now + timewarp.RETRY_S), due)
            holding = link.holding(sorted(FAN_LEDS))
            if held is None or held_for != link.connection:
                self.assertEqual(list(holding), [])
            else:
                self.assertEqual(list(holding), [ch for ch in sorted(FAN_LEDS) if held.get(ch)])


COLOURS = ((255.0, 0.0, 0.0), (0.0, 255.0, 0.0), (0.0, 60.0, 255.0), (255.0, 255.0, 255.0), (0.0, 0.0, 0.0), (17.0, 3.0, 250.0))
# One frame as the hold met it: its time, the owner's choice, the fans in scene mode, whether
# a theme switch fades, the dial's setting, the scene's strand, the strand as shown, frame.warp,
# the fans the hold asked for, and, once the frame is done: whether it still has the scene's
# fans (Hold.look or a picture it waits for: Hold.waiting), the fans of the theme's picture it
# shows (Hold.look.fans; None while it shows no picture), and when it last took a picture
# (Hold.taken).
Row = namedtuple('Row', 't choice own switching setting live shown warp held busy pictured taken')


def _strand(rnd):
    return [(float(rnd.randint(0, 255)), float(rnd.randint(0, 255)), float(rnd.randint(0, 255))) for _ in range(STRAND_LEN)]


def _run(rnd):
    """A run of frames as engine.run() hands them to the hold: the scene's strand
    (every LED its own colour, all of them moving every frame), the scene's own
    Time Warp, and for each frame its time step, the owner's choice, the fans in
    scene mode, whether a theme switch fades and the left dial's setting."""
    base = _strand(rnd)
    asks = {ch: rnd.choice(TURNS) for ch in rnd.sample(sorted(ALL), rnd.choice((0, 0, 3, 12)))}
    frames, choice, own, switching, setting, presses = [], None, ALL, False, FROZEN, 0
    for _ in range(rnd.randint(5, 60)):
        dt = rnd.choice((1 / 95, 1 / 95, 1 / 95, 1 / 36, 0.0, rnd.uniform(0, 0.1), rnd.choice((0.3, 0.45, 0.61, 1.3))))
        if rnd.random() < 0.06:
            switching = not switching
        if rnd.random() < 0.12:
            roll = rnd.random()
            if roll < 0.35:
                choice = None
            elif roll < 0.75:
                choice = ('color', rnd.choice(COLOURS))
            else:
                presses += 1
                choice = ('theme', presses)
        if rnd.random() < 0.05:
            own = frozenset(rnd.sample(sorted(ALL), rnd.randint(0, 12)))
        if rnd.random() < 0.04:
            setting = rnd.choice(TURNS)
        frames.append((dt, choice, own, switching, setting))
    return base, asks, frames


def _quick(rnd):
    return rnd.choice((0.0, 1 / 95, 1 / 36, rnd.uniform(0, 0.05)))


def _given_back_in_a_switch(rnd):
    """The path of the known strobe (found by the long hunt, PROPS_RUNS=5000), by both
    its doors: the theme's picture held while some fans are the API's, then let go, by
    a theme switch beginning or by Off; the fans given back while the picture still
    stands (less than RELEASE_S after); the picture pressed again while a switch
    fades; then more frames of the same switch."""
    away = frozenset(rnd.sample(sorted(ALL), rnd.randint(1, 11)))
    frames = [(_quick(rnd), None, ALL - away, False, FROZEN) for _ in range(rnd.randint(0, 3))]
    frames += [(_quick(rnd), ('theme', 1), ALL - away, False, FROZEN) for _ in range(rnd.randint(1, 4))]
    if rnd.random() < 0.5:                      # let go by a switch beginning
        frames += [(_quick(rnd), ('theme', 1), ALL - away, True, FROZEN), (_quick(rnd), ('theme', 1), ALL, True, FROZEN)]
    else:                                       # let go by Off; the switch begins with the press
        frames += [(_quick(rnd), None, ALL - away, False, FROZEN), (_quick(rnd), None, ALL, False, FROZEN)]
    frames += [(_quick(rnd), ('theme', 2), ALL, True, FROZEN) for _ in range(rnd.randint(2, 6))]
    return _strand(rnd), {}, frames


def _picture_in_a_switch(rnd):
    """A run for fanhold.py's "While a theme switch still fades, the picture waits for
    the first frame after it, and the fans go on as they were (moving, or standing
    still)": the fans at rest, fading into a colour, holding a colour, or standing
    still after a colour or the picture was let go (by Off, or by the switch itself);
    a switch begins, the picture is pressed while it fades, and frames go past its end."""
    own = ALL if rnd.random() < 0.7 else frozenset(rnd.sample(sorted(ALL), rnd.randint(1, 11)))
    colour, start = rnd.choice(COLOURS), rnd.choice(('moving', 'fading', 'held', 'colour let go', 'picture let go', 'let go by the switch'))
    frames = [(_quick(rnd), None, own, False, FROZEN) for _ in range(rnd.randint(1, 3))]
    if start == 'fading':
        frames += [(_quick(rnd), ('color', colour), own, False, FROZEN)]
    elif start in ('held', 'colour let go'):
        frames += [(0.1, ('color', colour), own, False, FROZEN) for _ in range(rnd.randint(7, 9))]     # faded in and held
    elif start != 'moving':
        frames += [(_quick(rnd), ('theme', 1), own, False, FROZEN) for _ in range(rnd.randint(1, 3))]  # the picture, held
    if start in ('colour let go', 'picture let go'):
        frames += [(_quick(rnd), None, own, False, FROZEN)]                                            # Off: standing still
    frames += [(_quick(rnd), frames[-1][1], own, True, FROZEN)]                                        # the switch begins
    frames += [(_quick(rnd), ('theme', 9), own, True, FROZEN) for _ in range(rnd.randint(1, 6))]       # pressed while it fades
    frames += [(_quick(rnd), ('theme', 9), own, False, FROZEN) for _ in range(rnd.randint(1, 3))]      # and past its end
    asks = {ch: rnd.choice(TURNS) for ch in rnd.sample(sorted(ALL), rnd.choice((0, 3, 12)))}
    return _strand(rnd), asks, frames


def _turned(rnd):
    """A run for the left dial's places: a colour or the theme's picture chosen, the dial
    turned often and quickly (a hand turns it a place a second or less apart), now and
    then a fan taken over and given back, Off and a colour again."""
    frames, own, setting = [], ALL, FROZEN
    choice = ('color', rnd.choice(COLOURS)) if rnd.random() < 0.6 else ('theme', 1)
    for _ in range(rnd.randint(20, 120)):
        dt = rnd.choice((1 / 95, 1 / 95, 1 / 36, rnd.uniform(0, 0.2), 0.3, 0.45))
        roll = rnd.random()
        if roll < 0.25:
            setting = rnd.choice(TURNS)
        elif roll < 0.3:
            own = ALL - frozenset(rnd.sample(sorted(ALL), rnd.randint(0, 3)))
        elif roll < 0.33:
            choice = None if choice is not None else ('color', rnd.choice(COLOURS))
        frames.append((dt, choice, own, False, setting))
    return _strand(rnd), {}, frames


runs_of_frames = Gen(_run)
given_back_runs = Gen(_given_back_in_a_switch)
picture_runs = Gen(_picture_in_a_switch)
turned_runs = Gen(_turned)


def played(made):
    """Every frame through one Hold, as Rows."""
    base, asks, frames = made
    hold, out, t = Hold(), [], 10.0
    for k, (dt, choice, own, switching, setting) in enumerate(frames):
        t += dt
        live = base[k % STRAND_LEN:] + base[:k % STRAND_LEN]
        frame = types.SimpleNamespace(buf=list(live), warp=dict(asks))
        held = hold.apply(frame, choice, t, own, switching, setting)
        picture = hold.look if isinstance(hold.look, _Still) and hold.look.color is None else None
        out.append(Row(t, choice, own, switching, setting, live, frame.buf, dict(frame.warp), tuple(held),
                       hold.look is not None or hold.waiting, None if picture is None else frozenset(picture.fans), hold.taken))
    return out


def part(buf, ch):
    a, b = SPANS[ch]
    return buf[a:b]


def mixed(a, b, x):
    """a toward b by x, LED by LED, in fanhold._part's own arithmetic (the same numbers)."""
    y = 1.0 - x
    return [(p[0] * y + q[0] * x, p[1] * y + q[1] * x, p[2] * y + q[2] * x) for p, q in zip(a, b)]


def at_rest(rows):
    """For each frame, whether the hold is at rest by then, as far as its rules say
    from outside: nothing chosen yet, or Off has rested its RELEASE_S and faded back
    over FADE_OUT_S since."""
    rest, chosen, off_at, fading_at = [], False, None, None
    for row in rows:
        if row.choice is not None:
            chosen, off_at, fading_at = True, None, None
        elif chosen and off_at is None:
            off_at = row.t
        if off_at is not None and fading_at is None and row.t >= off_at + RELEASE_S:
            fading_at = row.t
        rest.append(not chosen or (fading_at is not None and row.t >= fading_at + FADE_OUT_S))
    return rest


def releases(rows):
    """For each frame, before it is shown: until when each fan stands still after the
    hold let it go (RELEASE_S after the frame it was first not asked on), or -inf. A
    fan the owner takes over is the API's from then on."""
    release, out = {ch: float('-inf') for ch in ALL}, [None]
    for k in range(1, len(rows)):
        out.append(dict(release))
        row, was = rows[k], rows[k - 1]
        for ch in ALL:
            if ch not in row.own:
                release[ch] = float('-inf')
            elif ch in was.held and ch not in row.held and ch in was.own:
                release[ch] = row.t + RELEASE_S
    return out


def given_back(rows):
    """For each frame: the fans given back (back in scene mode on a frame the hold asked
    for none) since the hold last took the theme's picture."""
    back, out, taken = set(), [], None
    for k, row in enumerate(rows):
        if row.taken != taken:
            back, taken = set(), row.taken
        if k and not row.held:
            back |= row.own - rows[k - 1].own
        out.append(frozenset(back))
    return out


def strobe(rows, back, k, ch):
    """The known strobe's one exact symptom, on a frame where fan ch must keep its numbers:
    the fan was given back while the hold stood let go, the picture was asked again without
    it (it is not among the fans of the picture the hold shows), and so it is painted with
    the moving theme (what the scene shows, frame by frame) on this frame and the one
    before, asked or let go again: its numbers move."""
    row, was = rows[k], rows[k - 1]
    return (ch in back[k] and row.pictured is not None and ch not in row.pictured
            and was.pictured is not None and ch not in was.pictured
            and part(row.shown, ch) == part(row.live, ch) and part(was.shown, ch) == part(was.live, ch)
            and part(row.shown, ch) != part(was.shown, ch))


def assert_held_still(test, rows):
    """fanhold.py: "A fan in Time Warp must be sent exactly the same numbers every
    frame, from the frame it is asked for until timewarp.RELEASE_S after it is let go".
    One step is allowed only where the file allows one: a new colour, or the theme's
    picture chosen outside a switch ("another colour, or the theme's picture, while they
    stand still ... one step on one frame"); the new theme's picture taken on the first
    frame after a switch; a fan given back ("one given back steps into the held
    colour"). Off allows none ("the numbers kept as they are for RELEASE_S"), nor the
    end of a switch under a colour ("a held colour stays"), nor the picture pressed
    while a switch fades ("the fans go on as they were"). A fan the owner takes over is
    the API's, not the hold's. Nothing else moves (the strobe once let through here is
    fixed: a picture asked again takes every fan the hold stands for)."""
    for k, ch in still_but_moved(rows):
        test.fail(f'frame {k}, fan {ch} at t={rows[k].t:.4f}: its numbers moved')


def still_but_moved(rows):
    """[(frame, fan)] where a fan must keep its numbers by assert_held_still's rule and does not."""
    release, moved = releases(rows), []
    for k in range(1, len(rows)):
        row, was = rows[k], rows[k - 1]
        picture = row.choice is not None and row.choice[0] == 'theme'
        allowed = ((row.choice != was.choice and row.choice is not None and not (picture and row.switching))
                   or (was.switching and not row.switching and picture))
        for ch in sorted(ALL):
            if ch not in row.own or ch not in was.own or allowed:
                continue
            if (ch in was.held or row.t < release[k][ch]) and part(row.shown, ch) != part(was.shown, ch):
                moved.append((k, ch))
    return moved


class HoldTests(unittest.TestCase):
    @forall(one_of(runs_of_frames, runs_of_frames, runs_of_frames, given_back_runs, picture_runs), runs=200)
    def test_a_held_fan_keeps_its_numbers_until_a_release_after_it_is_let_go(self, made):
        """assert_held_still over any run of frames, every press of the theme's picture
        in a switch included, with the known strobe's path and the picture-in-a-switch
        path given a share of the tries."""
        assert_held_still(self, played(made))

    @forall(given_back_runs, runs=100)
    def test_a_fan_given_back_in_a_switch_is_never_asked_while_it_moves(self, made):
        """A fan given back while the hold stood let go is never asked into Time Warp while
        it is painted with the moving theme, when the picture is pressed again in a switch
        (a finding of this file, fixed in ledlab/fanhold.py: a picture asked again takes
        every fan the hold stands for, so none moves while it is asked). The strobe's own
        symptom is looked for on every frame (strobe); any other step fails the property
        above."""
        rows = played(made)
        back = given_back(rows)
        self.assertEqual([(k, ch) for k, ch in still_but_moved(rows) if strobe(rows, back, k, ch)], [])

    @forall(one_of(picture_runs, picture_runs, runs_of_frames), runs=200)
    def test_the_picture_pressed_in_a_switch_waits_for_the_first_frame_after_it(self, made):
        """fanhold.py: "While a theme switch still fades, the picture waits for the first
        frame after it, and the fans go on as they were (moving, or standing still)".
        Pressed while they move with the theme, nothing is asked and they show the
        theme; while they fade into a colour, they turn back to the moving theme from
        where the fade stands ("fading into a colour: back to the theme"), nothing
        asked; while they stand still (a colour held, or let go less than RELEASE_S
        before), they are asked (again) and keep their numbers (assert_held_still). On
        the first frame after the switch the picture is taken: every own fan asked,
        showing what it shows on that frame."""
        rows = played(made)
        rest, release = at_rest(rows), releases(rows)
        for k in range(1, len(rows)):
            row, was = rows[k], rows[k - 1]
            if not (row.choice != was.choice and row.choice is not None and row.choice[0] == 'theme'
                    and row.switching and row.own):
                continue
            if rest[k - 1]:
                start, fade = 'moving', None
            elif was.choice is not None and was.choice[0] == 'color' and not was.held:
                c = k - 1                       # the frame the colour was chosen on
                while c > 0 and rows[c - 1].choice == was.choice:
                    c -= 1
                if (c > 0 and not rest[c - 1]) or any(r.own != row.own for r in rows[c:k]) or row.t - rows[c].t >= FADE_IN_S:
                    continue
                start, fade = 'fading', (rows[c].t, was.choice[1])
            elif all(ch in was.held or row.t < release[k][ch] for ch in row.own) and was.own == row.own:
                start, fade = 'still', None
            else:
                continue
            for later in rows[k:]:
                if later.choice != row.choice or later.own != row.own:
                    break
                shows = later.live
                if fade is not None:            # the fade into the colour from its start, turned back from the press
                    inner = mixed(later.live, [fade[1]] * STRAND_LEN, smoothstep((later.t - fade[0]) / FADE_IN_S))
                    shows = mixed(inner, later.live, smoothstep((later.t - row.t) / FADE_OUT_S))
                if later.switching:
                    if start == 'still':
                        self.assertEqual(set(later.held), set(later.own), (k, start))
                        continue
                    self.assertEqual(later.held, (), (k, start))
                    self.assertTrue(all(ch not in later.warp for ch in later.own), (k, start))
                    self.assertTrue(all(part(later.shown, ch) == part(shows, ch) for ch in later.own), (k, start, later.t))
                    continue
                self.assertEqual(set(later.held), set(later.own), (k, start, 'the first frame after the switch'))
                self.assertTrue(all(part(later.shown, ch) == part(shows, ch) for ch in later.own), (k, start, later.t))
                break

    @forall(runs_of_frames, runs=150)
    def test_the_hold_paints_and_asks_for_the_scenes_own_fans_only(self, made):
        """Hold: it "paints only the fans in scene mode (own_fans) and asks Time Warp for
        them in frame.warp"; asking, it asks every one of them for one setting, the
        dial's, or the one it asked before while the dial's waits its MIN_STATE_S (the
        property below), and returns them; not asking, an own fan has no ask at all
        while the hold still has the fans ("the scene's own asks wait while the hold
        still has the fans"), and the scene's own ask once it has let them go; any other
        fan is as the scene left it."""
        asks, asked = made[1], None
        for row in played(made):
            for ch in ALL - row.own:
                self.assertEqual(part(row.shown, ch), part(row.live, ch))
                self.assertEqual(row.warp.get(ch), asks.get(ch))
            if row.held:
                self.assertEqual(set(row.held), set(row.own))
                settings = {row.warp[ch] for ch in row.own}
                self.assertEqual(len(settings), 1, row.t)
                self.assertIn(min(settings), (row.setting, asked), row.t)
                asked = min(settings)
            elif row.busy:
                self.assertTrue(all(ch not in row.warp for ch in row.own), row.t)
            else:
                self.assertTrue(all(row.warp.get(ch) == asks.get(ch) for ch in row.own), row.t)
            self.assertTrue(all(-1e-9 <= c <= 255.0 + 1e-9 for rgb in row.shown for c in rgb))     # mixes of colours in range

    @forall(one_of(turned_runs, turned_runs, runs_of_frames), runs=200)
    def test_a_held_fans_setting_goes_only_to_the_dials_and_min_state_s_after_its_last_change(self, made):
        """fanhold.py: the held fans are asked a new place of the dial "no sooner than
        timewarp.MIN_STATE_S after their last change", so a fan keeps what it has that
        long (timewarp.py). A held fan's setting goes from one to another only to the
        dial's on that frame, and MIN_STATE_S at least after that fan's own last change:
        the frame it was first asked (going on, or given back) or its last new place.
        Going on is not held back, nor is a fan let go (Off) or taken over."""
        rows = played(made)
        last = dict.fromkeys(ALL)
        for k, row in enumerate(rows):
            for ch in sorted(ALL):
                was = rows[k - 1].warp.get(ch) if k and ch in rows[k - 1].held else None
                now = row.warp.get(ch) if ch in row.held else None
                if was == now:
                    continue
                if was is not None and now is not None:
                    self.assertEqual(now, row.setting, (k, ch, row.t))
                    self.assertGreaterEqual(row.t - last[ch], timewarp.MIN_STATE_S - 1e-9, (k, ch, row.t))
                last[ch] = row.t

    @forall(runs_of_frames, runs=150)
    def test_with_nothing_chosen_it_does_nothing_at_all(self, made):
        """fanhold.py: "With nothing chosen it does nothing at all": before the first
        choice, and once Off has rested its RELEASE_S and faded back over FADE_OUT_S,
        the scene's fans and asks are as the scene left them."""
        rows = played(made)
        for row, rest in zip(rows, at_rest(rows)):
            if rest:
                self.assertEqual((row.shown, row.warp, row.held), (row.live, made[1], ()), row.t)

    @forall(runs_of_frames, runs=150)
    def test_a_colour_from_rest_fades_in_unasked_and_is_asked_the_frame_it_stands(self, made):
        """fanhold.py: "a colour chosen while the fans move with the theme: they fade
        into it over FADE_IN_S with nothing asked" (smoothstep, from what the scene
        shows), "and are asked from the first frame it stands still"; and "the theme's
        picture while they move: they keep exactly the colours they show on that frame
        ... asked from that frame"."""
        rows = played(made)
        rest = at_rest(rows)
        for k in range(1, len(rows)):
            row = rows[k]
            if not rest[k - 1] or row.choice is None:
                continue
            if row.choice[0] == 'theme' and not row.switching:
                self.assertEqual(set(row.held), set(row.own), k)
                self.assertTrue(all(part(row.shown, ch) == part(row.live, ch) for ch in row.own), k)
                continue
            if row.choice[0] != 'color':
                continue
            colour = [row.choice[1]] * STRAND_LEN
            for later in rows[k:]:
                if later.choice != row.choice or later.own != row.own:
                    break
                if later.t - row.t < FADE_IN_S:
                    self.assertEqual(later.held, (), later.t)
                    self.assertTrue(all(ch not in later.warp for ch in later.own), later.t)
                    fading = mixed(later.live, colour, smoothstep((later.t - row.t) / FADE_IN_S))
                    self.assertTrue(all(part(later.shown, ch) == part(fading, ch) for ch in later.own), later.t)
                else:
                    self.assertEqual(set(later.held), set(later.own), later.t)
                    self.assertTrue(all(c == row.choice[1] for ch in later.own for c in part(later.shown, ch)), later.t)
                    break


if __name__ == '__main__':
    unittest.main()
