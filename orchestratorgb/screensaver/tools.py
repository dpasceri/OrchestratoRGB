"""Off-screen tools: look at a scene and measure it without touching the monitor.

    python3 -m orchestratorgb.screensaver shots  SCENE --at 2,10,30      stills at those seconds
    python3 -m orchestratorgb.screensaver strip  SCENE --at 20            consecutive frames + a long exposure
    python3 -m orchestratorgb.screensaver bench  SCENE                    milliseconds per frame at 5120x2160

They draw on the monitor's own card, beside the desktop. While the screen saver
is showing they wait for it to end instead of drawing (`card_for`): on its card
they would make its picture stutter, and the other cards are not for this. They
look again about once a second while they draw (`Lookout`): when it starts,
shots and strip wait for it to end and go on, and bench stops.
One of them draws on a card at a time (`card_turn`): a second one waits, so a
timing is never spoilt by another picture being drawn beside it.
A scene always starts at t = 0 and is stepped frame by frame to the moments
asked for, exactly as it runs on screen. They make no showing's moment
(`show.moment`): a scene starts at its one fixed start, the same every run,
unless `--showing` names one. The show time of each frame (the lights' clock,
`engine.Frame.show`) is the scene's own time, so a picture at 12 s is the
moment the lights show at show second 12; `--show` starts it elsewhere. The
picture's glass is this PC's own where its room table has the monitor
(`engine.glass_of`), else the stand-in.
"""
import os
import statistics
import time

from PIL import Image, ImageChops

from . import gl as G
from .engine import PREVIEW_HEADROOM, Renderer, glass_of

FULL = (5120, 2160)
SCREEN_HZ = 165.0
BUDGET_MS = 1000.0 / SCREEN_HZ          # 6.06: a frame later than this misses the screen's next refresh
TARGET_MS = 4.5                         # what a scene must hold, leaving room for the desktop's own work


class NotASwitch(ValueError):
    """A --set the scene cannot take: an item that is not name=value, or a name the scene does not
    read. Refused in plain words: a name the scene does not read changes nothing, and a timing with
    it would seem to time the scene without that part while it timed the whole scene."""


def parse_set(text):
    """'risers=0,grass_amount=2.5,look=old' -> {'risers': 0, 'grass_amount': 2.5, 'look': 'old'}.
    Whether the scene reads each name is known once it is built (`Rig` refuses one it does not)."""
    found = {}
    for item in filter(None, (part.strip() for part in text.split(','))):
        name, equals, value = item.partition('=')
        if not equals or not name.strip():
            raise NotASwitch(f"--set takes name=value, not {item!r}")
        for kind in (int, float):
            try:
                value = kind(value)
                break
            except ValueError:
                pass
        found[name.strip()] = value
    return found


def switches(args):
    """--set name=value,name=value: a scene's named switches (`kit.opt`), other than as it runs."""
    return parse_set(getattr(args, 'set', ''))


class Showing(RuntimeError):
    """The screen saver is showing, so an off-screen tool has no card to draw on."""


SHOWING = ("the screen saver is showing: its card must not stutter and any other card may be doing work of its own, "
           "so nothing is drawn off-screen until it ends (the deck's key stops it; --card names a card anyway)")


def card_for(wish='auto', wait=False):
    """The card an off-screen tool draws on. 'auto' is the monitor's own card: it is the one
    meant for pictures, and the other cards (they may hold other work, such as an AI) are not
    to be heated for this. While the screen saver is showing 'auto' has no card to give:
    drawing beside it would make its picture stutter. Then `wait` decides: wait for it to end,
    saying why once (the tools run by hand), or raise Showing (the tests, which skip). The
    tools do not move to a spare card by themselves then: the screen saver is turned on often
    and without a word, and that would put test pictures on the other cards."""
    if wish != 'auto':
        return wish
    from .control import running
    told = False
    while running():
        if not wait:
            raise Showing(SHOWING)
        if not told:
            print('waiting: ' + SHOWING, flush=True)
            told = True
        time.sleep(1.0)
    return 'screen'


