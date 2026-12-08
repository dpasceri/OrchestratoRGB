"""Time Warp (ledlab/timewarp.py): what a scene may put in frame.warp, and the
checker every theme's own test runs its frames through (tests/warp_check.py)."""
import math
import threading
import unittest
from unittest.mock import patch

from ledlab import engine, timewarp
from ledlab.engine import Frame
from ledlab.linkmap import FAN_LEDS

from tests import warp_check

FPS = 95


def frames(seconds, paint, fps=FPS):
    """(t, frame) for each frame; paint(frame, t) draws it after clear()."""
    frame = Frame()
    for k in range(int(round(seconds * fps))):
        t = k / fps
        frame.clear()
        paint(frame, t)
        yield t, frame


def fill(frame, ch, rgb):
    for led in FAN_LEDS[ch]:
        frame.buf[led.i] = rgb


def checked(seconds, paint, fps=FPS):
    check = warp_check.Check()
    for t, frame in frames(seconds, paint, fps):
        check.feed(t, frame)
    return check.done()


class Settings(unittest.TestCase):
    def test_what_a_scene_may_ask_for(self):
        self.assertEqual(timewarp.frozen(), (timewarp.FROZEN, timewarp.MEDIUM, False))
        self.assertEqual(timewarp.turning(clockwise=False, speed=timewarp.FAST),
                         (timewarp.COUNTER, timewarp.FAST, False))
        for good in (timewarp.frozen(), timewarp.frozen(double=True), timewarp.turning(),
                     timewarp.turning(False, timewarp.MEDIUM)):
            self.assertTrue(timewarp.valid(good), good)
        for bad in (None, 1, (timewarp.OFF, 0, False), (4, 0, False), (timewarp.FROZEN, 3, False),
                    (timewarp.CLOCKWISE, timewarp.SLOW, True), (timewarp.FROZEN, timewarp.MEDIUM, 1)):
            self.assertFalse(timewarp.valid(bad), bad)

    def test_a_frame_forgets_its_time_warp_when_cleared(self):
        frame = Frame()
        frame.warp[18] = timewarp.frozen()
        frame.clear()
        self.assertEqual(frame.warp, {})

    def test_the_hubs_hold_grows_with_the_fans_in_a_request(self):
        self.assertEqual(timewarp.hold_ms(0), 0.0)
        self.assertEqual(timewarp.hold_ms(1), 46.0)          # measured: 37-58 ms
        self.assertEqual(timewarp.hold_ms(12), 277.0)        # measured: 267-280 ms


