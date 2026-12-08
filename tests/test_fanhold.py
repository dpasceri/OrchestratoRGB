"""The deck's Time Warp page on the fans (ledlab/fanhold.py): the hold alone,
frame by frame as engine.run() hands it each frame; the bytes the engine sends
for it, measured the way tests/warp_check.py measures a scene; and engine.run()
itself on a virtual clock with every device and the hub's door faked. The left
dial's way for the blades (warp_page.TURNS) and the full brightness while Time
Warp is on (warp_page.Warp.brightness) are held here on the fans and the
other lights; the dial's own clicks in tests/test_warp_page.py."""
from collections import namedtuple
import contextlib
import io
import math
import types
import unittest
from unittest.mock import Mock, patch

from ledlab import anims, engine, fanhold, timewarp, warp_page
from ledlab.anims import smoothstep
from ledlab.engine import Frame
from ledlab.fanhold import FADE_IN_S, FADE_OUT_S, FROZEN, SPANS, Hold
from ledlab.linkmap import FAN_LEDS, STRAND_LEN
from ledlab.state import State
from ledlab.warp_page import TURNS

from tests import warp_check

FPS = 95
ALL = frozenset(FAN_LEDS)
RELEASE_S = timewarp.RELEASE_S
RED, GREEN, BLUE = (255.0, 0.0, 0.0), (0.0, 255.0, 0.0), (0.0, 60.0, 255.0)
CW_SLOW, CCW_FAST = TURNS[4], TURNS[0]      # clockwise slow, counterclockwise fast
Row = namedtuple('Row', 't live shown warp held')


def scene(t, which=0.0):
    """A scene that never stands still: every LED its own colour, all moving every frame."""
    return [(120.0 + 100.0 * math.sin(3.1 * t + 0.37 * i + 2.0 * which),
             60.0 + 50.0 * math.sin(1.7 * t + 0.11 * i - which),
             40.0 + 30.0 * math.cos(2.3 * t + 0.05 * i + 3.0 * which)) for i in range(STRAND_LEN)]


def mix(a, b, x):
    """a toward b by x, as the hold mixes (fanhold._part)."""
    y = 1.0 - x
    return (a[0] * y + b[0] * x, a[1] * y + b[1] * x, a[2] * y + b[2] * x)


def drive(frames, choices=None, fans=None, switch=None, asks=None, turns=None):
    """[Row] for frames 0 .. frames-1 at FPS, as engine.run() hands them to one
    Hold: the scene paints, then the hold. choices: {frame: the owner's choice
    from that frame on} (None before the first); fans: {frame: the fans in
    scene mode from then on} (all before); switch: (first, last) frames a theme
    switch fades, the next scene mixed in over it and alone after it; asks:
    the scene's own Time Warp, put in frame.warp every frame; turns: {frame:
    the left dial's setting from then on} (standing still before)."""
    choices, fans, turns = choices or {}, fans or {}, turns or {}
    hold, frame, rows = Hold(), Frame(), []
    choice, own, setting = None, ALL, FROZEN
    for n in range(frames):
        t = 10.0 + n / FPS
        choice, own, setting = choices.get(n, choice), fans.get(n, own), turns.get(n, setting)
        switching = switch is not None and switch[0] <= n <= switch[1]
        which = 0.0 if switch is None or n < switch[0] else 1.0 if n > switch[1] else (
            (n - switch[0] + 1) / (switch[1] - switch[0] + 2))
        frame.clear()
        frame.buf[:] = [mix(a, b, which) for a, b in zip(scene(t), scene(t, 1.0))] if 0 < which < 1 else (
            scene(t, which))
        frame.warp.update(asks or {})
        live = frame.buf[:]
        held = hold.apply(frame, choice, t, own, switching, setting)
        rows.append(Row(t, live, frame.buf[:], dict(frame.warp), held))
    return rows, hold


def part(buf, ch):
    a, b = SPANS[ch]
    return buf[a:b]


def first(rows, test, start=0):
    return next(n for n in range(start, len(rows)) if test(rows[n]))


def changes(asks, start=0):
    """[(frame, setting)] of what the held fans are asked, frame by frame (each
    frame's {fan: setting}): the setting on `start`, then each frame it changes
    on, None while nothing is asked. Every fan asked is asked the same."""
    out = []
    for n in range(start, len(asks)):
        settings = set(asks[n].values())
        assert len(settings) <= 1, (n, asks[n])
        setting = settings.pop() if settings else None
        if not out or out[-1][1] != setting:
            out.append((n, setting))
    return out