_TURNS = {}                             # render node -> [its lock file, how many rigs of this process hold it]


def card_turn(node):
    """Wait for this process's turn on the card `node` and hold it until `card_done`. Several
    people (or agents) work on scenes at once; their stills and timings queue here."""
    held = _TURNS.get(node)
    if held:
        held[1] += 1
        return
    import fcntl                        # Linux's file lock, taken as the card is opened
    lock = open(f"/tmp/rgb-screensaver-bench-{os.path.basename(node)}.lock", 'w')
    fcntl.flock(lock, fcntl.LOCK_EX)
    _TURNS[node] = [lock, 1]


def card_done(node):
    held = _TURNS.get(node)
    if held:
        held[1] -= 1
        if held[1] <= 0:
            held[0].close()
            del _TURNS[node]


def take_card(wish='auto', wait=False):
    """The render node a tool draws on, in its turn (`card_turn`; hand it back with `card_done`).
    `card_for` is asked again once the turn is ours: the turn can be a long wait behind another
    tool, and the screen saver may have started in it."""
    node = G.pick_card(card_for(wish, wait))
    card_turn(node)
    try:
        card_for(wish, wait)
    except BaseException:
        card_done(node)
        raise
    return node


LOOK_EVERY = 1.0                        # seconds between two looks at the screen saver while a tool draws


class Lookout:
    """While a tool draws on the monitor's card it looks about once a second whether the screen
    saver has started (`clear`, before each piece of drawing), and draws nothing beside it. A
    measuring run that looked only as it began once drew beside the screen saver for four
    minutes, which then showed 5 to 41 frames a second where it shows 165. When it shows: with
    `wait` (a tool run by hand) the run waits for it to end, saying why once,
    and goes on as if nothing had happened; without, `stop` is called with why if it is set (the
    scene tests skip), and Showing is raised. A card named outright is not looked after: `card_for`
    takes it as named. `settle` (the context's finish) is called before each look, so that nothing
    handed to the card before it is still being drawn after it."""

    def __init__(self, wish='auto', wait=False, settle=None, clock=None):
        self.on, self.wait, self.settle, self.clock = wish == 'auto', wait, settle, clock or time.monotonic
        self.stop = None
        self.looked = self.clock()          # the card was just taken, after a look

    def clear(self, wait=None):
        """Before drawing: returns at once, or once the screen saver has ended, or raises Showing.
        `wait` overrides the lookout's own for this look (bench never waits: a pause spoils a timing)."""
        if not self.on or self.clock() - self.looked < LOOK_EVERY:
            return
        if self.settle:
            self.settle()
        try:
            card_for('auto', self.wait if wait is None else wait)
        except Showing as why:
            if self.stop:
                self.stop(str(why))
            raise
        self.looked = self.clock()


def parse_size(text):
    if text == 'full':
        return FULL
    w, h = text.lower().split('x')
    return int(w), int(h)


