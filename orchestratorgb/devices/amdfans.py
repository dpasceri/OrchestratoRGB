"""A slave's graphics card's own fans at their most, and back: its side of Tornado Mode.

The master's Tornado Mode puts every fan at its most (tornado.py; docs/windows/keeper.md,
"The master's Tornado Mode: a slave's graphics card's fans"). The card's fans are on no hub: on Windows they are reached through AMD's own
newer library, ADLX, which the card's driver brings and which is the door AMD offers
for the same thing its own program (Adrenalin) does. The two were not seen to pull
against each other: with that program running, the card held what it was set to for
as long as it blew (two minutes, on one card).

    python -m orchestratorgb.devices.amdfans            what the card holds now (it only reads)
    python -m orchestratorgb.devices.amdfans blow       the fans to the most the card allows
    python -m orchestratorgb.devices.amdfans rest       put back what stood before

What a keeper is handed is `Way(folder).blow`, the `blow(on)` it asks for
(keeper.blow_card):

- `blow(True)` writes down what stood before (the fan curve as the card holds it, and
  whether the fans stand still at rest, "Zero RPM"), in the keeper's folder (NOTE),
  **before anything is set**. Then every point of the curve is given the most the card
  allows, and Zero RPM is switched off if it was on, since fans that may stand still
  are not at their most. A note that is already there is left as it is: it is what
  stood before the first time, and the fans are only put to their most again.
- `blow(False)` puts back what the note says, reads it back from the card, and only
  then takes the note away. With no note there is nothing to put back, and nothing is
  touched.
- Either raises when the card did not take it, and may be called again with the same
  word.

**Putting the points back is not enough** (seen on a real card). A curve
that was set stays a curve set by hand, also when its points are the card's own: the
fans then rested at 22 % where the card by itself rests them at 20 %, and what they
do under load was not measured. AMD's library has one way back to the card's own
curve, its "back to the maker's" for all of the card's tuning (ResetToFactory), which
also switches Zero RPM on again and would undo an overclock, an undervolt or a power
limit set in AMD's program. By default `blow(False)` puts the points back by hand,
which brings the fans down within seconds, waits SETTLE, resets the card's tuning,
switches Zero RPM as the note has it, and sets the curve by hand once more only when
the note's is not the maker's (a curve of the owner's own). `Fans(reset=False)` is
the other way, for a PC whose owner does tune the card: the points and Zero RPM
alone.

A keeper that is killed in the middle can give nothing back. The note is how the next
one knows: `left(folder)` says whether one is there (keeper.card_fans_left). A note
that cannot be used (it was cut short, or is not of this card) says nothing of what
stood before, and asking it again would never end: the card's tuning is then reset,
which is the card as it came, the note is set aside (LOST), and that is said in the
log (`Fans.before`).

Each call is a program of its own. AMD's library does not take being opened a second
time in one program (tried on a real card: the second opening failed
with an access violation), and a fault inside it must never be the keeper's, which
holds the fans and the pump. So `Way.blow` starts `python -m orchestratorgb.devices.amdfans blow` or
`rest`, waits for it, and raises with what it said when it did not end well.

ADLX is reached through tables of functions, where a wrong place would call something
else: every place used is named below from AMD's headers (ISystem.h, IGPUTuning.h,
IGPUManualFanTuning.h), and each thing is asked what it is before anything is called
in it. Three things are ever set: the fan curve, Zero RPM, and the reset above. The
card offers nothing else for its fans (asked of a real card: no least speed, no target
speed, no acoustic limit). tools/windows/card_fans.py reads the same door and switches
Zero RPM alone, at every sign-in.

`Fans` is plain and tested on any PC with a made-up card; `Card` is the Windows way.
Nothing is started by importing this file.
"""
import contextlib
import json
import os
from pathlib import Path
import sys
import time