class HoldTests(unittest.TestCase):
    def asked(self, row, fans=ALL):
        self.assertEqual(row.warp, {ch: FROZEN for ch in fans})
        self.assertEqual(set(row.held), set(fans))

    def not_asked(self, row):
        self.assertEqual(row.warp, {})
        self.assertEqual(row.held, ())

    def same(self, got, want, msg=None):
        self.assertEqual(len(got), len(want), msg)
        for a, b in zip(got, want):
            for x, y in zip(a, b):
                self.assertAlmostEqual(x, y, places=9, msg=msg)

    def test_nothing_chosen_touches_nothing(self):
        hold, frame = Hold(), Frame()
        for n in range(300):
            t = 10.0 + n / FPS
            frame.clear()
            frame.buf[:] = scene(t)
            frame.warp[18] = timewarp.frozen()              # a scene's own ask goes through as it is
            buf, warp = frame.buf[:], dict(frame.warp)
            own = ALL if n < 100 else ALL - {18, 2}
            self.assertEqual(hold.apply(frame, None, t, own, 120 <= n < 200), ())
            self.assertTrue(all(a is b for a, b in zip(frame.buf, buf)))
            self.assertEqual(frame.warp, warp)

    def test_a_colour_fades_in_with_nothing_asked_then_stands_still_and_is_asked(self):
        rows, _ = drive(220, {40: ('color', RED)})
        t0 = rows[40].t
        still = first(rows, lambda r: r.held)
        self.assertGreaterEqual(rows[still].t - t0, FADE_IN_S - 1e-9)       # the first frame it has faded
        self.assertLess(rows[still - 1].t - t0, FADE_IN_S)
        self.assertEqual(still - 40, math.ceil(FADE_IN_S * FPS))
        for n, row in enumerate(rows):
            if n < 40:
                self.assertEqual(row.shown, row.live)
                self.not_asked(row)
            elif n < still:                                 # smoothstep from the moving theme, nothing asked
                self.not_asked(row)
                x = smoothstep((row.t - t0) / FADE_IN_S)
                self.same(row.shown, [mix(c, RED, x) for c in row.live], n)
            else:
                self.assertEqual(row.shown, [RED] * STRAND_LEN)
                self.asked(row)

    def test_another_colour_while_one_is_held_steps_on_one_frame_and_the_ask_stands(self):
        rows, _ = drive(300, {10: ('color', RED), 150: ('color', BLUE)})
        still = first(rows, lambda r: r.held)
        for row in rows[still:]:
            self.asked(row)
        self.assertTrue(all(r.shown == [RED] * STRAND_LEN for r in rows[still:150]))
        self.assertTrue(all(r.shown == [BLUE] * STRAND_LEN for r in rows[150:]))     # no fade: it would strobe

    def test_the_theme_keeps_exactly_what_the_fans_show_on_that_frame(self):
        rows, _ = drive(200, {50: ('theme', 1)})
        picture = rows[50].live
        for row in rows[:50]:
            self.assertEqual(row.shown, row.live)
            self.not_asked(row)
        for row in rows[50:]:
            self.assertEqual(row.shown, picture)
            self.asked(row)
        self.assertNotEqual(rows[120].live, picture)       # the scene went on underneath

    def test_while_a_switch_fades_the_picture_waits_for_the_first_frame_after_it(self):
        rows, _ = drive(300, {50: ('theme', 1)}, switch=(40, 150))
        for row in rows[:151]:
            self.assertEqual(row.shown, row.live)           # moving with the switch
            self.not_asked(row)
        for row in rows[151:]:
            self.assertEqual(row.shown, rows[151].live)     # the new theme alone, on that frame
            self.asked(row)

    def test_choosing_the_theme_again_takes_a_new_picture(self):
        rows, _ = drive(300, {50: ('theme', 1), 180: ('theme', 2)})
        self.assertTrue(all(r.shown == rows[50].live for r in rows[50:180]))
        self.assertTrue(all(r.shown == rows[180].live for r in rows[180:]))
        self.assertNotEqual(rows[50].live, rows[180].live)
        for row in rows[50:]:
            self.asked(row)

    def test_the_theme_while_a_colour_is_held_and_a_colour_while_the_picture_is_held_step(self):
        rows, _ = drive(300, {10: ('color', RED), 180: ('theme', 1)})
        still = first(rows, lambda r: r.held)
        self.assertTrue(all(r.shown == [RED] * STRAND_LEN for r in rows[still:180]))
        self.assertTrue(all(r.shown == rows[180].live for r in rows[180:]))
        for row in rows[still:]:
            self.asked(row)
        rows, _ = drive(300, {10: ('theme', 1), 180: ('color', GREEN)})
        self.assertTrue(all(r.shown == rows[10].live for r in rows[10:180]))
        self.assertTrue(all(r.shown == [GREEN] * STRAND_LEN for r in rows[180:]))
        for row in rows[10:]:
            self.asked(row)

    def assert_lets_go(self, rows, off, still):
        """From frame `off` nothing is asked; the fans keep `still` exactly until
        RELEASE_S after it, then fade back to the moving scene over FADE_OUT_S
        by smoothstep and are the scene alone after. Returns the frame the fade began."""
        t_off = rows[off].t
        moving = first(rows, lambda r: r.shown != still, off)
        fade = moving - 1                                   # its first frame is still the still picture
        self.assertGreaterEqual(rows[fade].t - t_off, RELEASE_S - 1e-9)
        self.assertLess(rows[fade - 1].t - t_off, RELEASE_S)
        t1 = rows[fade].t
        for n, row in enumerate(rows[off:], off):
            self.not_asked(row)
            if n <= fade:
                self.assertEqual(row.shown, still)
            elif row.t - t1 < FADE_OUT_S:
                x = smoothstep((row.t - t1) / FADE_OUT_S)
                self.same(row.shown, [mix(a, b, x) for a, b in zip(still, row.live)], n)
            else:
                self.assertEqual(row.shown, row.live)
        return fade

    def test_off_lets_go_at_once_rests_then_fades_back_to_the_moving_theme(self):
        rows, hold = drive(400, {10: ('color', GREEN), 150: None})
        self.assert_lets_go(rows, 150, [GREEN] * STRAND_LEN)
        self.assertIsNone(hold.look)                        # done: nothing more to do
        rows, hold = drive(400, {10: ('theme', 1), 150: None})
        self.assert_lets_go(rows, 150, rows[10].live)
        self.assertIsNone(hold.look)

    def test_a_choice_while_they_rest_steps_and_asks_again(self):
        rows, _ = drive(300, {10: ('color', GREEN), 150: None, 170: ('color', RED)})     # 0.21 s after Off
        for row in rows[150:170]:
            self.not_asked(row)
            self.assertEqual(row.shown, [GREEN] * STRAND_LEN)
        for row in rows[170:]:
            self.asked(row)
            self.assertEqual(row.shown, [RED] * STRAND_LEN)
        rows, _ = drive(300, {10: ('color', GREEN), 150: None, 170: ('theme', 1)})
        for row in rows[170:]:
            self.asked(row)
            self.assertEqual(row.shown, rows[170].live)     # what the theme shows under them

    def test_a_choice_in_the_fade_back_starts_from_what_the_fans_show(self):
        rows, _ = drive(400, {10: ('color', GREEN), 150: None, 210: ('color', RED)})
        t1 = rows[first(rows, lambda r: r.shown != [GREEN] * STRAND_LEN, 150) - 1].t
        t2 = rows[210].t
        self.assertLess(t1, t2)
        self.assertLess(t2 - t1, FADE_OUT_S)                # chosen while it fades back
        done = first(rows, lambda r: r.held, 210)
        self.assertEqual(done - 210, math.ceil(FADE_IN_S * FPS))
        for n, row in enumerate(rows[210:done], 210):       # the fade back goes on under the new fade
            self.not_asked(row)
            back = smoothstep((row.t - t1) / FADE_OUT_S)
            x = smoothstep((row.t - t2) / FADE_IN_S)
            self.same(row.shown, [mix(mix(GREEN, c, back), RED, x) for c in row.live], n)
        for row in rows[done:]:
            self.asked(row)
            self.assertEqual(row.shown, [RED] * STRAND_LEN)
        rows, _ = drive(400, {10: ('color', GREEN), 150: None, 210: ('theme', 1)})
        back = smoothstep((rows[210].t - t1) / FADE_OUT_S)
        picture = [mix(GREEN, c, back) for c in rows[210].live]
        self.same(rows[210].shown, picture)                 # the mix, as the fans show it
        for row in rows[210:]:
            self.asked(row)
            self.assertEqual(row.shown, rows[210].shown)

    def test_off_while_a_colour_fades_in_turns_back_from_what_the_fans_show(self):
        rows, hold = drive(300, {10: ('color', RED), 30: None})
        t0, t1 = rows[10].t, rows[30].t
        for n, row in enumerate(rows[10:], 10):
            self.not_asked(row)                             # never asked: it never stood still
            if n >= 30 and row.t - t1 >= FADE_OUT_S:
                self.assertEqual(row.shown, row.live)
                continue
            x = smoothstep((row.t - t0) / FADE_IN_S)
            back = smoothstep((row.t - t1) / FADE_OUT_S) if n >= 30 else 0.0
            self.same(row.shown, [mix(mix(c, RED, x), c, back) for c in row.live], n)
        self.assertIsNone(hold.look)

    def test_a_colour_while_another_fades_in_fades_from_what_the_fans_show(self):
        rows, _ = drive(300, {10: ('color', RED), 30: ('color', BLUE)})
        t0, t1 = rows[10].t, rows[30].t
        done = first(rows, lambda r: r.held)
        self.assertEqual(done - 30, math.ceil(FADE_IN_S * FPS))
        for n, row in enumerate(rows[30:done], 30):
            x0, x1 = smoothstep((row.t - t0) / FADE_IN_S), smoothstep((row.t - t1) / FADE_IN_S)
            self.same(row.shown, [mix(mix(c, RED, x0), BLUE, x1) for c in row.live], n)
        self.assertTrue(all(r.shown == [BLUE] * STRAND_LEN for r in rows[done:]))

    def test_a_switch_never_reaches_a_held_colour_and_its_ask_stands(self):
        rows, _ = drive(400, {10: ('color', RED)}, switch=(100, 280))
        still = first(rows, lambda r: r.held)
        for n, row in enumerate(rows[still:], still):
            self.asked(row)
            self.assertEqual(row.shown, [RED] * STRAND_LEN)
            if 100 <= n <= 280:                             # engine.warp_asked keeps what the hold holds
                age = (n - 100) / FPS
                self.assertEqual(engine.warp_asked(row.warp, ALL, age, row.held), row.warp)
                if age < min(engine.FAN_DELAY.values()) + engine.FADE_S:
                    self.assertEqual(engine.warp_asked(row.warp, ALL, age), {})    # as a scene's would not be

    def test_a_switch_lets_the_picture_go_and_takes_the_new_themes_after_it(self):
        rows, _ = drive(500, {20: ('theme', 1)}, switch=(150, 330))
        for row in rows[20:150]:
            self.asked(row)
            self.assertEqual(row.shown, rows[20].live)
        fade = self.assert_lets_go(rows[:331], 150, rows[20].live)
        self.assertLess(fade + FADE_OUT_S * FPS, 330)       # back with the switch before it is over
        for row in rows[331:]:
            self.asked(row)
            self.assertEqual(row.shown, rows[331].live)     # the new theme, the first frame after
        self.assertTrue(all(r.held == () for r in rows[150:331]))

    def test_the_hold_says_which_frame_its_picture_was_taken_on_and_only_while_the_fans_stand_on_one(self):
        """Hold.picture: what the beat's line tells a slave, so that it holds its own
        fans on its own picture of the same moment (leading.settings_of)."""
        def pictures(frames, choices, **more):
            choices, said = dict(choices), []
            hold, frame, choice = Hold(), Frame(), None
            switch = more.get('switch')
            for n in range(frames):
                t = 10.0 + n / FPS
                choice = choices.get(n, choice)
                frame.clear()
                frame.buf[:] = scene(t)
                hold.apply(frame, choice, t, ALL, switch is not None and switch[0] <= n <= switch[1])
                said.append(hold.picture)
            return said
        at = lambda n: 10.0 + n / FPS
        said = pictures(300, {50: ('theme', 1), 180: ('theme', 2), 250: None})
        self.assertEqual(set(said[:50]), {None})
        self.assertEqual(set(said[50:180]), {at(50)})                   # the frame it was taken on, for as long as it stands
        self.assertEqual(set(said[180:250]), {at(180)})                 # the theme key again: a new picture, a new frame
        self.assertEqual(set(said[250:]), {None})                       # off: none, from that very frame
        said = pictures(200, {30: ('color', RED), 120: ('theme', 1), 160: ('color', BLUE)})
        self.assertEqual(set(said[:120]), {None})                       # a colour is no picture
        self.assertEqual(set(said[120:160]), {at(120)})
        self.assertEqual(set(said[160:]), {None})
        said = pictures(500, {20: ('theme', 1)}, switch=(150, 330))     # a change of theme: let go, and the new theme's after it
        self.assertEqual(set(said[20:150]), {at(20)})
        self.assertEqual(set(said[150:331]), {None})
        self.assertEqual(set(said[331:]), {at(331)})
        said = pictures(300, {50: ('theme', 1)}, switch=(40, 150))      # chosen while a change still fades: none until it is taken
        self.assertEqual(set(said[:151]), {None})
        self.assertEqual(set(said[151:]), {at(151)})

    def test_a_fan_taken_over_is_left_alone_and_one_given_back_steps_in(self):
        rows, _ = drive(400, {10: ('color', RED)}, fans={100: ALL - {18}, 200: ALL})
        for row in rows[100:200]:
            self.asked(row, ALL - {18})
            self.assertEqual(part(row.shown, 18), part(row.live, 18))      # not painted
            self.assertTrue(all(part(row.shown, ch) == [RED] * len(FAN_LEDS[ch]) for ch in ALL - {18}))
        for row in rows[200:]:
            self.asked(row)
            self.assertEqual(row.shown, [RED] * STRAND_LEN)
        rows, _ = drive(400, {10: ('theme', 1)}, fans={100: ALL - {15}, 200: ALL})
        for row in rows[100:200]:
            self.asked(row, ALL - {15})
            self.assertEqual(part(row.shown, 15), part(row.live, 15))
        for row in rows[200:]:
            self.asked(row)
            for ch in ALL:                                  # it came back with what it shows then
                self.assertEqual(part(row.shown, ch), part(rows[200 if ch == 15 else 10].live, ch))

    def test_a_fan_given_back_while_the_picture_rests_stands_still_once_it_is_asked_again(self):
        """The theme's picture held on four fans, let go by a switch (or by Off,
        a switch starting while they rest), the other fans given back 0.2 s
        later and the theme pressed again while the switch fades: every fan is
        asked again at once, the four on their picture and each given-back one
        on what it shows on that frame, and no asked fan moves until the new
        theme's picture is taken after the switch."""
        some = frozenset({2, 3, 4, 5})
        for choices, switch in (({10: ('theme', 1), 90: ('theme', 2)}, (60, 250)),               # let go by the switch
                                ({10: ('theme', 1), 60: None, 90: ('theme', 2)}, (75, 250))):    # by Off, then a switch
            rows, _ = drive(400, choices, fans={0: some, 80: ALL}, switch=switch)
            self.assertLess(rows[90].t - rows[60].t, RELEASE_S)    # pressed again while they rest
            for row in rows[90:]:
                self.asked(row)
            for n, row in enumerate(rows[90:251], 90):
                for ch in ALL:                              # still from the frame they are asked
                    self.assertEqual(part(row.shown, ch), part(rows[10 if ch in some else 90].live, ch), (n, ch))
            for row in rows[251:]:
                self.assertEqual(row.shown, rows[251].live)     # the new theme, the first frame after

    def test_a_fan_that_left_while_the_picture_rested_comes_back_on_what_it_shows_then(self):
        """The theme's picture held on every fan and let go (by a switch, or by Off
        and then a switch); fan 15 taken over through the API while they rest; the
        theme pressed again while the switch fades, so the others are asked again
        at once; fan 15 given back before the switch is over. The module's word:
        one given back steps "into the held picture with what it shows on that
        frame". So from that frame it stands still on what it showed then, not on
        its part of the picture it left, until the new theme's picture is taken
        after the switch."""
        for choices, switch in (({10: ('theme', 1), 90: ('theme', 2)}, (60, 250)),               # let go by the switch
                                ({10: ('theme', 1), 60: None, 90: ('theme', 2)}, (75, 250))):    # by Off, then a switch
            rows, _ = drive(400, choices, fans={70: ALL - {15}, 120: ALL}, switch=switch)
            self.assertLess(rows[90].t - rows[60].t, RELEASE_S)    # pressed again while they rest
            for n, row in enumerate(rows[90:120], 90):
                self.asked(row, ALL - {15})
                self.assertEqual(part(row.shown, 15), part(row.live, 15), n)       # taken over: not painted
            for n, row in enumerate(rows[120:251], 120):
                self.asked(row)
                for ch in ALL:                              # given back: still from the frame it came back on
                    self.assertEqual(part(row.shown, ch), part(rows[120 if ch == 15 else 10].live, ch), (n, ch))
            for row in rows[251:]:
                self.assertEqual(row.shown, rows[251].live)     # the new theme, the first frame after

    def test_the_scenes_own_time_warp_waits_while_the_hold_has_the_fans(self):
        asks = {18: timewarp.turning(), 3: timewarp.frozen()}
        own = ALL - {3}
        rows, _ = drive(400, {50: ('color', RED), 200: None}, fans={0: own}, asks=asks)
        still = first(rows, lambda r: r.held)
        for row in rows[:50]:
            self.assertEqual(row.warp, asks)                # untouched while nothing is chosen
        for row in rows[50:still]:
            self.assertEqual(row.warp, {3: timewarp.frozen()})      # fading: none for its own fans
        for row in rows[still:200]:
            self.assertEqual(row.warp, {**{ch: FROZEN for ch in own}, 3: timewarp.frozen()})
        back = first(rows, lambda r: r.warp == asks, 200)
        self.assertGreaterEqual(rows[back].t - rows[200].t, RELEASE_S + FADE_OUT_S - 1e-9)
        for row in rows[200:back]:
            self.assertEqual(row.warp, {3: timewarp.frozen()})
        for row in rows[back:]:
            self.assertEqual(row.warp, asks)                # all done: the scene's again

    def test_the_hold_passes_the_projects_own_check(self):
        """tests/warp_check.py, which holds a scene's frames to Time Warp's
        limits, on the hold's frames: a colour, and the theme's picture."""
        for choice in (('color', RED), ('theme', 1)):
            rows, _ = drive(round(6.0 * FPS), {40: choice, round(4.0 * FPS): None})
            check = warp_check.Check()
            for row in rows:
                check.feed(row.t, types.SimpleNamespace(buf=row.shown, warp=row.warp))
            told = check.done()
            self.assertEqual(told['drift'], 0.0)
            on = first(rows, lambda r: r.held)
            self.assertEqual(sorted(told['changes']),
                             sorted([(rows[on].t, ch, None, FROZEN) for ch in ALL]
                                    + [(rows[round(4.0 * FPS)].t, ch, FROZEN, None) for ch in ALL]))

    # -- the left dial: which way the blades seem to turn ----------------------
    def test_the_dials_way_is_asked_for_every_held_fan_and_moves_no_colour(self):
        """A colour and the theme's picture, the dial turned while they are held
        (and a fan taken over meanwhile): every held fan is asked for the dial's
        setting from the frame it changes, and no held fan's colour moves, on a
        turn's frame or any other. (Each turn here comes MIN_STATE_S or more after
        the fans' last change; one that comes sooner waits: the tests below.)"""
        turns = {150: CW_SLOW, 240: CCW_FAST, 380: TURNS[5], 460: FROZEN}
        for choice in (('color', RED), ('theme', 1)):
            rows, _ = drive(520, {20: choice}, fans={230: ALL - {18}, 300: ALL}, turns=turns)
            on = first(rows, lambda r: r.held)
            setting, before = FROZEN, frozenset()       # the frame before the first was not held
            for n, row in enumerate(rows[on:], on):
                setting = turns.get(n, setting)
                own = ALL - {18} if 230 <= n < 300 else ALL
                self.assertEqual(row.warp, {ch: setting for ch in own}, n)
                self.assertEqual(set(row.held), own)
                self.assertTrue(timewarp.valid(setting))
                for ch in own & before:                     # held on both frames: not a bit moved
                    self.assertEqual(part(row.shown, ch), part(rows[n - 1].shown, ch), (n, ch))
                before = own

    def test_a_way_set_before_the_fans_stand_still_is_asked_from_their_first_frame(self):
        rows, _ = drive(200, {20: ('color', BLUE)}, turns={25: CCW_FAST})
        on = first(rows, lambda r: r.held)
        self.assertEqual(rows[on].warp, {ch: CCW_FAST for ch in ALL})
        self.assertTrue(all(r.warp == {} for r in rows[:on]))      # nothing asked while they fade in

    def test_the_way_is_let_go_with_the_fans_and_nothing_is_asked_after_off(self):
        rows, hold = drive(400, {10: ('color', GREEN), 150: None}, turns={100: TURNS[6]})
        self.assertEqual(rows[149].warp, {ch: TURNS[6] for ch in ALL})
        self.assert_lets_go(rows, 150, [GREEN] * STRAND_LEN)
        self.assertIsNone(hold.look)

    def test_with_the_dial_turned_the_hold_passes_the_projects_own_check(self):
        """tests/warp_check.py on a colour held, the dial turned once and the fans
        let go later: still light throughout, every change a valid setting. (A
        hand on the dial may make more changes than the budget warp_check holds a
        scene to: the page is not held to it, and docs/TIMEWARP.md says why.)"""
        on, turn, off = 40, round(2.5 * FPS), round(12.0 * FPS)
        rows, _ = drive(round(13.0 * FPS), {on: ('color', RED), off: None}, turns={turn: CCW_FAST})
        check = warp_check.Check()
        for row in rows:
            check.feed(row.t, types.SimpleNamespace(buf=row.shown, warp=row.warp))
        told = check.done()
        self.assertEqual(told['drift'], 0.0)
        asked = first(rows, lambda r: r.held)
        self.assertEqual(sorted(told['changes']),
                         sorted([(rows[asked].t, ch, None, FROZEN) for ch in ALL]
                                + [(rows[turn].t, ch, FROZEN, CCW_FAST) for ch in ALL]
                                + [(rows[off].t, ch, CCW_FAST, None) for ch in ALL]))

    # -- the dial's places, MIN_STATE_S apart ---------------------------------
    def test_a_quick_turn_is_one_change_at_once_and_the_newest_place_min_state_s_later(self):
        """The dial turned across three places in a quarter of a second, long after
        the fans stood still: the first place is asked at once, the newest one on the
        first frame MIN_STATE_S after it, and the one in between never. A place a
        while later goes at once again, and Off a tenth of a second after it is never
        held back."""
        quick, off = 200, 410
        turns = {quick: TURNS[4], quick + 12: TURNS[5], quick + 24: TURNS[6], quick + 200: TURNS[2]}
        for choice in (('color', RED), ('theme', 1)):
            rows, _ = drive(off + 100, {20: choice, off: None}, turns=turns)
            on = first(rows, lambda r: r.held)
            newest = first(rows, lambda r: r.t - rows[quick].t >= timewarp.MIN_STATE_S, quick)
            self.assertEqual(changes([r.warp for r in rows], on),
                             [(on, FROZEN), (quick, TURNS[4]), (newest, TURNS[6]), (quick + 200, TURNS[2]),
                              (off, None)], choice)
            self.assertLess(rows[newest - 1].t - rows[quick].t, timewarp.MIN_STATE_S)

    def test_the_first_place_waits_min_state_s_after_the_fans_are_first_asked(self):
        """Turned just after the fans stand still in a colour, or on the theme's
        picture: they are asked to stand still from the frame they are first asked,
        and the place from the first frame MIN_STATE_S after that."""
        for choice in (('color', BLUE), ('theme', 1)):
            rows, _ = drive(300, {20: choice})
            on = first(rows, lambda r: r.held)
            rows, _ = drive(300, {20: choice}, turns={on + 5: CCW_FAST})
            later = first(rows, lambda r: r.t - rows[on].t >= timewarp.MIN_STATE_S, on)
            self.assertEqual(changes([r.warp for r in rows], on), [(on, FROZEN), (later, CCW_FAST)], choice)

    def test_the_place_the_beat_says_is_the_one_the_fans_are_asked(self):
        """warp_page.place, the blades' way the engine says it plays (from
        Hold.setting): the place of each setting of TURNS, and the dial's own while
        no fan is asked, or for any setting that is none of them, so the frame loop
        never raises there."""
        self.assertEqual([warp_page.place(s, 9) for s in TURNS], [-3, -2, -1, 0, 1, 2, 3])
        for other in (None, timewarp.frozen(double=True), (9, 9, False), 'x', [1]):
            self.assertEqual(warp_page.place(other, 2), 2, other)
        hold, frame = Hold(), Frame()
        self.assertIsNone(hold.setting)
        hold.apply(frame, ('theme', 1), 10.0, ALL, False, CW_SLOW)
        self.assertEqual((hold.setting, warp_page.place(hold.setting, 0)), (CW_SLOW, 1))
        hold.apply(frame, None, 10.1, ALL, False, CW_SLOW)
        self.assertIsNone(hold.setting)                     # Off: none asked

    def test_a_fan_given_back_keeps_its_first_setting_min_state_s_too(self):
        """A fan the owner gives back through the API while the fans are held is
        asked what the others are from that frame, and the next place waits
        MIN_STATE_S for it too: no fan keeps a setting less than that."""
        back = 300
        rows, _ = drive(500, {20: ('color', RED)}, fans={150: ALL - {18}, back: ALL},
                        turns={100: CW_SLOW, back + 10: CCW_FAST})
        self.assertEqual(rows[back - 1].warp, {ch: CW_SLOW for ch in ALL - {18}})
        self.assertEqual(rows[back].warp, {ch: CW_SLOW for ch in ALL})
        later = first(rows, lambda r: r.t - rows[back].t >= timewarp.MIN_STATE_S, back)
        self.assertEqual(changes([r.warp for r in rows], back), [(back, CW_SLOW), (later, CCW_FAST)])


