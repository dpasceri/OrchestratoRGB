"""The graphics card's fans standing still at rest ("Zero RPM"): read it, or switch it.

    .venv\\Scripts\\python.exe tools\\windows\\card_fans.py                   (reads: is it on, and the fan curve)
    .venv\\Scripts\\python.exe tools\\windows\\card_fans.py --zero-rpm off    (the fans keep turning at rest)
    .venv\\Scripts\\python.exe tools\\windows\\card_fans.py --zero-rpm on     (the fans stand still at rest, as the card came)
    .venv\\Scripts\\pythonw.exe tools\\windows\\card_fans.py --zero-rpm off --quietly
                                        (what the task "rgb-hardware card fans" runs at every sign-in and then once a
                                         minute for ten minutes: one look, and off again if it is on)

The card's lights are on its fans and show only while the fans turn, so Zero RPM is
kept switched off.

It goes through AMD's own newer library, ADLX, which is the door AMD's own program
(Adrenalin) offers for exactly this, so the two do not pull against each other. Only one
thing is ever set: Zero RPM. The fan curve is read and never written. As in
card_numbers.py, ADLX is reached through tables of functions, every place used is named
below from AMD's headers (IGPUTuning.h, IGPUManualFanTuning.h), and each thing is asked
what it is before anything is called in it.
"""
import argparse
import ctypes
import os
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import card_numbers                 # noqa: E402
from card_numbers import method, RELEASE, QUERY_INTERFACE        # noqa: E402

SYSTEM_GET_TUNING = 8                                   # IADLXSystemVtbl: GetGPUTuningServices
TUNING_AT_FACTORY, TUNING_FAN_SUPPORTED, TUNING_GET_FAN = 4, 10, 16     # IADLXGPUTuningServicesVtbl
FAN_GET_STATES, FAN_ZERO_SUPPORTED, FAN_ZERO_GET, FAN_ZERO_SET = 4, 8, 9, 10    # IADLXManualFanTuningVtbl
LIST_SIZE, LIST_AT_STATE = 3, 11                        # IADLXManualFanTuningStateListVtbl
STATE_SPEED, STATE_TEMPERATURE = 3, 5                   # IADLXManualFanTuningStateVtbl (4 and 6 set, and are never called)


def as_kind(thing, kind):
    """The same thing as an interface of the kind named, or OSError: so that no place is called in a wrong table."""
    got = ctypes.c_void_p()
    asked = method(thing, QUERY_INTERFACE, ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_void_p))
    if asked(thing, kind, ctypes.byref(got)) or not got.value:
        raise OSError(f'ADLX gave something that is not an {kind}; nothing more is asked of it')
    return got.value


class Fans:
    def __init__(self):
        self.adlx = adlx = card_numbers.Adlx()
        self.tuning = adlx.out('IADLXGPUTuningServices', adlx.system.value, SYSTEM_GET_TUNING)
        if not self.flag(self.tuning, TUNING_FAN_SUPPORTED, adlx.gpu):
            raise OSError("ADLX says this card's fans cannot be tuned")
        plain = ctypes.c_void_p()
        answer = method(self.tuning, TUNING_GET_FAN, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p))(
            self.tuning, adlx.gpu, ctypes.byref(plain))
        if answer or not plain.value:
            raise OSError(f'ADLX would not hand over the fans (it said {answer})')
        self.fan = as_kind(plain.value, 'IADLXManualFanTuning')
        method(plain.value, RELEASE)(plain.value)

    def flag(self, thing, place, *before):
        got = ctypes.c_uint8()
        kinds = [ctypes.c_void_p] * len(before) + [ctypes.POINTER(ctypes.c_uint8)]
        answer = method(thing, place, *kinds)(thing, *before, ctypes.byref(got))
        if answer:
            raise OSError(f'ADLX, place {place}, said {answer}')
        return bool(got.value)

    def at_factory(self):
        return self.flag(self.tuning, TUNING_AT_FACTORY, self.adlx.gpu)

    def zero_rpm(self):
        """(whether the card has Zero RPM at all, whether it is on)"""
        has = self.flag(self.fan, FAN_ZERO_SUPPORTED)
        return has, (self.flag(self.fan, FAN_ZERO_GET) if has else None)

    def set_zero_rpm(self, on):
        answer = method(self.fan, FAN_ZERO_SET, ctypes.c_uint8)(self.fan, 1 if on else 0)
        if answer:
            raise OSError(f'ADLX would not switch Zero RPM (it said {answer})')

    def curve(self):
        """[(temperature C, fan %)] as the card holds it. Read only."""
        states = self.adlx.out('IADLXManualFanTuningStateList', self.fan, FAN_GET_STATES)
        points = []
        for place in range(method(states, LIST_SIZE, result=ctypes.c_uint)(states)):
            state = self.adlx.out('IADLXManualFanTuningState', states, LIST_AT_STATE, place, before=(ctypes.c_uint,))
            points.append((self.adlx.value(state, STATE_TEMPERATURE, ctypes.c_int), self.adlx.value(state, STATE_SPEED, ctypes.c_int)))
            method(state, RELEASE)(state)
        method(states, RELEASE)(states)
        return points

    def close(self):
        method(self.fan, RELEASE)(self.fan)
        method(self.tuning, RELEASE)(self.tuning)
        self.adlx.close()


