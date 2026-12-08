"""Property checks: one rule tried on many made-up inputs.

A property test says what must hold for every input (decoding what was encoded
gives it back; a colour never leaves 0..255; doing a thing twice is doing it
once; the fast way gives what the plain way gives), and this module makes the
inputs: many of them, leaning on the edges (0, 1, the largest, empty, the same
value again) where code breaks most. They are not chosen by whoever wrote the
code, so they do not share that writer's blind spots.

    import unittest
    from tests.props import forall, colours, lists

    class Wire(unittest.TestCase):
        @forall(lists(colours(), max_size=200))
        def test_round_trip(self, leds):
            self.assertEqual(decode(encode(leds)), leds)

Every run is the same run: each property draws from a seed made from its own
name, so a failure is never a flaky one. It names the seed, the try and the
input, and comes back with

    PROPS_SEED=<seed> python3 -m unittest tests.test_x

PROPS_RUNS asks every property for more tries than its own (a long hunt:
PROPS_RUNS=20000), a whole number from 1: one below that is refused, for it would
pass every property untried. PROPS_SEED=random draws a fresh seed and prints it on
a failure. Nothing is installed for this: the standard library only, so it runs
wherever the tests run, Windows included.
"""
import functools
import math
import os
import random
import string
import zlib

RUNS = 200          # tries per property unless it asks for its own number


class Gen:
    """A way to make one value from a random stream; edges come first, at times."""

    def __init__(self, draw, edges=()):
        self.draw = draw
        self.edges = tuple(edges)

    def __call__(self, rnd):
        if self.edges and rnd.random() < 0.2:
            return rnd.choice(self.edges)
        return self.draw(rnd)

    def map(self, fn):
        return Gen(lambda rnd: fn(self(rnd)), [fn(e) for e in self.edges])

    def filter(self, keep, tries=100):
        def draw(rnd):
            for _ in range(tries):
                value = self(rnd)
                if keep(value):
                    return value
            raise ValueError('props: filter kept nothing in %d tries' % tries)
        return Gen(draw, [e for e in self.edges if keep(e)])


def just(value):
    return Gen(lambda rnd: value)


def sampled(choices):
    choices = tuple(choices)
    return Gen(lambda rnd: rnd.choice(choices), choices[:1] + choices[-1:])


def one_of(*gens):
    return Gen(lambda rnd: rnd.choice(gens)(rnd))


def booleans():
    return Gen(lambda rnd: rnd.random() < 0.5, (False, True))


def ints(lo=-2**31, hi=2**31 - 1):
    edges = {lo, hi, min(max(0, lo), hi), min(max(1, lo), hi), min(max(-1, lo), hi),
             min(lo + 1, hi), max(hi - 1, lo)}
    return Gen(lambda rnd: rnd.randint(lo, hi), sorted(edges))


def floats(lo=-1e6, hi=1e6, nan=False, inf=False):
    edges = [lo, hi, min(max(0.0, lo), hi), (lo + hi) / 2, math.nextafter(lo, hi), math.nextafter(hi, lo)]
    if nan:
        edges.append(math.nan)
    if inf:
        edges += [math.inf, -math.inf]

    def draw(rnd):
        if rnd.random() < 0.3:                       # small numbers near zero, where rounding bites
            return min(max(rnd.uniform(-1, 1) * 10 ** rnd.randint(-9, 0), lo), hi)
        return rnd.uniform(lo, hi)
    return Gen(draw, edges)


def bytes_(min_size=0, max_size=64):
    return Gen(lambda rnd: bytes(rnd.getrandbits(8) for _ in range(rnd.randint(min_size, max_size))),
               [bytes(min_size), b'\xff' * min_size or b'', bytes(max_size)])


def text(alphabet=string.printable, min_size=0, max_size=40):
    alphabet = ''.join(alphabet)
    return Gen(lambda rnd: ''.join(rnd.choice(alphabet) for _ in range(rnd.randint(min_size, max_size))),
               [alphabet[:1] * min_size])


def lists(gen, min_size=0, max_size=30):
    def draw(rnd):
        n = rnd.choice((min_size, max_size, rnd.randint(min_size, max_size)))
        if rnd.random() < 0.15 and n:                   # the same value over and over
            one = gen(rnd)
            return [one] * n
        return [gen(rnd) for _ in range(n)]
    return Gen(draw)