LIBRARY = r'C:\Windows\System32\amdadlx64.dll'     # by its whole path, never by its name alone
NOTE = 'card-fans-before.json'      # in the keeper's folder: what stood before the fans were put to their most
LOST = NOTE + '.unread'             # a note that could not be used, set aside (Fans.before)
LOG = 'card-fans.log'               # beside it: a line for every time the fans were set, or would not be
LOG_MOST = 200_000                  # bytes of that log before its older half is dropped: a card that fails is asked every 5 s
# Seconds between the curve put back by hand and the reset. Reset while they turned at their most, a real card's fans
# took two minutes to wind down by themselves; from a curve set by hand they were down in six seconds, and a reset
# then left them there (both seen on one card).
SETTLE = 6.0
PATIENCE = 20.0                     # seconds Way.blow waits for the program it starts (blow: under a second; rest: SETTLE more)
POINTS = 16                         # a note with more points than this is not a fan curve

# The place of each function in its table, from the "Vtbl" structs of AMD's headers.
RELEASE, QUERY_INTERFACE = 1, 2                             # every interface but the system: Acquire 0, then these
SYSTEM_GET_GPUS, SYSTEM_GET_TUNING = 1, 8                   # IADLXSystemVtbl (it has no Acquire or Release)
LIST_SIZE, LIST_AT = 3, 11                                  # IADLXGPUListVtbl, IADLXManualFanTuningStateListVtbl
TUNING_AT_FACTORY, TUNING_RESET, TUNING_FAN_SUPPORTED, TUNING_GET_FAN = 4, 5, 10, 16    # IADLXGPUTuningServicesVtbl
FAN_RANGES, FAN_EMPTY_STATES, FAN_VALID, FAN_SET_STATES = 3, 5, 6, 7    # IADLXManualFanTuningVtbl
FAN_GET_STATES, FAN_ZERO_SUPPORTED, FAN_ZERO_GET, FAN_ZERO_SET = 4, 8, 9, 10
STATE_SPEED, STATE_SET_SPEED, STATE_TEMPERATURE, STATE_SET_TEMPERATURE = 3, 4, 5, 6     # IADLXManualFanTuningStateVtbl
TAKEN = (0, 1)                      # ADLX_OK, and "it stood so already"


def left(where):
    """Whether a note of what stood before is in this folder: the card's fans were put
    to their most and have not been given back since."""
    return (Path(where) / NOTE).exists()


def words(curve):
    return ', '.join(f'{percent} % at {degrees} C' for degrees, percent in curve)