class HubModel:
    """The hub behind timewarp.Link, as the engine learns of it: one request at
    a time, the newest wish going next, each answered timewarp.hold_ms(fans in
    it) after it went (seconds(n) to change that), and what the hub holds known
    only from an answer (Link.sent, so Link.holding). lets_go=False: a door that
    refuses every request that lets a fan go. applying: (from, to) of each
    request, while the hub holds every fan's colours (the door's strobingSet
    keeps the device to itself)."""

    def __init__(self, seconds=lambda n: timewarp.hold_ms(n) / 1000.0, lets_go=True):
        self.seconds, self.lets_go = seconds, lets_go
        self.sent, self.wanted, self.going, self.until, self.applying = {}, {}, None, None, []
        self.not_before = float('-inf')

    def at(self, t):
        if self.going is not None and t >= self.until:
            if self.lets_go or all(self.going.values()):
                self.sent.update(self.going)
            else:                               # refused: Link asks again RETRY_S later
                self.not_before = t + timewarp.RETRY_S
            self.going = None
        if self.going is None and t >= self.not_before:
            due = {ch: self.wanted.get(ch) for ch in FAN_LEDS if self.wanted.get(ch) != self.sent.get(ch)}
            if due:
                self.going, self.until = due, t + self.seconds(len(due))
                self.applying.append((t, self.until))

    def show(self, warp, t):
        self.wanted = dict(warp)
        self.at(t)

    def holding(self, fans):
        return [ch for ch in fans if self.sent.get(ch)]

    def held(self):
        return {ch for ch, setting in self.sent.items() if setting}


