"""The screen saver on the monitor: full screen, every refresh, until told to stop.

It follows the lights' theme: when the scene changes in the RGB app the picture
dims to black, the new theme's scene is built, and it rises again. Esc, the
deck's key (which stops this program's unit) or closing the window ends it with
a short fade.
"""
import gc
import json
import os
import random
import signal
import threading
import time
import urllib.request

from ..link.beat import SHOW_MOST
from . import gl as G
from .control import hold_lock
from .engine import NAMES, REFERENCE_NITS, Renderer, glass_of, scene_place
from .window import BTN_LEFT, HELD, ZERO_COPY, NoScreen, Window

# the desired settings alone: /v1/state's `desired`, without the observations (1 KB
# instead of 31, and the app need not gather them twice a second)
API = 'http://127.0.0.1:27600/v1/controls'
# the show's clock, as the app goes by it: the show time at a reading of this PC's stopwatch (docs/API.md)
CLOCK = 'http://127.0.0.1:27600/v1/show'
PACE_GAIN = 0.02                      # a frame's show time closes this share of a frame on the app's clock, at most
PACE_JUMP_S = 0.25                    # further off than this it is taken whole: the app started anew, or the picture rested
RISE_S, DIM_S = 1.6, 0.5              # the fade from black after a theme switch; to black
FIRST_RISE_S = 1.0                    # the fade from black at the start: the key was pressed to see it
STANDING = 'beads'                    # shown when the lights are on a scene with no screen saver
NEXT = '_next'                        # <name>_next: a scene being reworked, beside the one that runs (scene_place)
COMPARE_KEYS = {2: 0, 3: 1, 79: 0, 80: 1}     # the keys 1 and 2 (top row and number pad): as it runs, reworked
COMPARE_TOGGLE = (BTN_LEFT,)                  # a left click: the other one (it needs no keyboard focus)
SHOWING_SPAN = 365.25 * 86400.0               # a showing's moment is somewhere in a year of the scenes' clocks
HOLD_TOLD_S = 3.0                             # a hold that was asked for and has not come by now is said in the journal, with why
FORWARD_AFTER_S = 0.5                         # a picture that is to hold and has not been given the keyboard by now asks to come forward
HOLD_SAYS = {                                 # what the journal says as the hold changes (window.Window.hold)
    HELD: "holding the keyboard: no key or shortcut leaves the picture or reaches a window under it; the deck's "
          "key ends it (the desktop's own way out: Super+Esc, then Esc)",
    'released': "the desktop gave its shortcuts back (Super+Esc): Esc ends the picture again",
}
POINTER_SAYS = {                              # ... and as the pin on the pointer comes and goes (window.Window.pointer_held)
    True: "holding the pointer where it is: the mouse moves nothing until the picture ends",
    False: "the pointer is free (the picture has lost the keyboard for now, or the hold is over)",
}
HOLD_WHY = {                                  # why a hold that was asked for has not come
    'absent': "this desktop has no way for a window to hold the keyboard",
    'waiting': "the desktop has not given this window the keyboard, so keys still go to the window that has it",
    'asked': "the desktop has not said yes (its question, Allow or Deny, may be on the screen; or it was once "
             "answered Deny, which it remembers: docs/SCREENSAVER.md says how to ask again)",
}


def moment():
    """Where a new showing starts on the scenes' slow clocks, in seconds: a moment picked at random, so that
    the picture does not lie on the same pixels every time it is shown (firefly's sky starts there: where its
    to-and-fro has got to, and the moon's place among the stars): an OLED wears where light stands. The
    scenes are only told it: a clock could say it instead one day. Nothing off-screen picks one (a test's
    picture is the same every run)."""
    return random.SystemRandom().uniform(0.0, SHOWING_SPAN)