class Rig:
    """A scene running off-screen at a chosen size, with a place to encode previews. It looks
    about once a second, as it steps and takes pictures, whether the screen saver has started
    (`lookout`): `wait` says whether it then waits for it to end or raises Showing."""

    def __init__(self, scene, size, card='auto', headroom=PREVIEW_HEADROOM, seed=1, step_hz=SCREEN_HZ, options=None,
                 wait=False, showing=None, show=None):
        self.node = take_card(card, wait)
        try:
            self.ctx = G.Context(self.node)
        except Exception:
            card_done(self.node)
            raise
        self.lookout = Lookout(card, wait, self.ctx.finish)
        self.w, self.h = size
        self.renderer = Renderer(self.ctx, self.w, self.h, headroom)
        self.renderer.glass = glass_of()        # this PC's own glass, as its room table has the monitor, or the stand-in
        # (showing None: the scene's one fixed start; show None: the show time is the scene's own time)
        self.renderer.start(scene, seed, options, showing, show)
        kit = self.renderer.scene.kit
        unread = kit.unread()
        if unread:                                               # it would run as if they were not set
            self.close()
            raise NotASwitch(f"{scene} reads no switch called {' or '.join(unread)}, so setting "
                             f"{'it' if len(unread) == 1 else 'them'} would change nothing "
                             f"(the switches it read: {', '.join(sorted(kit.read)) or 'none'})")
        self.preview = self.ctx.target(self.w, self.h, 'rgba8')
        self.dt = 1.0 / step_hz

    def step(self):
        """One frame on, once the screen saver is not showing."""
        self.lookout.clear()
        self.renderer.step(self.dt)

    def advance_to(self, seconds):
        """Step frames until the scene's clock reaches `seconds`; returns frames stepped."""
        stepped = 0
        while self.renderer.t + 1e-9 < seconds or self.renderer.n == 0:
            self.step()
            stepped += 1
        return stepped

    def picture(self, view='sdr', crop=None):
        """The last frame as a PIL image. crop = (x, y, w, h) in picture pixels from the top left."""
        self.lookout.clear()
        self.renderer.encode(self.preview, view)
        rect = None
        if crop:
            x, y, w, h = crop
            rect = (x, self.h - y - h, w, h)
        data, size = self.ctx.pixels(self.preview, rect)
        return Image.frombytes('RGBA', size, data).convert('RGB')

    def close(self):
        if self.ctx is not None:
            self.ctx.close()
            self.ctx = None
            card_done(self.node)


def _fit(image, width):
    if image.width <= width:
        return image
    return image.resize((width, round(image.height * width / image.width)), Image.LANCZOS)


def _stats_line(stats, headroom):
    return (f"mean brightness {stats['mean']:.3f} of white, above white {100 * stats['above_white']:.2f} % of the "
            f"picture, near the screen's limit {100 * stats['near_limit']:.3f} %, brightest value "
            f"{stats['peak']:.2f} (limit {headroom:g})")


def shots(args):
    size = parse_size(args.size)
    times = sorted(float(t) for t in args.at.split(','))
    os.makedirs(args.out, exist_ok=True)
    rig = Rig(args.scene, size, args.card, args.headroom, args.seed, args.step_hz, switches(args), wait=True,
              showing=args.showing, show=args.show)
    crop = tuple(int(v) for v in args.crop.split(',')) if args.crop else None
    thumbs, started = [], time.perf_counter()
    for seconds in times:
        rig.advance_to(seconds)
        stats = rig.renderer.stats()
        for view in args.view.split(','):
            image = rig.picture(view, crop)
            tag = f"{args.scene}-{view}-t{seconds:g}" + (f"-crop{crop[0]}_{crop[1]}" if crop else '')
            path = os.path.join(args.out, tag + '.png')
            (image if (crop or args.keep_full) else _fit(image, args.fit)).save(path)
            print(f"t={seconds:g}s {view}: {path}")
            if view == args.view.split(',')[0]:
                thumbs.append(_fit(image, 1280))
        print(f"    {_stats_line(stats, rig.renderer.headroom)}")
    if len(thumbs) > 1 and not crop:
        sheet = Image.new('RGB', (thumbs[0].width, sum(t.height for t in thumbs) + 8 * (len(thumbs) - 1)), (40, 40, 40))
        y = 0
        for thumb in thumbs:
            sheet.paste(thumb, (0, y))
            y += thumb.height + 8
        path = os.path.join(args.out, f"{args.scene}-sheet.png")
        sheet.save(path)
        print(f"sheet (top to bottom = {', '.join(f'{t:g}s' for t in times)}): {path}")
    errors = rig.ctx.errors()
    print(f"{rig.renderer.n} frames stepped at {size[0]}x{size[1]} in {time.perf_counter() - started:.1f} s"
          + (f"; GL errors {errors}" if errors else ''))
    rig.close()