def note(text, where=None):
    """One line into a small log beside the keeper's (card-fans.log), and to whoever watches."""
    print(text)
    try:
        folder = Path(where or os.environ.get('LOCALAPPDATA') or Path.home()) / 'rgb-hardware'
        folder.mkdir(parents=True, exist_ok=True)
        with open(folder / 'card-fans.log', 'a', encoding='utf-8') as file:
            file.write(f'{time.strftime("%Y-%m-%d %H:%M:%S")} {text}\n')
    except OSError:
        pass


def keep_off(open_fans=Fans, say=note):
    """One look, as the task runs it: switch Zero RPM off if it is on. True when it had
    to. It says so when it switched and when it could not look, and nothing when Zero
    RPM is off already, so that its log stays short.

    This runs at every sign-in and then once a minute for ten minutes, each time as a
    program of its own: AMD's program sets its own settings anew a while after a sign-in,
    so one look is not enough; and AMD's library does not take being opened a second time
    in one program (tried: the second opening failed with an access violation, every one
    after it with "ADLXInitialize said 2"), so one program does not look twice."""
    try:
        fans = open_fans()
        try:
            has, on = fans.zero_rpm()
            if has and on:
                fans.set_zero_rpm(False)
                say('Zero RPM was on: switched off, so the fans keep turning')
                return True
        finally:
            fans.close()
    except Exception as error:                      # AMD's library not up yet just after a sign-in, or anything else
        say(f'Zero RPM could not be looked at: {error}')
    return False


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--zero-rpm', choices=('on', 'off'), help='switch it; without this, only read')
    parser.add_argument('--quietly', action='store_true',
                        help='with --zero-rpm off, as the task runs it: one look, a line in the log only if it had to switch or could not look')
    args = parser.parse_args()
    if args.quietly:
        if args.zero_rpm != 'off':
            parser.error('--quietly goes with --zero-rpm off')
        keep_off()
        return 0
    fans = Fans()
    try:
        has, on = fans.zero_rpm()
        print("the card's tuning is as it came from the maker" if fans.at_factory() else "the card's tuning has been changed from the maker's")
        print('Zero RPM: ' + ('the card has no such thing' if not has else 'on (the fans stand still at rest)' if on else 'off (the fans keep turning)'))
        print('the fan curve it holds (read only):', ', '.join(f'{speed} % at {temperature} C' for temperature, speed in fans.curve()))
        print('the fan now:', fans.adlx.read()['fan rpm'], 'rpm')
        if args.zero_rpm and has:
            fans.set_zero_rpm(args.zero_rpm == 'on')
            has, on = fans.zero_rpm()
            print('switched. Zero RPM is now ' + ('on' if on else 'off')
                  + ('' if on == (args.zero_rpm == 'on') else ': NOT what was asked for'))
    finally:
        fans.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