def monitor_peak_nits(default=604.0):
    """The brightest light the connected monitor asks for, from its identification
    data (the CTA-861 HDR static metadata block). 604 on the LG 39GX950B."""
    import glob
    for path in glob.glob('/sys/class/drm/card*-*/edid'):
        try:
            with open(path, 'rb') as data:
                raw = data.read()
        except OSError:
            continue
        for block in range(1, len(raw) // 128):
            ext = raw[block * 128:(block + 1) * 128]
            if ext[0] != 0x02:
                continue
            at = 4
            while at < ext[2]:
                tag, length = ext[at] >> 5, ext[at] & 31
                body = ext[at + 1:at + 1 + length]
                if tag == 7 and len(body) > 3 and body[0] == 6 and body[3]:
                    return 50.0 * 2 ** (body[3] / 32)
                at += 1 + length
    return default


class Pace:
    """The show time of each frame that goes to the screen.

    A frame is shown one refresh after the last, whatever moment it happened to be drawn
    at, so its show time is counted on a refresh at a time: motion on the show's clock is
    then as even as the scene's own. It is held to the app's clock (`truth`, what the
    app's show time is as the frame is drawn) by closing a little of the difference each
    frame (PACE_GAIN of a refresh at most, a fiftieth of the speed, which nothing shows),
    and taken whole where it is far off (PACE_JUMP_S: the first frame, an app started
    anew, a picture that rested at a frame a second). With no word from the app it counts
    on by itself; before the first word it is None, and the scene goes by its own time."""

    def __init__(self):
        self.at = None

    def frame(self, period, truth):
        """The show time of the next frame: `period` after the last one's, held to `truth`
        (None: the app has said nothing)."""
        if self.at is not None:
            self.at += period
        if truth is not None:
            off = None if self.at is None else truth - self.at
            if off is None or abs(off) > PACE_JUMP_S:
                self.at = truth
            else:
                self.at += max(-PACE_GAIN * period, min(PACE_GAIN * period, off))
        return self.at


def start_scene(renderer, name, showing=None):
    """Build the theme's scene for the showing's moment; if it will not build, say why and show
    another, so a broken scene never leaves the key dead. Returns the name now showing."""
    for candidate in dict.fromkeys((name, STANDING, 'example')):
        try:
            renderer.start(candidate, showing=showing)
            moment_said = '' if showing is None else f" from the moment {showing:.0f} s (shots --showing draws it)"
            print(f"screen saver: showing {candidate}{moment_said}", flush=True)
            return candidate
        except Exception as error:                # a shader that will not compile, a missing file
            print(f"screen saver: the {candidate} scene would not start: {error}", flush=True)
    raise SystemExit("screen saver: no scene could be started")


def reworked(name):
    """True when a reworked version of the scene stands beside it (themes/<name>/screensaver_next)."""
    return os.path.isdir(scene_place(name + NEXT)[1])


class Stage:
    """What the show draws with: one renderer and the theme's scene. With `compare` a second
    renderer holds the scene's reworked version when there is one (themes/<name>/screensaver_next: a
    scene is reworked there, so the deck's key keeps showing the one the owner knows). The
    keys 1 and 2 choose which of the two is drawn, a left click changes to the other one; the
    one not drawn stands still meanwhile, so each is judged at its own full speed. That flip,
    on the real monitor, is how the owner says whether a reworked scene is better: it must
    show at a glance."""

    def __init__(self, make, compare=False):
        self.as_it_runs, self.next = make(), make() if compare else None
        self.renderer, self.has_next, self.version = self.as_it_runs, False, 0
        self.moment = None

    def start(self, name):
        """Build the theme's scene (and its reworked version) for a new showing: both are given the same
        moment (moment()), so the flip shows the same sky in each. Returns the name now showing."""
        self.moment = moment()
        shown = start_scene(self.as_it_runs, name, self.moment)
        self.has_next = False
        if self.next is not None:
            self.next.clear()
            if reworked(shown):
                try:
                    self.next.start(shown + NEXT, showing=self.moment)
                    self.has_next = True
                except Exception as error:
                    print(f"screen saver: the reworked {shown} would not start: {error}", flush=True)
            print(f"screen saver: {shown}: key 1 as it runs, key 2 "
                  + ('reworked' if self.has_next else 'the same (nothing reworked beside it)')
                  + ', a left click the other one', flush=True)
        self.flip(1)
        return shown

    def flip(self, version):
        self.version = 1 if version and self.has_next else 0
        self.renderer = self.next if self.version else self.as_it_runs

    def press(self, key):
        """A key or mouse button from the window. True when it was one of the flip's."""
        if key in COMPARE_KEYS:
            self.flip(COMPARE_KEYS[key])
        elif key in COMPARE_TOGGLE:
            self.flip(not self.version)
        else:
            return False
        return True


class Follow(threading.Thread):
    """Asks the RGB app which theme the lights are on, twice a second, and what its show
    time is: `ahead`, how far the show time is ahead of this PC's stopwatch
    (time.monotonic, which every program on the PC reads the same), or None while the app
    has said none. An answer that is not a whole one, or says what is no theme or no time,
    is no answer, as when the app does not answer: what it said last stands, and it is
    asked again at the next turn. So nothing the app says ends the asking, and nothing but
    a time reaches the frames."""

    def __init__(self, fixed=None):
        super().__init__(name='theme', daemon=True)
        self.fixed, self.name = fixed, fixed or STANDING
        self.ahead = None

    @staticmethod
    def ask(url):
        """The app's answer at `url`, read as JSON, or None where there is no whole answer:
        the app does not answer or answers an error, the line closes halfway (http.client's
        IncompleteRead, which is neither an OSError nor a ValueError: it once ended this
        thread, and the picture followed the lights no more that showing), or what came is
        not JSON or is too deep to read. Whatever goes wrong on the way is no answer."""
        try:
            with urllib.request.urlopen(url, timeout=1.0) as reply:
                return json.load(reply)
        except Exception:
            return None

    def read(self):
        """The lights' theme, or None: no answer (the app is restarting: keep what is
        showing), or one that names no scene."""
        said = self.ask(API)
        scene = said.get('scene') if isinstance(said, dict) else None
        return scene if scene in NAMES else None

    def clock(self):
        """How far the app's show time is ahead of this PC's stopwatch, or None: the app does
        not answer, has no show clock, or said what is no clock. The show time and the
        stopwatch's reading are each a number from 0 to a hundred years of seconds
        (beat.SHOW_MOST, the most a show time is; the stopwatch counts from about when the
        PC started), so every frame can count with what is made of them: a whole number 400
        digits long once got through, and the frame loop could not make a float of it."""
        said = self.ask(CLOCK)
        if not isinstance(said, dict):
            return None
        show, stopwatch = said.get('show'), said.get('stopwatch')
        # (a bool is no number; NaN and the infinities fall outside, and a whole number of any size is compared exactly)
        if not all(type(n) in (int, float) and 0 <= n <= SHOW_MOST for n in (show, stopwatch)):
            return None
        return float(show) - float(stopwatch)

    def show_at(self, stopwatch):
        """The app's show time at a reading of this PC's stopwatch, or None while it has said none."""
        ahead = self.ahead
        return None if ahead is None else stopwatch + ahead

    def run(self):
        while True:
            if not self.fixed:
                self.name = self.read() or self.name
            ahead = self.clock()
            if ahead is not None:                 # (an app that is restarting says nothing: the last word stands)
                self.ahead = ahead
            time.sleep(0.5)


def show(args):
    lock = hold_lock()                             # held until this program ends
    if lock is None:
        print("screen saver: one is already showing", flush=True)
        return 0
    stop = threading.Event()
    for number in (signal.SIGTERM, signal.SIGINT):
        signal.signal(number, lambda *_: stop.set())
    follow = Follow(args.scene)
    if not args.scene:
        follow.name = follow.read() or STANDING
    follow.start()                                 # (it asks for the show's clock at once: the first frames have it)

    window, told, asked = None, False, time.monotonic()
    while window is None:                           # started while the monitor sleeps: wait for it
        try:
            window = Window(want_hdr=not args.sdr, hold=args.hold)
        except NoScreen as why:
            if not told:
                print(f"screen saver: waiting for the monitor ({why})", flush=True)
                told = True
            if stop.wait(1.0) or (args.seconds and time.monotonic() - asked > args.seconds):
                print("screen saver: ended before the monitor woke", flush=True)
                return 0
    ctx = G.Context(window.card_node() or 'screen')
    window.buffers(ctx, 3)
    reference = window.monitor.get('reference') or REFERENCE_NITS
    headroom = (args.headroom or monitor_peak_nits() / reference) if window.hdr else 1.0
    mode = 'hdr' if window.hdr else 'sdr'
    glass = glass_of()
    stage = Stage(lambda: Renderer(ctx, window.width, window.height, max(1.0, headroom), reference, glass), args.compare)
    pace = Pace()
    print(f"screen saver: {window.width}x{window.height} at {window.refresh_hz:.2f} Hz on {ctx.node}, "
          f"{'HDR, ' + format(headroom, '.2f') + ' times white' if window.hdr else 'SDR'}, {window.format} buffers",
          flush=True)
    print("screen saver: " + ("the picture's place in the room is this PC's own (its room table has the monitor)" if glass is not None
                              else "this PC's room table has no monitor: a scene that draws by place draws on a stand-in"), flush=True)
    clocked = False                                # the frames are on the lights' clock, as last told

    period = 1.0 / window.refresh_hz
    # Black at once, before the scene is built: the press must show on the screen
    # straight away. A scene can take a second or two to build, and with the desktop
    # still standing there a second press would stop it.
    first = window.acquire(1.0)
    if first is not None:
        ctx.clear(first.target, (0.0, 0.0, 0.0, 1.0))
        ctx.finish()
        window.present(first)
    black_after = time.monotonic() - asked
    wanted = follow.name                           # the theme asked for (what shows may be a stand-in)
    stage.start(wanted)
    print(f"screen saver: screen black after {black_after:.2f} s, scene ready after "
          f"{time.monotonic() - asked:.2f} s", flush=True)
    gc.collect()
    gc.freeze()                                    # a collection pause would cost a frame
    fade, fading_to, ends = 0.0, None, None        # fading_to: a theme name, or '' to leave
    rise_s = FIRST_RISE_S
    rested = False                                 # no frame is reaching the screen (window.resting), as last told
    hold, hold_told = window.hold, not args.hold   # the hold as last told; whether a hold that did not come has been said
    forward_asked = False                          # the picture has asked to be brought forward (once a showing)
    pointer_held = False                           # the pin on the pointer, as last told
    began = report_at = time.monotonic()
    frames = report_frames = 0
    if args.seconds:
        ends = began + args.seconds
    while not window.closed:
        slot = window.acquire(1.0)
        now = time.monotonic()
        if window.resting != rested:
            rested = window.resting
            print("screen saver: no frame is reaching the screen (the monitor sleeps or the picture is covered): "
                  "resting at one frame a second" if rested else "screen saver: the screen shows the picture again",
                  flush=True)
        if window.hold != hold:
            hold = window.hold
            if hold in HOLD_SAYS:
                print("screen saver: " + HOLD_SAYS[hold], flush=True)
                hold_told = True
        if window.pointer_held != pointer_held:
            pointer_held = window.pointer_held
            print("screen saver: " + POINTER_SAYS[pointer_held], flush=True)
        if hold == 'waiting' and not forward_asked and now - began > FORWARD_AFTER_S:
            forward_asked = True
            if window.come_forward():
                print("screen saver: the desktop had not given the picture the keyboard: asked it to bring the "
                      "picture forward", flush=True)
        if not hold_told and now - began > HOLD_TOLD_S:
            print("screen saver: not holding the keyboard: " + HOLD_WHY.get(hold, hold), flush=True)
            hold_told = True
        leaving = stop.is_set() or (ends and now >= ends)
        if slot is None:
            if leaving:
                break                               # asked to stop while the monitor sleeps
            continue
        if leaving and fading_to != '':
            fading_to = ''
        elif fading_to is None and follow.name != wanted:
            fading_to = follow.name
        if rested and fading_to is not None:
            fade = 0.0                              # nobody sees a fade: leave, or change the scene, at once
        elif fading_to is None:
            fade = min(1.0, fade + period / rise_s)
        else:
            fade = max(0.0, fade - period / DIM_S)
        if fade <= 0.0 and fading_to is not None:
            if fading_to == '':
                break
            wanted = fading_to
            stage.start(wanted)                     # the screen is black while this builds
            fading_to, rise_s = None, RISE_S
            gc.collect()
            continue
        while window.keys:
            key = window.keys.pop(0)
            if args.compare and stage.press(key):
                print(f"screen saver: showing {stage.renderer.name}", flush=True)
        renderer = stage.renderer
        show_time = pace.frame(period, follow.show_at(now))
        if not clocked and show_time is not None:
            clocked = True
            print("screen saver: on the lights' clock (the app's show time)", flush=True)
        renderer.step(period, show_time)
        # ease the fade so the rise starts gently and the dim ends gently
        eased = fade * fade * (3.0 - 2.0 * fade)
        renderer.encode(slot.target, mode, eased, flip=True)
        ctx.finish()
        window.present(slot)
        frames += 1
        if args.report and now - report_at >= args.report:
            shown = [s for s in window.shown if s[0] > 0]
            gaps = [b[0] - a[0] for a, b in zip(shown, shown[1:])]
            late = sum(1 for g in gaps if g > 1.5 * period)
            direct = sum(1 for s in shown if s[2] & ZERO_COPY)
            print(f"screen saver: {(frames - report_frames) / (now - report_at):.1f} frames a second, "
                  f"{late} late of {len(gaps)}, {direct} shown without a desktop copy", flush=True)
            window.shown.clear()
            report_at, report_frames = now, frames
    reason = window.reason or ('asked to stop' if stop.is_set() else 'time up')
    print(f"screen saver: ended ({reason}) after {frames} frames in {time.monotonic() - began:.0f} s", flush=True)
    window.destroy()
    ctx.close()