def strip(args):
    """Consecutive frames, to judge motion: a strip of them, and one long exposure
    (each pixel's brightest moment over the frames) that draws every moving thing's path."""
    size = parse_size(args.size)
    os.makedirs(args.out, exist_ok=True)
    rig = Rig(args.scene, size, args.card, args.headroom, args.seed, args.step_hz, switches(args), wait=True,
              showing=args.showing, show=args.show)
    crop = tuple(int(v) for v in args.crop.split(',')) if args.crop else None
    rig.advance_to(args.at)
    frames, trail = [], None
    for i in range(args.frames * args.every):
        if i:
            rig.step()
        image = rig.picture('sdr', crop)
        trail = image if trail is None else ImageChops.lighter(trail, image)
        if i % args.every == 0:
            frames.append(_fit(image, args.fit // 2))
    sheet = Image.new('RGB', (frames[0].width, sum(f.height for f in frames) + 4 * (len(frames) - 1)), (40, 40, 40))
    y = 0
    for frame in frames:
        sheet.paste(frame, (0, y))
        y += frame.height + 4
    base = os.path.join(args.out, f"{args.scene}-t{args.at:g}")
    sheet.save(base + '-strip.png')
    _fit(trail, args.fit).save(base + '-exposure.png')
    spacing = args.every * rig.dt * 1000
    print(f"strip ({len(frames)} frames, {spacing:.1f} ms apart, top = first): {base}-strip.png")
    print(f"long exposure over {args.frames * args.every * rig.dt:.2f} s: {base}-exposure.png")
    rig.close()


def bench(args):
    """How long the card takes per frame at the monitor's size, scene + glow + encode. If the
    screen saver starts while it runs, it stops there and says so: it would make its picture
    stutter, and a timing beside it, or across a pause, says nothing about the scene."""
    size = parse_size(args.size)
    rig = Rig(args.scene, size, args.card, args.headroom, args.seed, options=switches(args), wait=True,
              showing=args.showing, show=args.show)
    final = rig.ctx.target(size[0], size[1], 'rgb10a2')
    renderer = rig.renderer
    times = []
    try:
        start = time.perf_counter()
        while renderer.t < args.warm:
            rig.lookout.clear(wait=False)
            renderer.step(rig.dt)
            renderer.encode(final, 'hdr')
        rig.ctx.finish()
        warm_s = time.perf_counter() - start
        for _ in range(round(args.seconds * SCREEN_HZ)):
            rig.lookout.clear(wait=False)                # (before the frame's timing)
            began = time.perf_counter()
            renderer.step(rig.dt)
            renderer.encode(final, 'hdr')
            rig.ctx.finish()
            times.append(1000 * (time.perf_counter() - began))
    except Showing:
        print(f"{args.scene}: the screen saver started, so bench stopped after {len(times)} timed frames and says "
              f"nothing: beside it the timing is spoilt and its picture stutters (run bench again when it ends)")
        rig.close()
        return False
    times.sort()

    def at(share):
        return times[min(len(times) - 1, int(share * len(times)))]
    median, p99 = statistics.median(times), at(0.99)
    late = sum(1 for t in times if t > BUDGET_MS)
    print(f"{args.scene} at {size[0]}x{size[1]} on {rig.ctx.node} ({len(times)} frames after {args.warm:g} s "
          f"warm-up that took {warm_s:.1f} s)")
    print(f"  per frame: median {median:.2f} ms, 95 % under {at(0.95):.2f}, 99 % under {p99:.2f}, worst {times[-1]:.2f}")
    print(f"  frames over the screen's {BUDGET_MS:.2f} ms: {late} of {len(times)}")
    verdict = 'OK' if median <= TARGET_MS and p99 <= BUDGET_MS - 0.4 else 'TOO SLOW'
    print(f"  {verdict}: the target is a median of {TARGET_MS} ms or less and 99 % under {BUDGET_MS - 0.4:.2f} ms")
    errors = rig.ctx.errors()
    if errors:
        print(f"  GL errors: {errors}")
    rig.close()
    return verdict == 'OK'
