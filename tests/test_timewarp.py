"""Time Warp (orchestratorgb/engine/timewarp.py): what a scene may put in frame.warp, the checker every
theme's own test runs its frames through (tests/warp_check.py) saying fail when a frozen
fan's light moves, and timewarp.Link: it sends nothing itself, and names every fan once,
then only the fans that change."""
import math
import threading
import unittest

from orchestratorgb.engine import timewarp
from orchestratorgb.engine.engine import Frame
from orchestratorgb.map.linkmap import FAN_LEDS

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


if __name__ == '__main__':
    unittest.main()