Sent = namedtuple('Sent', 't out plain asked made hub busy')


class SentBytesTests(unittest.TestCase):
    """What the engine sends for the hold, frame by frame: what the hold
    painted, through warp_asked, warp_still, warp_made_up and warp_boost (on a
    HubModel, as Link.holding answers), pack_colors and warp_pack, as run()
    does, while the brightness knob turns. Measured on each fan's bytes as
    warp_check measures colours: the numbers the fan is given stand still from
    the frame it is asked until RELEASE_S after it is let go, but on the frame
    of a step chosen on purpose; what is sent on top of them is the make-up
    (warp_boost), from the hub's answer that takes the fan to the hub's answer
    that lets it go. So the bytes move at a step, as the make-up comes, and as
    it goes once the hub no longer holds the fan; never as the fan is let go."""

    def sent(self, rows, brightness, hub=None):
        """[Sent]: each fan's bytes as sent (out), and as they are without the
        make-up (plain); the fans asked, made up and held by the hub; whether
        the hub is applying a request. brightness(t) is the knob."""
        hub = hub or HubModel()
        held, made, out = {}, frozenset(), []
        def fans(payload):
            return {ch: bytes(payload[3 * a:3 * b]) for ch, (a, b) in SPANS.items()}
        for row in rows:
            k, buf = brightness(row.t), list(row.shown)
            asked = engine.warp_asked(row.warp, ALL, None, row.held)
            hub.show(asked, row.t)
            if asked or held:
                engine.warp_still(held, asked, k, row.t)
            plain = engine.warp_pack(engine.pack_colors(buf, k), buf, held, k)
            made = engine.warp_made_up(hub.holding(held), asked, made) if held else frozenset()
            if made:
                engine.warp_boost(buf, made, held, k)
            payload = engine.pack_colors(buf, k)
            if held:
                payload = engine.warp_pack(payload, buf, held, k)
            out.append(Sent(row.t, fans(payload), fans(plain), set(asked), set(made), hub.held(),
                            hub.going is not None))
        return out

    def assert_still(self, sent, steps=()):
        """Every fan, from the frame it is asked until RELEASE_S after it is let
        go: its numbers stand still but on the frames in `steps`; what is sent
        is those numbers, made up or not, and it moves only at a step, as the
        make-up comes (to an asked fan) or as it goes (once the hub no longer
        holds the fan). Returns (came, went), all fans together."""
        came = went = 0
        for ch in FAN_LEDS:
            numbers = before = free_at = None
            asked_before = made_before = False
            for n, s in enumerate(sent):
                asked, made = ch in s.asked, ch in s.made
                if asked:
                    free_at = None
                elif asked_before:                      # let go on this frame
                    free_at = s.t + RELEASE_S
                asked_before = asked
                if not made:
                    self.assertEqual(s.out[ch], s.plain[ch], (ch, n))
                if not asked and ch not in s.hub:
                    self.assertFalse(made, (ch, n))     # gone as soon as the hub lets go
                if not (asked or (free_at is not None and s.t < free_at - 1e-9)):
                    numbers = before = None             # free: anything goes
                    made_before = made
                    continue
                if numbers is None or n in steps:
                    numbers = s.plain[ch]
                self.assertEqual(s.plain[ch], numbers, (ch, n))
                if before is not None and n not in steps:
                    if made and not made_before:
                        came += 1
                        self.assertTrue(asked, (ch, n))             # only ever to an asked fan
                    elif made_before and not made:
                        went += 1
                        self.assertNotIn(ch, s.hub, (ch, n))        # only once the hub let it go
                    else:
                        self.assertEqual(s.out[ch], before, (ch, n))
                before, made_before = s.out[ch], made
        return came, went

    def knob(self, t):
        """The brightness knob turning all through: 0.5 at first (room for the
        make-up), then down, up and down again, in steps a frame apart."""
        return 0.5 if t < 11.0 else 0.3 if t < 11.6 else 0.9 if t < 12.3 else 0.62 if t < 13.1 else 0.45

    def test_a_colour_held_and_let_go_keeps_its_numbers_while_the_knob_turns(self):
        off = round(2.5 * FPS)
        rows, _ = drive(round(5.0 * FPS), {20: ('color', RED), off: None})
        sent = self.sent(rows, self.knob)
        self.assertEqual(self.assert_still(sent), (12, 12))     # the make-up came once and went once, each fan
        on = first(rows, lambda r: r.held)
        self.assertEqual(sent[on].out[1][:3], bytes((127, 0, 0)))          # red at the knob's 0.5,
        self.assertEqual(sent[on + 60].out[1][:3], bytes((255, 0, 0)))     # made up to what it looks
        self.assertEqual(sent[off].out, sent[off - 1].out)      # the Off frame moves nothing
        gone = first(sent, lambda s: not s.made, off)
        self.assertEqual((sent[gone - 1].hub, sent[gone].hub), (ALL, set()))    # gone with the hub's answer
        self.assertGreaterEqual(sent[gone].t - sent[off].t, timewarp.hold_ms(12) / 1000.0 - 1e-9)
        self.assertLess(sent[gone].t - sent[off].t, RELEASE_S)  # inside the fans' rest
        self.assertEqual(sent[gone].out[1][:3], bytes((127, 0, 0)))
        self.assertEqual(len({sent[n].plain[1] for n in range(on, off + 37)}), 1)     # the knob waited

    def test_steps_on_purpose_are_the_only_other_moves(self):
        choices = {20: ('theme', 1), 120: ('color', BLUE), 220: ('theme', 2), 300: None,
                   320: ('color', GREEN), 420: None}
        rows, _ = drive(560, choices)
        sent = self.sent(rows, self.knob)
        self.assert_still(sent, steps={120, 220, 320})
        for n in (120, 220):                            # each a real step, on that one frame
            self.assertNotEqual(sent[n].plain, sent[n - 1].plain)
            self.assertEqual(sent[n].plain, sent[n + 1].plain)

    def test_the_dial_moves_no_numbers_only_the_hubs_setting(self):
        """The dial turned three times while a colour and while the theme's
        picture are held, at full brightness as the page has it: the numbers the
        fans are given never move for it; the hub gets one request a turn and
        holds every fan in Time Warp throughout."""
        turns = {150: CW_SLOW, 230: TURNS[2], 330: TURNS[6]}
        for choice in (('color', RED), ('theme', 1)):
            rows, _ = drive(450, {20: choice}, turns=turns)
            hub = HubModel()
            sent = self.sent(rows, lambda t: 1.0, hub)
            self.assert_still(sent)
            on = first(rows, lambda r: r.held)
            took = first(sent, lambda s: s.hub)
            for ch in ALL:
                self.assertEqual(len({s.out[ch] for s in sent[took:]}), 1, ch)     # not a byte moved
            self.assertEqual(len(hub.applying), 1 + len(turns))
            self.assertEqual([round((a - rows[on].t) * FPS) for a, _ in hub.applying],
                             [0] + [n - on for n in turns])          # each sent on the frame it was turned
            self.assertTrue(all(s.hub == ALL for s in sent[took:]))
            self.assertEqual(hub.sent, {ch: TURNS[6] for ch in ALL})

    def test_a_switch_does_not_move_a_held_colours_numbers(self):
        rows, _ = drive(500, {10: ('color', RED)}, switch=(150, 330))
        self.assertEqual(self.assert_still(self.sent(rows, self.knob)), (12, 0))

    def test_let_go_before_the_hub_took_them_the_fans_never_get_the_make_up(self):
        """Off 0.1 s after the fans are asked: the hub answers that it took them
        after they were let go, and they get no make-up then, which would be one
        more change while they may be frozen. Their bytes never move."""
        rows, _ = drive(round(4.0 * FPS), {20: ('color', RED)})
        on = first(rows, lambda r: r.held)
        rows, _ = drive(round(4.0 * FPS), {20: ('color', RED), on + 10: None})
        hub = HubModel()
        sent = self.sent(rows, self.knob, hub)
        self.assertEqual(self.assert_still(sent), (0, 0))
        self.assertTrue(any(s.hub for s in sent))       # the hub did take them, for a while
        self.assertEqual({s.out[1] for s in sent[on:on + 10 + 37]}, {sent[on].out[1]})

    def test_the_make_up_ends_release_s_after_the_let_go_at_the_latest(self):
        """A hub slower than RELEASE_S to let the fans go (0.6 s a request): the
        make-up ends as they leave warp_held, while the hub is still applying
        the off, which holds every fan's colours, so the change reaches them
        once they are free. A door that refuses the off: it ends there too,
        while the hub may still hold them (the one change left on a frozen fan,
        when the door fails)."""
        off = round(2.5 * FPS)
        rows, _ = drive(round(5.0 * FPS), {20: ('color', RED), off: None})
        for hub, applying in ((HubModel(lambda n: 0.6), True), (HubModel(lets_go=False), False)):
            sent = self.sent(rows, self.knob, hub)
            gone = first(sent, lambda s: not s.made, off)
            self.assertGreaterEqual(sent[gone].t - sent[off].t, RELEASE_S - 1e-9)
            self.assertLess(sent[gone - 1].t - sent[off].t, RELEASE_S)
            self.assertEqual(sent[gone].busy, applying)
            self.assertEqual(sent[gone].hub, ALL)           # no answer that lets them go, yet or ever
            self.assertEqual({s.out[1] for s in sent[off:gone]}, {sent[off - 1].out[1]})   # unmoved till then