def tuples(*gens):
    return Gen(lambda rnd: tuple(g(rnd) for g in gens))


def dicts(keys, values, min_size=0, max_size=10):
    def draw(rnd):
        out = {}
        for _ in range(rnd.randint(min_size, max_size) * 3):
            if len(out) >= max_size:
                break
            out[keys(rnd)] = values(rnd)
        return out
    return Gen(draw)


def builds(fn, *gens):
    return Gen(lambda rnd: fn(*(g(rnd) for g in gens)))


def colours():
    """One light's colour, [r, g, b] of 0..255, as the engine and the stream carry it."""
    channel = ints(0, 255)
    return Gen(lambda rnd: (channel(rnd), channel(rnd), channel(rnd)),
               [(0, 0, 0), (255, 255, 255), (255, 0, 0), (0, 255, 0), (0, 0, 255), (1, 1, 1), (254, 254, 254)])


YEAR = 365.25 * 86400


def times():
    """A show time in seconds (beat.py: since 2026-01-01): the start, the first minutes,
    days of running, late in its first year (2.77e7, about 320 days) and the ten years
    after it, and the spots where a whole number of seconds or a large float lose their
    fine steps."""
    return Gen(lambda rnd: rnd.choice((rnd.uniform(0, 60), rnd.uniform(0, 86400 * 30),
                                       rnd.uniform(0, 11 * YEAR),
                                       rnd.randint(0, 10**6) + rnd.choice((0.0, 1e-9, 0.5, 1 - 1e-9)))),
               [0.0, 1e-9, 1 / 95, 0.5, 1.0, 59.999, 3600.0, 86400.0, 2**31 / 1000, 1e7,
                2.77e7, YEAR, 2 * YEAR + 0.5, 10 * YEAR, 11 * YEAR - 1e-6])


def steps():
    """A frame's dt in seconds: none, a hair, the fans' 95 fps, the plain 36 fps, a
    stall, and a jump of seconds (a machine waking from sleep)."""
    return Gen(lambda rnd: rnd.choice((1 / 95, 1 / 36, rnd.uniform(0, 0.1), rnd.uniform(0, 5))),
               [0.0, 1e-6, 1 / 95, 1 / 36, 0.25, 1.0, 5.0])


def _seed(name):
    wanted = os.environ.get('PROPS_SEED')
    if wanted == 'random':
        return random.SystemRandom().randrange(2**32)
    if wanted:
        return int(wanted)
    return zlib.crc32(name.encode())


def _runs(own):
    """How many tries: PROPS_RUNS when it is set, else the property's own number, else
    RUNS. Fewer than one is refused, never a pass with nothing tried (PROPS_RUNS=0 would
    pass a false property, and the sandbox hands the variable to every test)."""
    wanted = os.environ.get('PROPS_RUNS')
    try:
        count = int(wanted) if wanted else int(own or RUNS)
    except ValueError:
        count = 0
    if count < 1:
        said = f'PROPS_RUNS is {wanted!r}' if wanted else f'its runs are {own!r}'
        raise ValueError(f'props: {said}: a property is tried a whole number of times, 1 or more, '
                         'or it would pass untried')
    return count


def forall(*gens, runs=None):
    """Run the test once per try, handing it one made-up value per generator."""
    def wrap(test):
        # the module's own name, never the package it was reached through, so a property
        # draws the same inputs under `discover -s tests` and as `tests.test_x`
        name = f"{test.__module__.rsplit('.', 1)[-1]}.{test.__qualname__}"

        @functools.wraps(test)
        def run(self, *args):
            seed = _seed(name)
            count = _runs(runs)
            for k in range(count):
                rnd = random.Random(seed * 1_000_003 + k)
                values = [g(rnd) for g in gens]
                try:
                    test(self, *args, *values)
                except Exception as error:
                    shown = repr(values)
                    if len(shown) > 1500:
                        shown = shown[:1500] + ' ...'
                    raise AssertionError(
                        f'{error}\n  property {name} broke on try {k} of {count}'
                        f'\n  input: {shown}\n  again with: PROPS_SEED={seed}') from error
        return run
    return wrap