class Checker(unittest.TestCase):
    def test_still_light_on_frozen_fans_passes_and_is_told(self):
        def paint(frame, t):
            fill(frame, 18, (255.0, 90.0, 0.0))
            fill(frame, 15, (300.0, 100.0, 0.0))             # over range: clamped as the engine does
            if t >= 1.0:
                frame.warp[18] = timewarp.frozen()
            if 2.0 <= t < 4.0:
                frame.warp[15] = timewarp.turning()
        told = checked(6.0, paint)
        self.assertEqual([(round(t, 2), ch, old, new) for t, ch, old, new in told['changes']],
                         [(1.0, 18, None, timewarp.frozen()), (2.0, 15, None, timewarp.turning()),
                          (4.0, 15, timewarp.turning(), None)])
        self.assertAlmostEqual(told['share'][18], 5 / 6, delta=0.01)
        self.assertAlmostEqual(told['share'][15], 2 / 6, delta=0.01)
        self.assertEqual(told['share'][13], 0.0)
        self.assertEqual(told['drift'], 0.0)
        self.assertEqual(told['budget'], 3 * timewarp.hold_ms(1))

    def test_the_light_of_a_fan_in_time_warp_does_not_change_at_all(self):
        def breath(frame, t):                                # 0.2 Hz between 60 % and 100 %: on a real
            fill(frame, 18, (255.0 * (0.8 + 0.2 * math.sin(2 * math.pi * 0.2 * t)), 0.0, 0.0))   # fan, a violent strobe
            frame.warp[18] = timewarp.frozen()
        with self.assertRaisesRegex(AssertionError, 'fan 18 .* moved'):
            checked(3.0, breath)

        def others_move(frame, t):                           # the fans beside it may do as they like
            fill(frame, 18, (200.0, 90.0, 0.0))
            fill(frame, 15, (127.0 + 127.0 * math.sin(2 * math.pi * 6.0 * t), 0.0, 0.0))
            frame.warp[18] = timewarp.frozen()
        self.assertEqual(checked(3.0, others_move)['drift'], 0.0)

    def test_the_light_may_do_anything_until_the_fan_is_asked_and_must_rest_as_it_is_let_go(self):
        def before(frame, t):                                # wild until the fan is asked, still after
            wild = 127.0 + 127.0 * math.sin(2 * math.pi * 9.0 * t) if t < 2.0 else 200.0
            fill(frame, 18, (wild, 0.0, 0.0))
            if t >= 2.0:
                frame.warp[18] = timewarp.frozen()
        checked(4.0, before)

        def after(frame, t):                                 # let go at 2 s, wild at once
            fill(frame, 18, (200.0 if t < 2.0 else 127.0 + 127.0 * math.sin(2 * math.pi * 9.0 * t), 0.0, 0.0))
            if t < 2.0:
                frame.warp[18] = timewarp.frozen()
        with self.assertRaisesRegex(AssertionError, 'just let go'):
            checked(4.0, after)

        def rested(frame, t):                                # let go at 2 s, wild RELEASE_S later
            wild = t >= 2.0 + timewarp.RELEASE_S + 0.02
            fill(frame, 18, (127.0 + 127.0 * math.sin(2 * math.pi * 9.0 * t) if wild else 200.0, 0.0, 0.0))
            if t < 2.0:
                frame.warp[18] = timewarp.frozen()
        checked(4.0, rested)

    def test_a_fan_keeps_what_it_has_for_a_while(self):
        def restless(frame, t):
            if int(t / 0.5) % 2:
                frame.warp[18] = timewarp.frozen()
        with self.assertRaisesRegex(AssertionError, 'keeps what it has'):
            checked(3.0, restless)

    def test_the_hubs_holds_have_a_budget(self):
        def all_at_once(frame, t):                           # twelve fans on, off, on: three big holds
            if int(t / 1.0) % 2:
                for ch in FAN_LEDS:
                    frame.warp[ch] = timewarp.frozen()
        with self.assertRaisesRegex(AssertionError, "hub's holds"):
            checked(6.0, all_at_once)

        def one_by_one(frame, t):                            # a fan a second, each staying on
            for n, ch in enumerate(sorted(FAN_LEDS)):
                if t >= 1.0 + n:
                    frame.warp[ch] = timewarp.frozen()
        self.assertLessEqual(checked(14.0, one_by_one)['budget'], timewarp.BUDGET_MS)

    def test_only_fans_and_valid_settings(self):
        with self.assertRaisesRegex(AssertionError, 'not a fan'):
            checked(0.1, lambda frame, t: frame.warp.update({7: timewarp.frozen()}))
        with self.assertRaisesRegex(AssertionError, 'timewarp.valid'):
            checked(0.1, lambda frame, t: frame.warp.update({18: (timewarp.CLOCKWISE, 0, True)}))