class Fans:
    """blow() and rest() over a card: anything with curve() and set_curve(points) (each
    point a temperature in C and a percent), most() (the highest percent it allows),
    zero_rpm() (whether it has such a thing, whether it is on), set_zero_rpm(on) and
    reset() (all of its tuning back to the maker's). `where`: the folder the note is
    kept in. `say`: told what was done, in a line. `reset`: whether rest() may reset
    the card's tuning to get its own curve back (the top of this file)."""

    def __init__(self, card, where, say=lambda text: None, reset=True, settle=None, sleep=time.sleep):
        self.card, self.where, self.say, self.reset = card, Path(where), say, reset
        self.settle, self.sleep = SETTLE if settle is None else settle, sleep

    def noted(self):
        """What the note says stood before: (the curve, Zero RPM on, off or None for a
        card without it). None when there is no note; ValueError for one that cannot be
        read as that, or whose curve is not of this card (another count of points)."""
        try:
            text = (self.where / NOTE).read_text(encoding='utf-8')
        except FileNotFoundError:
            return None
        try:
            note = json.loads(text)
            curve, zero = [tuple(point) for point in note['curve']], note['zero_rpm']
            if not (0 < len(curve) <= POINTS and zero in (True, False, None)
                    and all(len(point) == 2 and all(type(part) is int and 0 <= part <= 200 for part in point) for point in curve)):
                raise ValueError('not a fan curve')
            if len(curve) != len(self.card.curve()):
                raise ValueError(f'a curve of {len(curve)} points, and the card has one of {len(self.card.curve())}')
        except (ValueError, KeyError, TypeError) as error:
            raise ValueError(f'the note of what stood before ({NOTE}) cannot be used: {error}') from None
        return curve, zero

    def before(self):
        """What stood before, from the note; None without one. A note that cannot be
        used leaves that unknown, and nothing could ever be put back from it. Where the
        card's tuning may be reset it is: the card as it came, its own curve and Zero RPM
        as the maker has it; the note is set aside (LOST) so that nothing asks for it
        again, and that is said. None then too. Where it may not be reset: ValueError,
        nothing is touched and the note stays."""
        try:
            return self.noted()
        except ValueError as error:
            if not self.reset:
                raise
            self.card.reset()
            os.replace(self.where / NOTE, self.where / LOST)
            self.say(f"{error}. What stood before is not known: the card's tuning was reset to the maker's (Zero RPM is as "
                     f'the card came), and the note set aside as {LOST}')
            return None

    def held(self):
        """What the card holds now, as a note has it: (the curve, Zero RPM)."""
        return [tuple(point) for point in self.card.curve()], self.card.zero_rpm()[1]

    def blow(self):
        """The fans to the most the card allows; what stood before is written down first."""
        before = self.before()
        most = self.card.most()                         # asked before a note is written: a card that will not say leaves none
        if before is None:
            before = self.held()
            self.where.mkdir(parents=True, exist_ok=True)
            fresh = self.where / (NOTE + '.new')
            with open(fresh, 'w', encoding='utf-8') as file:
                json.dump({'curve': before[0], 'zero_rpm': before[1], 'when': time.strftime('%Y-%m-%d %H:%M:%S')}, file)
                file.flush()
                os.fsync(file.fileno())                 # on the disk before anything is set: a power cut leaves it readable
            os.replace(fresh, self.where / NOTE)        # whole or not at all: a note is never half written
        wanted = [(degrees, most) for degrees, _ in before[0]]
        try:
            self.card.set_curve(wanted)
            if before[1]:
                self.card.set_zero_rpm(False)
            held = self.held()
            if held != (wanted, None if before[1] is None else False):
                raise OSError(f'the card was told {words(wanted)} with the fans never standing still, and holds '
                              f'{words(held[0])}' + (', Zero RPM on' if held[1] else ''))
        except Exception as error:
            # Not at its most: nothing is left half set, and no note stays behind for a card that is as it was.
            with contextlib.suppress(Exception):
                self.rest()
            self.say(f'the fans could not be put to their most: {error}')
            raise
        self.say(f'the fans to their most, {most} % at every point; before: {words(before[0])}'
                 + ('' if before[1] is None else f", Zero RPM {'on' if before[1] else 'off'}"))

    def rest(self):
        """What the note says stood before is put back, read back from the card, and the
        note then taken away. Without a note nothing is touched. The points go back by
        hand first, which brings the fans down at once; the card's tuning is then
        reset, so that its fans go by its own curve again and not by one set by hand
        (the top of this file). A reset the card refuses is said, and the points stay
        as put back by hand."""
        before = self.before()
        if before is None:
            return
        curve, zero = before
        how = 'by hand'
        try:
            if self.held()[0] != curve:
                self.card.set_curve(curve)          # by hand first: the fans are down within seconds (SETTLE)
                if self.reset:
                    self.sleep(self.settle)
            if self.reset:
                try:
                    self.card.reset()
                    how = "and its tuning then reset to the maker's"
                except OSError as error:
                    how = f'by hand, since its tuning could not be reset ({error})'
                if self.held()[0] != curve:         # a curve of the owner's own, which the maker's is not: by hand again
                    self.card.set_curve(curve)
            if zero is not None and self.card.zero_rpm()[1] != zero:
                self.card.set_zero_rpm(zero)
            held = self.held()
            if held != (curve, zero):
                raise OSError(f'the card was told {words(curve)} and holds {words(held[0])}'
                              + ('' if held[1] == zero else f"; Zero RPM is {'on' if held[1] else 'off'}, not as it was"))
        except Exception as error:
            self.say(f'what stood before could not be put back: {error}')
            raise
        (self.where / NOTE).unlink()
        self.say(f'put back {how}: {words(curve)}' + ('' if zero is None else f", Zero RPM {'on' if zero else 'off'}"))