class Moving:
    """A scene for engine.run(): its fans never stand still; the desk lights get the washes."""
    WHICH = 0.0

    def render(self, frame, t, dt):
        frame.buf[:] = scene(t, self.WHICH)


class Other(Moving):
    WHICH = 1.0


class Dim(Moving):
    """Moving, at a fifth: every fan's brightest LED under 45 of 255, so a
    picture of it held at full brightness gets the whole make-up (timewarp.GAIN)."""
    def render(self, frame, t, dt):
        frame.buf[:] = dim(t)


def dim(t):
    return [(r * 0.2, g * 0.2, b * 0.2) for r, g, b in scene(t)]


class FakeLink:
    """timewarp.Link without the door: what run() showed it, frame by frame,
    and a HubModel behind it on run()'s own clock (FakeLink.clock)."""
    made = []
    clock = None
    hub_model = HubModel

    def __init__(self, *args, **kwargs):
        self.shown, self.hub = [], FakeLink.hub_model()
        FakeLink.made.append(self)

    def start(self):
        pass

    def show(self, warp, connection):
        self.shown.append(dict(warp))
        self.hub.show(warp, FakeLink.clock())

    def holding(self, fans):
        self.hub.at(FakeLink.clock())
        return self.hub.holding(fans)

    def close(self):
        pass