class EngineTests(unittest.TestCase):
    ALL = frozenset(FAN_LEDS)

    def test_the_scenes_time_warp_goes_out_as_asked(self):
        asked = {18: timewarp.frozen(), 1: timewarp.turning()}
        self.assertIs(engine.warp_asked(asked, self.ALL, None), asked)
        self.assertEqual(engine.warp_asked({}, self.ALL, 0.0), {})

    def test_a_fan_the_owner_lit_some_other_way_is_left_out(self):
        settings = {'lighting': {'fan-18': {'mode': 'solid', 'color': [0, 255, 255]},
                                 'fan-15': {'mode': 'scene', 'brightness_percent': 40},
                                 'fan-13': {'mode': 'off'}, 'fan-2': {'mode': 'pixels', 'pixels': []}}}
        own = engine.scene_fans(settings)
        self.assertEqual(own, self.ALL - {18, 13, 2})
        asked = {18: timewarp.frozen(), 15: timewarp.frozen(), 13: timewarp.frozen(), 1: timewarp.frozen()}
        self.assertEqual(engine.warp_asked(asked, own, None), {15: timewarp.frozen(), 1: timewarp.frozen()})

    def test_a_frozen_fan_is_sent_more_to_look_as_bright_as_asked(self):
        frame = Frame()
        fill(frame, 18, (40.0, 20.0, 0.0))                   # dim: room for the whole gain
        fill(frame, 15, (200.0, 100.0, 0.0))                 # bright: room for 255/200 only
        frame.buf[FAN_LEDS[15][0].i] = (100.0, 50.0, 0.0)
        fill(frame, 13, (40.0, 20.0, 0.0))                   # not held: left alone
        engine.warp_boost(frame.buf, [18, 15, 1], {}, 1.0)   # fan 1 is dark: nothing to do
        for led in FAN_LEDS[18]:
            for got, want in zip(frame.buf[led.i], (40.0 * timewarp.GAIN, 20.0 * timewarp.GAIN, 0.0)):
                self.assertAlmostEqual(got, want)
        for led, want in ((FAN_LEDS[15][1], (255.0, 127.5, 0.0)),
                          (FAN_LEDS[15][0], (127.5, 63.75, 0.0))):       # the pattern keeps its shape
            for got, value in zip(frame.buf[led.i], want):
                self.assertAlmostEqual(got, value)
        self.assertEqual(frame.buf[FAN_LEDS[13][0].i], (40.0, 20.0, 0.0))
        self.assertEqual(frame.buf[FAN_LEDS[1][0].i], (0.0, 0.0, 0.0))
        dimmed = Frame()
        fill(dimmed, 18, (200.0, 100.0, 0.0))
        engine.warp_boost(dimmed.buf, [18], {}, 0.5)         # at half brightness there is room for 2.55
        for got, value in zip(dimmed.buf[FAN_LEDS[18][0].i], (510.0, 255.0, 0.0)):
            self.assertAlmostEqual(got, value)
        self.assertIn(engine.pack_colors([dimmed.buf[FAN_LEDS[18][0].i]], 0.5)[0], (254, 255))   # the top of the range

    def test_the_brightness_knob_does_not_reach_a_fan_in_time_warp_until_it_is_let_go(self):
        frame, held = Frame(), {}
        for ch in (18, 15):
            fill(frame, ch, (200.0, 100.0, 40.0))

        def sent(k, asked, now):                             # the hub bytes of fans 18 and 15, as run() makes them
            engine.warp_still(held, asked, k, now)
            payload = engine.warp_pack(engine.pack_colors(frame.buf, k), frame.buf, held, k)
            return [payload[3 * FAN_LEDS[ch][0].i:3 * FAN_LEDS[ch][0].i + 3] for ch in (18, 15)]

        asked = {18: timewarp.frozen()}
        self.assertEqual(sent(1.0, asked, 0.0), [bytes((200, 100, 40))] * 2)
        self.assertEqual(sent(0.5, asked, 1.0), [bytes((200, 100, 40)), bytes((100, 50, 20))])     # the knob turned
        self.assertEqual(sent(0.25, asked, 2.0), [bytes((200, 100, 40)), bytes((50, 25, 10))])
        self.assertEqual(sent(0.25, {}, 3.0), [bytes((200, 100, 40)), bytes((50, 25, 10))])        # let go: still held
        self.assertEqual(sent(0.25, {}, 3.0 + timewarp.RELEASE_S - 0.01)[0], bytes((200, 100, 40)))
        self.assertEqual(sent(0.25, {}, 3.001 + timewarp.RELEASE_S), [bytes((50, 25, 10))] * 2)    # and free again
        self.assertEqual(held, {})
        self.assertEqual(sent(0.25, asked, 5.0)[0], bytes((50, 25, 10)))                           # asked again: held anew
        self.assertEqual(sent(1.0, asked, 6.0)[0], bytes((50, 25, 10)))
        self.assertEqual(sent(1.0, {}, 6.5)[0], bytes((50, 25, 10)))                               # let go,
        self.assertEqual(sent(1.0, asked, 6.6)[0], bytes((50, 25, 10)))                            # asked back before it was free
        self.assertIsNone(held[18][1])
        dim = Frame()                                        # the make-up uses the held brightness too
        fill(dim, 18, (200.0, 100.0, 0.0))
        engine.warp_boost(dim.buf, [18], {18: [0.5, None]}, 1.0)
        for got, value in zip(dim.buf[FAN_LEDS[18][0].i], (510.0, 255.0, 0.0)):
            self.assertAlmostEqual(got, value)

    def test_the_make_up_stays_through_a_let_go_until_the_hub_lets_go(self):
        made = engine.warp_made_up
        asked = {18: timewarp.frozen(), 15: timewarp.frozen()}
        self.assertEqual(made([], asked, frozenset()), frozenset())                 # asked, not yet taken
        on = made([18, 15], asked, frozenset())
        self.assertEqual(on, {18, 15})                                              # taken: made up
        self.assertEqual(made([18, 15], {}, on), {18, 15})                          # let go, still held
        self.assertEqual(made([15], {}, {18, 15}), {15})                            # 18 let go by the hub
        self.assertEqual(made([18, 15], {}, frozenset()), frozenset())              # taken after its let-go:
        self.assertEqual(made([18], {18: timewarp.frozen()}, frozenset()), {18})    # never, unless asked again

    def test_a_theme_switch_keeps_a_fan_out_until_it_has_faded(self):
        asked = {ch: timewarp.frozen() for ch in FAN_LEDS}
        self.assertEqual(engine.warp_asked(asked, self.ALL, 0.0), {})
        last = max(engine.FAN_DELAY.values()) + engine.FADE_S
        first = min(engine.FAN_DELAY.values()) + engine.FADE_S
        self.assertLess(first, last)
        some = engine.warp_asked(asked, self.ALL, (first + last) / 2)
        self.assertTrue(0 < len(some) < len(FAN_LEDS), some)
        self.assertEqual(set(some), {ch for ch in FAN_LEDS if engine.FAN_DELAY[ch] + engine.FADE_S <= (first + last) / 2})
        self.assertEqual(engine.warp_asked(asked, self.ALL, last), asked)


