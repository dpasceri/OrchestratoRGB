"""Tornado Mode: the deck's one easter egg.

Both knobs held, and held on to confirm; then a launch code on the deck's keys, one key
lit at a time among dark ones; then every fan at 100 %, also those the usual fan control
leaves alone. Both knobs held again end it.

So, in order (Storm, one stage after the other):

  off        nothing of it shows. Both knobs held down together begin it.
  arming     both knobs are held: keep holding for ARM_S. Letting either go ends it.
  code       the launch code: CODE keys, one lit at a time, each to be pressed within
             KEY_S. A wrong key or a wait too long calls the launch off.
  countdown  the code is in: COUNT_S of countdown, and nothing calls it off.
  on         every fan at its most (blowing). It stays so until both knobs are held
             down together again for STOP_S; letting go sooner leaves it on.
  calm       it was ended: CALM_S of saying so, the fans already their own again.
  aborted    the launch was called off: ABORT_S of saying so.

Nothing here touches a fan, a key or a screen. controls.Controls keeps the Storm (a new
one for each thing that happens, never changed in place, so the deck's other threads
read a whole one), tells the state when `blowing` changes (state.State.blow: this PC's
fans, a slave's, the graphics cards'), and tornado_show draws it.

Only the real deck's own knobs can begin or end it, and only its own keys can enter the
code: a press from the case viewer's drawn deck does neither (controls.py). It is in
memory only, so it is off after the app starts anew."""
from collections import namedtuple
import random

from .deck import KEYS

ARM_S = 4.0         # both knobs held this long arm it (keep holding to confirm)
CODE = 10           # keys in the launch code
KEY_S = 6.0         # a key of the code not pressed within this calls the launch off
COUNT_S = 3.0       # from the code's last key to the fans
SHOW_S = 5.0        # the keys stay the show's this long after the fans went; then they are the deck's own again
STOP_S = 1.5        # both knobs held this long end it (press and hold to disengage)
CALM_S = 3.0        # how long its end is said
ABORT_S = 1.8       # how long a launch called off is said


def code(rng=random, length=CODE, keys=KEYS):
    """A launch code: `length` keys of the deck's, picked blindly, never the same key
    twice running (so every press shows the next one somewhere else)."""
    out = []
    while len(out) < length:
        key = rng.randrange(keys)
        if not out or key != out[-1]:
            out.append(key)
    return tuple(out)


class Storm(namedtuple('Storm', 'stage since code done key_at held why')):
    """Tornado Mode at one moment. stage: see the top of this file; since: when it
    began (the deck's stopwatch); code: the launch code's keys; done: how many of them
    are in; key_at: when the key now lit was lit; held: while on, since when both knobs
    are held down to end it, else None; why: what ended the last one ('' while none
    has), for the log and the screen."""
    __slots__ = ()

    @property
    def blowing(self):
        """Every fan is to be at its most now."""
        return self.stage == 'on'

    @property
    def showing(self):
        """Something of it is on the deck (the screen, at least)."""
        return self.stage != 'off'

    @property
    def target(self):
        """The key of the code that is lit now, or None."""
        return self.code[self.done] if self.stage == 'code' else None

    def has_keys(self, now):
        """Its show has all twelve keys now: none does its own job, and only the
        code's lit key does anything at all."""
        return (self.stage in ('arming', 'code', 'countdown', 'aborted')
                or (self.stage == 'on' and now - self.since < SHOW_S))

    @property
    def has_knobs(self):
        """A turn or a press of a knob does nothing of its own now (the hold of both
        aside): from the hold that arms it until the fans go."""
        return self.stage in ('arming', 'code', 'countdown', 'aborted')

    def armed(self, now):
        """How far the hold that arms it has come, 0..1 (0 when it is not arming)."""
        return min(1.0, max(0.0, (now - self.since) / ARM_S)) if self.stage == 'arming' else 0.0

    def stopping(self, now):
        """How far the hold that ends it has come, 0..1, or None while nobody holds."""
        if self.stage != 'on' or self.held is None:
            return None
        return min(1.0, max(0.0, (now - self.held) / STOP_S))

    def count(self, now):
        """Seconds of the countdown that are left (0 when it is not counting)."""
        return max(0.0, COUNT_S - (now - self.since)) if self.stage == 'countdown' else 0.0

    # What happens: each gives the Storm after it (itself when nothing changes).

    def both(self, now):
        """Both knobs are held down now."""
        if self.stage == 'off':
            return self._replace(stage='arming', since=now, code=(), done=0, held=None)
        if self.stage == 'on' and self.held is None:
            return self._replace(held=now)
        return self

    def let_go(self, now):
        """One of the knobs came up."""
        if self.stage == 'arming':
            return self._replace(stage='off', since=now, why='let go')
        if self.stage == 'on' and self.held is not None:
            return self._replace(held=None)
        return self

    def key(self, key, now):
        """A key was pressed while the show has the keys."""
        if self.stage != 'code':
            return self
        if key != self.code[self.done]:
            return self._replace(stage='aborted', since=now, why='a wrong key')
        if self.done + 1 == len(self.code):
            return self._replace(stage='countdown', since=now, done=self.done + 1)
        return self._replace(done=self.done + 1, key_at=now)

    def tick(self, now, rng=random):
        """Time went by."""
        if self.stage == 'arming' and now - self.since >= ARM_S:
            return self._replace(stage='code', since=now, code=code(rng), done=0, key_at=now)
        if self.stage == 'code' and now - self.key_at >= KEY_S:
            return self._replace(stage='aborted', since=now, why='too slow')
        if self.stage == 'countdown' and now - self.since >= COUNT_S:
            return self._replace(stage='on', since=now, held=None)
        if self.stage == 'on' and self.held is not None and now - self.held >= STOP_S:
            return self._replace(stage='calm', since=now, held=None, why='ended at the deck')
        if self.stage == 'calm' and now - self.since >= CALM_S:
            return self._replace(stage='off', since=now)
        if self.stage == 'aborted' and now - self.since >= ABORT_S:
            return self._replace(stage='off', since=now)
        return self


OFF = Storm('off', 0.0, (), 0, 0.0, None, '')

# What the log says as each stage begins (controls.Controls).
SAID = {'arming': 'both knobs held', 'code': 'armed: the launch code', 'countdown': 'the code is in',
        'on': 'every fan to its most', 'calm': 'ended', 'aborted': 'called off', 'off': 'over'}


class Wind(namedtuple('Wind', 'fans rpm cards second')):
    """What the screen can say of the air being moved, all of it this PC's own knowledge.
    fans: how many fans are driven in all (this PC's on the hub, its graphics cards',
    a slave's when it is on the dial); rpm: their speeds added up, this PC's as read
    just now and a slave's as worked out from what it was told (fan_speeds), None when
    none is known; cards: whether the graphics cards' fans can be driven (cardfans);
    second: whether a slave's fans are on the dial."""
    __slots__ = ()