class Card:
    """The Windows way to the card's fans: AMD's library, the first card it lists whose
    fans it says can be tuned. Card() raises OSError when the library, such a card or
    its fans are not there. Open it once in a program, and close() it."""

    def __init__(self, library=LIBRARY):
        import ctypes

        class Range(ctypes.Structure):          # ADLX_IntRange
            _fields_ = [('least', ctypes.c_int), ('most', ctypes.c_int), ('step', ctypes.c_int)]

        self._ctypes, self._Range = ctypes, Range
        self._dll = ctypes.WinDLL(library)
        full, self._system = ctypes.c_uint64(), ctypes.c_void_p()
        self._dll.ADLXQueryFullVersion(ctypes.byref(full))
        self._dll.ADLXInitialize.argtypes = [ctypes.c_uint64, ctypes.POINTER(ctypes.c_void_p)]
        answer = self._dll.ADLXInitialize(full.value, ctypes.byref(self._system))
        if answer or not self._system.value:
            raise OSError(f'ADLXInitialize said {answer}')
        self._held = []                         # every interface kept open, to be let go in close()
        try:
            self._tuning = self._keep(self._out('IADLXGPUTuningServices', self._system.value, SYSTEM_GET_TUNING))
            self._gpu = self._pick()
            plain = ctypes.c_void_p()
            answer = self._call(self._tuning, TUNING_GET_FAN, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p))(
                self._tuning, self._gpu, ctypes.byref(plain))
            if answer or not plain.value:
                raise OSError(f'ADLX would not hand over the fans (it said {answer})')
            try:
                self._fan = self._keep(self._as(plain.value, 'IADLXManualFanTuning'))
            finally:
                self._let_go(plain.value)
        except BaseException:
            self.close()
            raise

    # The plumbing: a function by its place in a thing's table, and nothing called in a thing that is not what it should be.

    def _call(self, thing, place, *kinds, result=None):
        ctypes = self._ctypes
        table = ctypes.cast(ctypes.c_void_p(thing), ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
        return ctypes.WINFUNCTYPE(ctypes.c_int if result is None else result, ctypes.c_void_p, *kinds)(table[place])

    def _as(self, thing, kind):
        """The same thing as an interface of the kind named, or OSError."""
        ctypes, got = self._ctypes, self._ctypes.c_void_p()
        asked = self._call(thing, QUERY_INTERFACE, ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_void_p))
        if asked(thing, kind, ctypes.byref(got)) or not got.value:
            raise OSError(f'ADLX gave something that is not an {kind}; nothing more is asked of it')
        return got.value

    def _out(self, kind, thing, place, *args, before=()):
        """What a function puts into its last argument, once it has said itself that it is of the kind expected."""
        ctypes, got = self._ctypes, self._ctypes.c_void_p()
        answer = self._call(thing, place, *before, ctypes.POINTER(ctypes.c_void_p))(thing, *args, ctypes.byref(got))
        if answer or not got.value:
            raise OSError(f'ADLX, place {place}, said {answer}')
        try:
            self._let_go(self._as(got.value, kind))
        except OSError:
            self._let_go(got.value)
            raise
        return got.value

    def _keep(self, thing):
        self._held.append(thing)
        return thing

    def _let_go(self, thing):
        self._call(thing, RELEASE)(thing)

    def _flag(self, thing, place, *before):
        ctypes, got = self._ctypes, self._ctypes.c_uint8()
        kinds = [ctypes.c_void_p] * len(before) + [ctypes.POINTER(ctypes.c_uint8)]
        answer = self._call(thing, place, *kinds)(thing, *before, ctypes.byref(got))
        if answer:
            raise OSError(f'ADLX, place {place}, said {answer}')
        return bool(got.value)

    def _number(self, thing, place):
        got = self._ctypes.c_int()
        answer = self._call(thing, place, self._ctypes.POINTER(self._ctypes.c_int))(thing, self._ctypes.byref(got))
        if answer:
            raise OSError(f'ADLX, place {place}, said {answer}')
        return got.value

    def _pick(self):
        """The first card ADLX lists whose fans it says can be tuned."""
        ctypes = self._ctypes
        gpus = self._out('IADLXGPUList', self._system.value, SYSTEM_GET_GPUS)
        try:
            for place in range(self._call(gpus, LIST_SIZE, result=ctypes.c_uint)(gpus)):
                gpu = self._out('IADLXGPU', gpus, LIST_AT, place, before=(ctypes.c_uint,))
                try:
                    tuned = self._flag(self._tuning, TUNING_FAN_SUPPORTED, gpu)
                except OSError:                 # a card ADLX will not answer for is not the one
                    tuned = False
                if tuned:
                    return self._keep(gpu)
                self._let_go(gpu)
        finally:
            self._let_go(gpus)
        raise OSError('ADLX lists no card whose fans can be tuned')

    def _points(self, states):
        """[(temperature C, percent)] of a list of the curve's points."""
        ctypes, points = self._ctypes, []
        for place in range(self._call(states, LIST_SIZE, result=ctypes.c_uint)(states)):
            state = self._out('IADLXManualFanTuningState', states, LIST_AT, place, before=(ctypes.c_uint,))
            try:
                points.append((self._number(state, STATE_TEMPERATURE), self._number(state, STATE_SPEED)))
            finally:
                self._let_go(state)
        return points

    # What Fans asks of a card.

    def at_factory(self):
        """Whether AMD's library says the card's tuning is as it came from its maker."""
        return self._flag(self._tuning, TUNING_AT_FACTORY, self._gpu)

    def reset(self):
        """All of the card's tuning back to the maker's, by AMD's own word for it: the
        fans go by the card's own curve again, and Zero RPM is as the card came."""
        answer = self._call(self._tuning, TUNING_RESET, self._ctypes.c_void_p)(self._tuning, self._gpu)
        if answer not in TAKEN:
            raise OSError(f"ADLX would not reset the card's tuning (it said {answer})")

    def most(self):
        """The highest percent the card allows its fans."""
        ctypes, speeds, degrees = self._ctypes, self._Range(), self._Range()
        kinds = [ctypes.POINTER(self._Range)] * 2
        answer = self._call(self._fan, FAN_RANGES, *kinds)(self._fan, ctypes.byref(speeds), ctypes.byref(degrees))
        if answer:
            raise OSError(f'ADLX would not say how fast the fans may turn (it said {answer})')
        return speeds.most

    def zero_rpm(self):
        """(whether the card has Zero RPM at all, whether it is on; None without it)"""
        has = self._flag(self._fan, FAN_ZERO_SUPPORTED)
        return has, (self._flag(self._fan, FAN_ZERO_GET) if has else None)

    def set_zero_rpm(self, on):
        answer = self._call(self._fan, FAN_ZERO_SET, self._ctypes.c_uint8)(self._fan, 1 if on else 0)
        if answer not in TAKEN:
            raise OSError(f'ADLX would not switch Zero RPM (it said {answer})')

    def curve(self):
        """[(temperature C, percent)] as the card holds it."""
        states = self._out('IADLXManualFanTuningStateList', self._fan, FAN_GET_STATES)
        try:
            return self._points(states)
        finally:
            self._let_go(states)

    def set_curve(self, points):
        """The whole curve, a point for each the card has: an empty list of AMD's own
        making is filled in, asked whether the card would take it, and handed over."""
        ctypes, points = self._ctypes, [tuple(point) for point in points]
        states = self._out('IADLXManualFanTuningStateList', self._fan, FAN_EMPTY_STATES)
        try:
            count = self._call(states, LIST_SIZE, result=ctypes.c_uint)(states)
            if count != len(points):
                raise OSError(f'the card has a curve of {count} points, and {len(points)} were to be set')
            for place, (degrees, percent) in enumerate(points):
                state = self._out('IADLXManualFanTuningState', states, LIST_AT, place, before=(ctypes.c_uint,))
                try:
                    for where, value in ((STATE_SET_TEMPERATURE, degrees), (STATE_SET_SPEED, percent)):
                        answer = self._call(state, where, ctypes.c_int)(state, value)
                        if answer not in TAKEN:
                            raise OSError(f'ADLX would not take {percent} % at {degrees} C for point {place + 1} (it said {answer})')
                finally:
                    self._let_go(state)
            wrong = ctypes.c_int(-1)
            answer = self._call(self._fan, FAN_VALID, ctypes.c_void_p, ctypes.POINTER(ctypes.c_int))(self._fan, states, ctypes.byref(wrong))
            if answer not in TAKEN:
                raise OSError(f'ADLX says the card would not take this curve (it said {answer}, of point {wrong.value + 1}): {words(points)}')
            answer = self._call(self._fan, FAN_SET_STATES, ctypes.c_void_p)(self._fan, states)
            if answer not in TAKEN:
                raise OSError(f'ADLX would not set the fan curve (it said {answer}): {words(points)}')
        finally:
            self._let_go(states)

    def close(self):
        for thing in reversed(self._held):
            with contextlib.suppress(Exception):
                self._let_go(thing)
        self._held = []
        if self._system.value:
            with contextlib.suppress(Exception):    # a word that the card took is not undone by a library that will not end well
                self._dll.ADLXTerminate()
            self._system.value = None