OFF = None                  # a fan taken out, as Link.due names it


class Holder:
    """Whoever holds the hub, as keeper.Keeper.play does it: behind a frame it asks the link
    what is due for the Time Warp that frame was asked with, sets it on the hub, and says how
    the hub answered. `requests`: each request's fans, as the hub was sent them."""

    def __init__(self, link, connection=1):
        self.link, self.connection, self.requests, self.answer, self.now = link, connection, [], None, 0.0

    def frame(self, asked=None):
        """A frame the hub took, asked with what the engine last showed (or `asked`). The request it sent, or None."""
        due = self.link.due(self.link.wanted if asked is None else asked, self.connection, self.now)
        if not due:
            return None
        self.requests.append(due)
        self.link.answered(due, self.connection, self.answer, self.now)
        return due


class LinkTests(unittest.TestCase):
    def setUp(self):
        self.link = timewarp.Link(fans=(13, 15, 18))
        self.holder = Holder(self.link)

    def test_it_sends_nothing_itself(self):
        self.assertNotIsInstance(self.link, threading.Thread)
        for name in ('_post', 'door', 'run', 'start'):
            self.assertFalse(hasattr(self.link, name), name)

    def test_every_fan_once_then_only_the_fans_that_change(self):
        self.link.show({18: timewarp.frozen()}, 1)           # the hub is there: what it holds is not known
        self.assertEqual(self.holder.frame(), [(13, OFF), (15, OFF), (18, timewarp.frozen())])
        self.link.show({18: timewarp.frozen()}, 1)           # nothing changed
        self.assertIsNone(self.holder.frame())
        self.link.show({18: timewarp.frozen(), 13: timewarp.turning(False, timewarp.FAST)}, 1)
        self.assertEqual(self.holder.frame(), [(13, timewarp.turning(False, timewarp.FAST))])
        self.link.show({13: timewarp.turning(False, timewarp.FAST)}, 1)
        self.assertEqual(self.holder.frame(), [(18, OFF)])
        self.assertEqual(self.link.requests, 3)

    def test_a_holder_that_took_every_fan_out_as_it_took_the_hub_is_believed(self):
        self.link.known(1)
        self.link.show({}, 1)
        self.assertIsNone(self.holder.frame())               # nothing asked, and the hub holds none: nothing to set
        self.link.show({18: timewarp.frozen()}, 1)
        self.assertEqual(self.holder.frame(), [(18, timewarp.frozen())])

    def test_a_request_that_named_some_fans_says_nothing_of_the_others(self):
        """While what the hub holds is not known, the hub taking a request for some fans (the holder's own
        taking-out of the fans it believes are in) does not make the others known: every fan is still due."""
        self.link.show({}, 1)                                # the hub is there: what it holds is not known
        self.link.answered([(18, OFF)], 1, None, 0.0)        # a request for one fan, taken
        self.assertEqual(self.link.holding((13, 15, 18)), ())
        self.assertEqual(self.holder.frame(), [(13, OFF), (15, OFF), (18, OFF)])
        self.assertIsNone(self.holder.frame())               # and after the one that named every fan, it is known

    def test_what_is_due_is_what_the_frame_asked_not_what_a_later_one_does(self):
        """The holder sets the Time Warp of the frame the hub has just taken: a fan the engine asked for in a
        frame that was never sent is not set, and one a later frame asks for waits for that frame."""
        self.link.known(1)
        self.link.show({18: timewarp.frozen()}, 1)
        taken = self.link.wanted                             # the frame the hub is sent goes with this
        self.link.show({18: timewarp.frozen(), 15: timewarp.frozen()}, 1)      # the engine is a frame on already
        self.assertEqual(self.holder.frame(taken), [(18, timewarp.frozen())])
        self.assertEqual(self.holder.frame(), [(15, timewarp.frozen())])

    def test_it_tells_which_fans_the_hub_holds(self):
        asked = {18: timewarp.frozen(), 13: timewarp.frozen()}
        self.assertEqual(list(self.link.holding(asked)), [])            # nothing set yet
        self.link.show({18: timewarp.frozen()}, 1)
        self.assertEqual(list(self.link.holding(asked)), [])            # asked, and the hub has not answered
        self.holder.frame()
        self.assertEqual(list(self.link.holding(asked)), [18])          # 13 is asked about, not held
        self.assertEqual(list(self.link.holding({})), [])               # none asked about: none
        self.link.show({18: timewarp.frozen()}, 2)                      # the hub came back: not known again
        self.assertEqual(list(self.link.holding(asked)), [])
        self.holder.connection = 2
        self.holder.frame()
        self.assertEqual(list(self.link.holding(asked)), [18])

    def test_a_fan_let_go_is_held_until_the_hub_has_answered(self):
        """engine.run asks about warp_held, which keeps a fan RELEASE_S after it
        is let go: until the hub has answered the request that lets it go, the
        hub may still hold it frozen, and holding says so."""
        held = [18, 15]
        self.link.show({18: timewarp.frozen()}, 1)
        self.holder.frame()
        self.assertEqual(list(self.link.holding(held)), [18])
        self.link.show({}, 1)                                           # let go, and no frame has reached the hub since
        self.assertEqual(list(self.link.holding(held)), [18])           # not answered: still held
        self.assertEqual(self.holder.frame(), [(18, OFF)])
        self.assertEqual(list(self.link.holding(held)), [])             # answered: let go
        self.link.show({18: timewarp.frozen()}, 1)
        self.holder.frame()
        self.holder.answer = 'the hub refused it'
        with patch('builtins.print'):
            self.link.show({}, 1)
            self.assertEqual(self.holder.frame(), [(18, OFF)])
        self.assertEqual(list(self.link.holding(held)), [18])           # the hub refused to let go: held

    def test_everything_again_after_the_hub_came_back(self):
        self.link.show({15: timewarp.frozen(double=True)}, 1)
        self.holder.frame()
        self.link.show({15: timewarp.frozen(double=True)}, None)     # the hub dropped
        self.assertEqual(list(self.link.holding([15])), [])
        self.link.show({15: timewarp.frozen(double=True)}, 2)        # and is back
        self.holder.connection = 2
        self.assertEqual(self.holder.frame(), [(13, OFF), (15, timewarp.frozen(double=True)), (18, OFF)])

    def test_it_asks_again_after_the_hub_refused_and_drops_what_no_fan_can_do(self):
        self.holder.answer = 'the hub refused it'
        with patch('builtins.print') as said:
            self.link.show({18: timewarp.frozen(), 15: (timewarp.CLOCKWISE, 0, True), 7: timewarp.frozen()}, 1)
            first = self.holder.frame()
            self.assertEqual(first, [(13, OFF), (15, OFF), (18, timewarp.frozen())])     # 15's is no setting, 7 is no fan
            self.assertIsNone(self.holder.frame())                       # not asked again at the very next frame
            self.holder.now = timewarp.RETRY_S - 0.01
            self.assertIsNone(self.holder.frame())
            self.holder.now = timewarp.RETRY_S
            self.assertEqual(self.holder.frame(), first)                 # the same again, RETRY_S on
            self.holder.now, self.holder.answer = 2 * timewarp.RETRY_S, None
            self.assertEqual(self.holder.frame(), first)
        self.assertIsNone(self.link.reason)
        self.assertEqual([call.args[0] for call in said.call_args_list],
                         [f'time warp: not set (the hub refused it) - asking again every {timewarp.RETRY_S:g} s',
                          'time warp: the hub takes it again'])

    def test_closing_asks_for_nothing_any_more(self):
        self.link.show({18: timewarp.frozen()}, 1)
        self.holder.frame()
        self.link.close()
        self.assertEqual((self.link.wanted, list(self.link.holding([18]))), ({}, []))
        self.assertEqual(self.holder.frame(), [(18, OFF)])               # a holder that still has the hub takes it out


if __name__ == '__main__':
    unittest.main()