def run_engine(seconds, actions=(), hold=True, hub=HubModel, scene='test-a', watch=None):
    """engine.run() on a virtual clock at 95 fps with every device faked, the
    hub's door too (FakeLink, with hub() behind it), and Controls' shortcuts,
    monitor and screen saver mocked: actions [(s, act(ctl, state))] run on the
    first frame at or after s (Controls reads the same clock, so a press's time
    is that frame's). Returns (sent, link, ctl): sent[device] = [(s, payload)]."""
    from ledlab import controls
    clock, sent, made, todo = [1000.0], {}, [], sorted(actions, key=lambda a: a[0])

    class Device:
        def __init__(self, name, opener=None):
            self.name, self.opening, self.reason = name, None, None
            self.client, self.connections = object(), 1

        def poll(self, now, wanted=True):
            return True

        def submit(self, payload):
            if self.name == 'deck':
                payload = payload[0]
            sent.setdefault(self.name, []).append((clock[0] - 1000.0, payload))
        send = submit

        def submit_lcd(self, payload):
            pass

        def submit_rings(self, payload):
            sent.setdefault('rings', []).append((clock[0] - 1000.0, payload))

        def healthy(self):
            return True

        def close(self, restore):
            pass

    class Stop:
        def is_set(self):
            return clock[0] - 1000.0 >= seconds

        def wait(self, delay):
            clock[0] += delay
            return False

    def published(n, now, payloads):
        if watch is not None:                   # what the engine says it plays, as that frame left it
            watch(now, telemetry.playing)
        while todo and now - 1000.0 >= todo[0][0]:
            todo.pop(0)[1](made[0], state)

    real = controls.Controls

    def mocked(state, telemetry):
        ctl = real(state, telemetry)
        ctl.shortcuts, ctl.monitor, ctl.screensaver = Mock(), Mock(on=False), Mock(on=False)
        made.append(ctl)
        return ctl
    state = State(None)
    telemetry = Mock()
    telemetry.publish_frame.side_effect = published
    fake_time = types.SimpleNamespace(monotonic=lambda: clock[0], perf_counter=lambda: clock[0],
                                      time=lambda: clock[0], sleep=lambda s: None)
    FakeLink.made.clear()
    FakeLink.clock, FakeLink.hub_model = (lambda: clock[0] - 1000.0), hub
    with ExitStack() as stack:
        for patcher in (patch.dict(anims.SCENES, {'test-a': Moving, 'test-b': Other, 'test-dim': Dim}),
                        patch.object(engine, 'time', fake_time), patch.object(engine, 'Peripheral', Device),
                        patch.object(controls, 'time', fake_time),
                        patch.object(engine, 'Hub', lambda: Device('fans')),
                        patch.object(engine.deck_icons, 'IconBank', lambda: None),
                        patch.object(engine.timewarp, 'Link', FakeLink),
                        patch.object(engine.controlsmod, 'Controls', mocked),
                        contextlib.redirect_stdout(io.StringIO())):
            stack.enter_context(patcher)
        if not hold:
            stack.enter_context(patch.object(fanhold.Hold, 'apply', lambda self, *args: ()))
        state.controls({'scene': scene})
        engine.run(state, telemetry, Stop(), fps=95)
    return sent, FakeLink.made[0], made[0]


ExitStack = contextlib.ExitStack


def fan_lights(payload):
    return [tuple(payload[i:i + 3]) for i in range(0, len(payload), 3)]