class Way:
    """What a keeper is handed: Way(folder).blow is its blow(on). Each call is a program
    of its own (the top of this file). Way() raises OSError on a PC that has no such
    library, so nothing is ever started there."""

    def __init__(self, where, library=LIBRARY, run=None, python=None):
        if not os.path.exists(library):
            raise OSError("AMD's library for the graphics card's fans is not on this PC")
        self.where, self.run, self.python = Path(where), run, python or sys.executable

    def blow(self, on):
        import subprocess
        run = self.run or subprocess.run
        try:
            done = run([self.python, '-m', 'orchestratorgb.devices.amdfans', 'blow' if on else 'rest', '--where', str(self.where)],
                       cwd=str(Path(__file__).resolve().parents[2]), capture_output=True, timeout=PATIENCE,
                       creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        except subprocess.TimeoutExpired:
            raise OSError(f'the program for it did not end in {PATIENCE:.0f} s') from None
        if done.returncode:
            said = (done.stderr or b'').decode('utf-8', 'replace').strip().splitlines()
            raise OSError(said[-1] if said else f'the program for it ended with {done.returncode}')


def note(where, text):
    """One line into the small log beside the keeper's, and to whoever watches."""
    print(text)
    with contextlib.suppress(OSError):
        Path(where).mkdir(parents=True, exist_ok=True)
        path = Path(where) / LOG
        if path.exists() and path.stat().st_size > LOG_MOST:        # keep the newer half, as the keeper's log does
            kept = path.read_text(encoding='utf-8', errors='replace')
            path.write_text(kept[len(kept) // 2:], encoding='utf-8')
        with open(path, 'a', encoding='utf-8') as file:
            file.write(f'{time.strftime("%Y-%m-%d %H:%M:%S")} {text}\n')


def main(argv=None, open_card=Card, sleep=time.sleep):
    import argparse
    parser = argparse.ArgumentParser(prog='python -m orchestratorgb.devices.amdfans', description=__doc__.split('\n')[0])
    parser.add_argument('word', nargs='?', choices=('blow', 'rest'), help='without one, only read')
    parser.add_argument('--where', help="the folder the note of what stood before is kept in (the keeper's own, unless given)")
    args = parser.parse_args(argv)
    if args.where:
        where = Path(args.where)
    else:
        from ..engine import keeper
        where = keeper.folder()
    try:
        card = open_card()
        try:
            if args.word is None:
                has, on = card.zero_rpm()
                print("the card's tuning is as it came from the maker" if card.at_factory()
                      else "the card's tuning has been changed from the maker's")
                print('Zero RPM: ' + ('the card has no such thing' if not has else 'on (the fans stand still at rest)' if on
                                      else 'off (the fans keep turning)'))
                print('the fan curve it holds:', words(card.curve()))
                print(f'the most it allows its fans: {card.most()} %')
                print('a note of what stood before the fans were put to their most: ' + ('there' if left(where) else 'none'))
                return 0
            fans = Fans(card, where, say=lambda text: note(where, text), sleep=sleep)
            fans.blow() if args.word == 'blow' else fans.rest()
        finally:
            card.close()
    except Exception as error:                  # said in one line, for whoever started this to hand on
        print(f'{error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