class EngineTests(unittest.TestCase):
    def test_with_nothing_chosen_run_sends_what_it_sends_without_the_hold(self):
        """Off costs nothing: every light gets byte for byte what it gets with the
        hold taken out, through a theme switch and a fan the owner takes over."""
        actions = [(1.0, lambda ctl, state: state.controls({'scene': 'test-b'})),
                   (2.0, lambda ctl, state: state.lighting({'fan-18': {'mode': 'solid', 'color': [0, 9, 90]}})),
                   (2.5, lambda ctl, state: state.controls({'brightness_percent': 40}))]
        with_hold, link, _ = run_engine(4.0, actions)
        without, _, _ = run_engine(4.0, actions, hold=False)
        self.assertEqual(set(with_hold), {'fans', 'keyboard', 'mouse', 'headset-stand', 'mousepad', 'deck', 'rings'})
        for device in with_hold:
            self.assertEqual(with_hold[device], without[device], device)
        self.assertGreater(len(with_hold['fans']), 3.5 * 95)
        self.assertTrue(all(shown == {} for shown in link.shown))

    def test_the_page_holds_every_fan_through_run_and_a_switch(self):
        """The real Controls on the virtual clock: key 8 opens the page, key 0
        (red) holds the fans, a theme switch comes and goes, key 4 lets them go."""
        press = lambda key: (lambda ctl, state: ctl.on_event(('key', key, True)))
        actions = [(0.5, press(8)), (0.6, press(0)),
                   (2.0, lambda ctl, state: state.controls({'scene': 'test-b'})),
                   (4.5, press(4))]
        sent, link, ctl = run_engine(6.5, actions)
        self.assertTrue(ctl.warp.page)                  # still open: choosing never closes it
        ctl.shortcuts.press.assert_not_called()
        rows = [(s, fan_lights(p)) for s, p in sent['fans']]
        asks = link.shown
        self.assertEqual(len(asks), len(rows))
        red = [(255, 0, 0)] * STRAND_LEN

        def after(s0):                                  # a press lands after the frame it came in
            return next(n for n, (s, _) in enumerate(rows) if s >= s0) + 1
        on, chosen, off = next(n for n in range(len(rows)) if asks[n]), after(0.6), after(4.5)
        self.assertEqual(on - chosen, math.ceil(FADE_IN_S * FPS))
        for n, (s, lights) in enumerate(rows):
            if n < on:
                self.assertEqual(asks[n], {}, s)
            elif n < off:                               # through the switch at 2 s too
                self.assertEqual(asks[n], {ch: FROZEN for ch in ALL}, s)
                self.assertEqual(lights, red, s)
            else:
                self.assertEqual(asks[n], {}, s)
                if s - rows[off][0] < RELEASE_S - 1e-9:
                    self.assertEqual(lights, red, s)    # resting as it was let go
                elif s - rows[off][0] > RELEASE_S + FADE_OUT_S + 0.02:     # and the new theme's own again
                    self.assertEqual(lights, fan_lights(engine.pack_colors(scene(s, 1.0), 1.0)), s)
        self.assertGreater(rows[-1][0] - rows[off][0], RELEASE_S + FADE_OUT_S + 0.5)

    def test_in_run_the_engine_says_which_frame_the_held_picture_was_taken_on(self):
        """telemetry.playing, once a frame and whole: its last part is the stopwatch of the
        frame the fans took the theme's picture on, while they stand on one. The beat to
        the slaves is made from it (leading.settings_of)."""
        press = lambda key: (lambda ctl, state: ctl.on_event(('key', key, True)))
        seen = []
        actions = [(0.5, press(8)), (0.6, press(7)),                    # the page, then its theme key
                   (2.0, press(0)),                                     # red
                   (3.0, press(7)),                                     # the theme's picture again
                   (4.0, lambda ctl, state: state.controls({'scene': 'test-b'})),
                   (8.0, press(4))]                                     # off
        run_engine(9.0, actions, watch=lambda now, playing: seen.append((now, playing)))
        self.assertTrue(all(len(playing) == 6 for _, playing in seen))
        at = lambda s0: [(now, playing) for now, playing in seen if now - 1000.0 >= s0]

        def held(first, last):
            return {playing[5] for now, playing in seen if first + 0.05 <= now - 1000.0 < last - 0.05}
        self.assertEqual({playing[5] for now, playing in seen if now - 1000.0 < 0.6}, {None})
        (first,) = held(0.6, 2.0)
        self.assertAlmostEqual(first, 1000.6, delta=0.03)               # the frame the key reached the fans on, by the engine's stopwatch
        self.assertEqual(held(2.0, 3.0), {None})                        # a colour
        (second,) = held(3.0, 4.0)
        self.assertAlmostEqual(second, 1003.0, delta=0.03)
        self.assertEqual(at(4.05)[0][1][:1] + at(4.05)[0][1][5:], ('test-b', None))        # a new theme: let go, in the same frame's word
        (third,) = held(4.0 + engine.SWITCH_S + 0.1, 8.0)               # and the new theme's picture once the change is over
        self.assertGreater(third, 1004.0 + engine.SWITCH_S - 0.03)
        self.assertEqual(held(8.0, 9.0), {None})
        for now, playing in seen:                                       # a picture is only ever said with the theme key's choice
            if playing[5] is not None:
                self.assertEqual(playing[3][0], 'theme')

    def test_in_run_the_make_up_stays_through_off_until_the_hub_lets_go(self):
        """The theme's picture of a dim scene, held at full brightness, is made up
        to timewarp.GAIN times its numbers once the hub has the fans
        (warp_boost). Off: their bytes do not move until the hub has answered
        the request that lets them go; from the next frame they get the plain
        numbers, and keep them until RELEASE_S after the let-go."""
        press = lambda key: (lambda ctl, state: ctl.on_event(('key', key, True)))
        actions = [(0.5, press(8)), (0.6, press(7)), (3.0, press(4))]
        sent, link, _ = run_engine(4.5, actions, scene='test-dim')
        rows = [(s, fan_lights(p)) for s, p in sent['fans']]
        (took_at, took), (left_at, left) = link.hub.applying
        on = next(n for n in range(len(rows)) if link.shown[n])
        off = next(n for n, (s, _) in enumerate(rows) if s >= 3.0) + 1
        picture = dim(rows[on][0])                      # what the fans showed on the frame it was taken
        plain = fan_lights(engine.pack_colors(picture, 1.0))
        made = fan_lights(engine.pack_colors([tuple(c * timewarp.GAIN for c in rgb) for rgb in picture],
                                             1.0))
        self.assertNotEqual(plain, made)
        self.assertEqual((rows[on][0], rows[off][0]), (took_at, left_at))     # each request as it was asked
        for s, lights in rows[on:off]:
            self.assertEqual(lights, plain if s < took else made, s)
        self.assertEqual(rows[off][1], made)            # the Off frame moves nothing
        for s, lights in rows[off:]:
            if s < left:
                self.assertEqual(lights, made, s)       # the hub may still hold them
            elif s - rows[off][0] < RELEASE_S - 1e-9:
                self.assertEqual(lights, plain, s)      # let go: the plain numbers, resting
        self.assertLess(left - left_at, RELEASE_S)

    def test_in_run_a_door_that_never_lets_go_ends_the_make_up_release_s_after_off(self):
        press = lambda key: (lambda ctl, state: ctl.on_event(('key', key, True)))
        actions = [(0.5, press(8)), (0.6, press(7)), (3.0, press(4))]
        sent, link, _ = run_engine(4.0, actions, hub=lambda: HubModel(lets_go=False), scene='test-dim')
        rows = [(s, fan_lights(p)) for s, p in sent['fans']]
        on = next(n for n in range(len(rows)) if link.shown[n])
        off = next(n for n, (s, _) in enumerate(rows) if s >= 3.0) + 1
        self.assertEqual(link.hub.held(), ALL)          # as far as the engine knows, never let go
        picture = dim(rows[on][0])
        made = fan_lights(engine.pack_colors([tuple(c * timewarp.GAIN for c in rgb) for rgb in picture],
                                             1.0))
        gone = next(n for n in range(off, len(rows)) if rows[n][1] != made)
        self.assertGreaterEqual(rows[gone][0] - rows[off][0], RELEASE_S - 1e-9)      # out of warp_held:
        self.assertLess(rows[gone - 1][0] - rows[off][0], RELEASE_S + 1e-9)
        self.assertEqual(rows[gone][1], fan_lights(engine.pack_colors(picture, 1.0)))

    # -- the left dial and the brightness while Time Warp is on ----------------
    DESK = ('keyboard', 'mouse', 'headset-stand', 'mousepad', 'deck')

    def test_in_run_the_left_dial_turns_every_held_fan_and_every_light_is_at_full(self):
        """The brightness at 40 %, red held through the real Controls, the left
        dial turned and pressed, the right dial turned, then Off. While Time
        Warp is on every held fan is asked for the dial's way, its red stands
        at 255, and every other light gets what it gets at 100 %; the saved
        brightness stays 40 throughout; after Off the lights come back to 40 %
        with the fans, and the left dial is the brightness again. (The places
        come MIN_STATE_S or more apart here, so each is asked as it is turned;
        Off, 0.3 s after the last, is never held back.)"""
        event = lambda *ev: (lambda ctl, state: ctl.on_event(ev))
        actions = [(0.0, lambda ctl, state: state.controls({'brightness_percent': 40})),
                   (0.5, event('key', 8, True)), (0.6, event('key', 0, True)),
                   (1.5, event('rotate', 0, 3)), (2.0, event('rotate', 0, 2)),     # five clicks: a place
                   (2.9, event('rotate', 0, -10)),                                 # two places back
                   (3.2, event('rotate', 1, -5)),                                  # the fans' speed
                   (3.8, event('enc', 0, True)),                                   # standing still again
                   (4.7, event('rotate', 0, 15)),
                   (5.0, event('key', 4, True)),
                   (7.0, event('rotate', 0, -5))]                                  # the brightness again
        saved = []
        watch = [(s, lambda ctl, state: saved.append(state.view()['brightness_percent']))
                 for s in (0.3, 1.0, 2.0, 3.0, 4.0, 4.9, 5.5, 6.5)]
        sent, link, ctl = run_engine(7.5, actions + watch)
        rows = [(s, fan_lights(p)) for s, p in sent['fans']]
        asks = link.shown

        def after(s0):                                  # a turn lands after the frame it came in
            return next(n for n, (s, _) in enumerate(rows) if s >= s0) + 1
        on, off = next(n for n in range(len(rows)) if asks[n]), after(5.0)
        ways = [(on, FROZEN), (after(2.0), CW_SLOW), (after(2.9), TURNS[2]), (after(3.8), FROZEN),
                (after(4.7), TURNS[6]), (off, None)]
        red = [(255, 0, 0)] * STRAND_LEN
        for (start, setting), (end, _) in zip(ways, ways[1:]):
            for n in range(start, end):
                self.assertEqual(asks[n], {ch: setting for ch in ALL}, rows[n][0])
                self.assertEqual(rows[n][1], red, rows[n][0])               # full red, not 40 %
        self.assertTrue(all(a == {} for a in asks[off:]))
        self.assertEqual(saved, [40] * 8)                                   # never written by Time Warp
        self.assertEqual(ctl.state.view()['brightness_percent'], 30)       # the brightness again after Off
        self.assertEqual(ctl.state.view()['fan_percent'], 40)              # the right dial throughout

        # every other light: as at 100 % while on, as at 40 % once back
        full, _, _ = run_engine(7.5, [(0.0, lambda ctl, state: state.controls({'brightness_percent': 100}))])
        dimmed, _, _ = run_engine(7.5, [(0.0, lambda ctl, state: state.controls({'brightness_percent': 40}))])
        t_on, t_off = rows[after(0.6) - 1][0], rows[off][0]
        back = t_off + RELEASE_S + fanhold.FADE_OUT_S
        for device in self.DESK:
            got, at_full, at_40 = sent[device], dict(full[device]), dict(dimmed[device])
            during = [(s, p) for s, p in got if t_on + 0.02 < s < t_off + RELEASE_S - 0.02]
            later = [(s, p) for s, p in got if back + 0.02 < s < 6.9]
            self.assertGreater(len(during), 20, device)
            self.assertGreater(len(later), 5, device)
            for s, payload in during:
                self.assertEqual(payload, at_full[s], (device, s))
            for s, payload in later:
                self.assertEqual(payload, at_40[s], (device, s))
            coming = [(s, p) for s, p in got if t_off + RELEASE_S + 0.1 < s < back - 0.1]
            self.assertTrue(coming and any(p != at_full[s] and p != at_40[s] for s, p in coming),
                            device)                     # on the way down in between, not a step

    def test_in_run_off_brings_the_brightness_back_with_the_fans_and_no_light_steps(self):
        """Off at 40 %: everything stays at full while the fans rest, then the
        brightness comes down over FADE_OUT_S as they fade back to the theme;
        frame to frame no fan byte jumps more than the fade itself moves it."""
        event = lambda *ev: (lambda ctl, state: ctl.on_event(ev))
        actions = [(0.0, lambda ctl, state: state.controls({'brightness_percent': 40})),
                   (0.5, event('key', 8, True)), (0.6, event('key', 0, True)), (2.0, event('key', 4, True))]
        sent, link, ctl = run_engine(3.5, actions)
        rows = [(s, fan_lights(p)) for s, p in sent['fans']]
        off = next(n for n, (s, _) in enumerate(rows) if s >= 2.0) + 1
        red = [(255, 0, 0)] * STRAND_LEN
        rest = [lights for s, lights in rows[off:] if s - rows[off][0] < RELEASE_S - 1e-9]
        self.assertTrue(rest and all(lights == red for lights in rest))     # resting at full red
        jumps = [max(abs(a - b) for x, y in zip(rows[n][1], rows[n - 1][1]) for a, b in zip(x, y))
                 for n in range(off, len(rows))]
        self.assertLess(max(jumps), 12)                 # a fade, no step (0.6 s at 95 fps)
        self.assertEqual(rows[-1][1], fan_lights(engine.pack_colors(scene(rows[-1][0]), 0.4)))

    def test_in_run_a_quick_turn_reaches_the_hub_at_once_and_its_newest_place_min_state_s_later(self):
        """The real Controls on the virtual clock: red held, the left dial turned
        across three places in a fifth of a second, one more place a while later,
        then Off a fifth of a second after that. The fans are asked the first place
        at once, the newest on the first frame MIN_STATE_S after it, and the one
        between never; the hub gets one request for each, each MIN_STATE_S at least
        after the one before, but Off, which goes at once. The dial itself (what
        its gauge shows) is at each place as it is turned; the blades' way the
        engine says it plays, which the beat tells a slave, is the fans', frame by
        frame, so a slave's fans turn with these."""
        event = lambda *ev: (lambda ctl, state: ctl.on_event(ev))
        dial, said = [], []
        actions = [(0.5, event('key', 8, True)), (0.6, event('key', 0, True)),
                   (2.0, event('rotate', 0, 5)), (2.1, event('rotate', 0, 5)), (2.2, event('rotate', 0, 5)),
                   (2.3, lambda ctl, state: dial.append(ctl.warp.turn)),
                   (4.0, event('rotate', 0, -10)), (4.2, event('key', 4, True))]
        sent, link, ctl = run_engine(5.5, actions, watch=lambda now, playing: said.append(playing[4]))
        times = [s for s, _ in sent['fans']]
        self.assertEqual(len(link.shown), len(times))
        self.assertEqual(len(said), len(times))
        self.assertEqual(said, [TURNS.index(min(ask.values())) - 3 if ask else 0 for ask in link.shown])

        def after(s0):                                  # a turn lands after the frame it came in
            return next(n for n, s in enumerate(times) if s >= s0) + 1
        on = next(n for n in range(len(times)) if link.shown[n])
        got = changes(link.shown)
        self.assertEqual([setting for _, setting in got], [None, FROZEN, TURNS[4], TURNS[6], TURNS[4], None])
        self.assertEqual([n for n, _ in got], [0, on, after(2.0), got[3][0], after(4.0), after(4.2)])
        newest = got[3][0]                              # the first frame MIN_STATE_S after the first place
        self.assertGreaterEqual(times[newest] - times[after(2.0)], timewarp.MIN_STATE_S - 1e-6)
        self.assertLess(times[newest - 1] - times[after(2.0)], timewarp.MIN_STATE_S + 1e-6)
        self.assertEqual(dial, [3])                     # the dial at clockwise fast meanwhile
        starts = [a for a, _ in link.hub.applying]
        self.assertEqual(len(starts), 5)                # on, two places, one more, Off
        self.assertTrue(all(b - a >= timewarp.MIN_STATE_S - 1e-6 for a, b in zip(starts, starts[1:-1])), starts)
        self.assertLess(starts[-1] - starts[-2], timewarp.MIN_STATE_S)


if __name__ == '__main__':
    unittest.main()
