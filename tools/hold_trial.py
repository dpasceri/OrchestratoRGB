"""The wallpaper's hold on the keyboard, tried on a hidden desktop: the owner's screen, keyboard
and stored answers are not touched.

    python3 tools/hold_trial.py

`show --hold` (orchestratorgb/screensaver/window.py) cannot be tried by a test: it needs a desktop, and on
the owner's own it takes their keyboard and puts a question to them. So this stands up a second
desktop with no monitor (the same gnome-shell, on a bus of its own, its settings and data in a
folder that is thrown away) and types on it through that desktop's own remote-desktop door. It
opens the real window (`window.Window`, as the show makes it) beside a plain one and says, line
by line, what it saw:

- a picture that opens over another window is given the keyboard, and the desktop asks its
  question (Allow or Deny) the first time;
- Esc on the question is its Deny: the picture then never holds, and Esc ends it;
- Enter on the question is its Allow, and the answer is kept under the name of the window's
  desktop entry (deploy/rgb-screensaver.desktop);
- held, the window switcher's keys, the Super key, a letter and Esc all stop at the picture:
  it keeps the keyboard, the window under it gets nothing, and Esc does not close it;
- held, the pointer is pinned: however the mouse is moved it stays where it was;
- Super+Esc gives the shortcuts back and frees the pointer, and the window switcher then works;
- a second showing holds at once, with no question, and when it ends the pointer is where it
  was left however the mouse was moved meanwhile;
- a picture another window opened over can ask to come forward, and holds again, pointer too.

It ends with how many of those held true (and a nonzero exit if one did not). It draws a few
black frames on the monitor's card and so waits for a showing screen saver to end, like the
other tools. What it cannot say: whether the owner's own desktop, with their windows on it,
hands a freshly started picture the keyboard. The show's journal says that at every start.
"""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from orchestratorgb.screensaver import gl as G                   # noqa: E402
from orchestratorgb.screensaver.control import UNIT              # noqa: E402
from orchestratorgb.screensaver.tools import card_for            # noqa: E402
from orchestratorgb.screensaver.window import HELD, Window       # noqa: E402

NAME = 'rgb-hold-trial'                                   # the hidden desktop's socket, beside the real one
ESC, ENTER, A, TAB, ALT, SUPER, SHIFT = 1, 28, 30, 15, 56, 125, 42     # keys, as the kernel numbers them
RD = 'org.gnome.Mutter.RemoteDesktop'
STORE = 'org.freedesktop.impl.portal.PermissionStore'


def outside():
    """Make the folder, then run this file again on a bus of its own with every folder a desktop
    writes to pointed into it."""
    card_for('auto', wait=True)                           # not beside a showing screen saver
    with tempfile.TemporaryDirectory(prefix='rgb-hold-trial-') as folder:
        for part in ('data/applications', 'config', 'cache'):
            os.makedirs(os.path.join(folder, part))
        shutil.copy2(REPO / 'deploy' / (UNIT + '.desktop'), os.path.join(folder, 'data/applications'))
        env = dict(os.environ, XDG_DATA_HOME=folder + '/data', XDG_CONFIG_HOME=folder + '/config',
                   XDG_CACHE_HOME=folder + '/cache', RGB_HOLD_TRIAL=folder)
        for name in ('GNOME_SHELL_SESSION_MODE', 'WAYLAND_DISPLAY', 'DISPLAY'):
            env.pop(name, None)
        try:
            return subprocess.run(['dbus-run-session', '--', sys.executable, __file__], env=env,
                                  stderr=subprocess.DEVNULL, timeout=120).returncode
        finally:
            for left in (NAME, NAME + '.lock'):
                try:
                    os.unlink(os.path.join(os.environ['XDG_RUNTIME_DIR'], left))
                except OSError:
                    pass


def desktop(folder):
    """Start the hidden desktop and wait for its socket. A fresh one would greet its user and
    mount whatever is plugged in (a phone or tablet plugged in is asked to trust it): both off."""
    for schema, key, value in (('org.gnome.shell', 'welcome-dialog-last-shown-version', '999'),
                               ('org.gnome.desktop.media-handling', 'automount', 'false'),
                               ('org.gnome.desktop.media-handling', 'automount-open', 'false')):
        subprocess.run(['gsettings', 'set', schema, key, value], check=False, capture_output=True)
    monitors_card = next((pci for node, pci, screen in G.cards() if screen), None)
    env = dict(os.environ)
    if monitors_card:                                     # the monitor's card, never one that holds other work
        env['DRI_PRIME'] = 'pci-' + monitors_card.replace(':', '_').replace('.', '_')
    log = open(os.path.join(folder, 'desktop.log'), 'w')
    shell = subprocess.Popen(['gnome-shell', '--headless', '--no-x11', '--virtual-monitor', '1920x1080',
                              '--wayland-display', NAME], env=env, stdout=log, stderr=log)
    socket = os.path.join(os.environ['XDG_RUNTIME_DIR'], NAME)
    for _ in range(150):
        if os.path.exists(socket) or shell.poll() is not None:
            break
        time.sleep(0.1)
    if not os.path.exists(socket):
        shell.kill()
        raise SystemExit("the hidden desktop did not start: " + open(log.name).read()[-600:])
    time.sleep(2.0)                                       # its own start-up, before anything is opened on it
    os.environ['WAYLAND_DISPLAY'] = NAME
    return shell


class Trial:
    def __init__(self):
        import gi
        gi.require_version('Gio', '2.0')
        from gi.repository import Gio, GLib
        self.variant = GLib.Variant
        self.failed = GLib.Error
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        self.session = self.call(RD, '/org/gnome/Mutter/RemoteDesktop', RD, 'CreateSession').unpack()[0]
        self.call(RD, self.session, RD + '.Session', 'Start')
        self.windows, self.ctx, self.good, self.bad = [], None, 0, 0

    def call(self, dest, path, iface, method, args=None):
        return self.bus.call_sync(dest, path, iface, method, args, None, 0, 5000, None)

    def pump(self, seconds):
        ends = time.monotonic() + seconds
        while time.monotonic() < ends:
            for window in self.windows:
                window.d.dispatch(0.01)
            if not self.windows:
                time.sleep(0.01)

    def tap(self, *codes):
        """The keys go down in order and come up in turn, as a hand does a shortcut."""
        for code, down in [(c, True) for c in codes] + [(c, False) for c in reversed(codes)]:
            self.call(RD, self.session, RD + '.Session', 'NotifyKeyboardKeycode', self.variant('(ub)', (code, down)))
            self.pump(0.05)
        self.pump(0.4)

    def move(self, dx, dy):
        """The mouse is moved by so much."""
        self.call(RD, self.session, RD + '.Session', 'NotifyPointerMotionRelative', self.variant('(dd)', (dx, dy)))
        self.pump(0.4)

    def watch(self, window):
        """Keep where the window last saw the pointer (`at`) and how many moves it was told of (`moves`)."""
        window.at, window.moves = None, 0
        hide = window._pointer.handlers['enter']

        def enter(serial, surface, x, y):
            window.at = (round(x), round(y))
            hide(serial, surface, x, y)

        def motion(when, x, y):
            window.at, window.moves = (round(x), round(y)), window.moves + 1
        window._pointer.handlers.update(enter=enter, motion=motion)

    def open(self, app_id, title, hold):
        window = Window(title=title, app_id=app_id, want_hdr=False, hold=hold)
        self.watch(window)
        if self.ctx is None:
            self.ctx = G.Context(window.card_node() or 'screen')
        window.buffers(self.ctx, 3)
        slot = window.acquire(1.0)
        self.ctx.clear(slot.target, (0.0, 0.0, 0.0, 1.0))
        self.ctx.finish()
        window.present(slot)
        self.windows.append(window)
        self.pump(1.5)
        return window

    def close(self, window):
        self.windows.remove(window)
        window.destroy()
        self.pump(0.5)

    def stored(self):
        """What the hidden desktop has kept of answers to its question (its own store, in the folder)."""
        try:
            return self.call(STORE, '/' + STORE.replace('.', '/'), STORE, 'Lookup',
                             self.variant('(ss)', ('gnome', 'shortcuts-inhibitor'))).unpack()[0]
        except self.failed:
            return {}

    def check(self, what, true, seen=''):
        self.good, self.bad = self.good + bool(true), self.bad + (not true)
        print(f"{'ok  ' if true else 'NOT '} {what}" + (f"   [{seen}]" if seen and not true else ''), flush=True)

    def run(self):
        entry = UNIT + '.desktop'
        self.tap(SHIFT)                                   # the hidden desktop has a keyboard from its first key on
        self.move(5, 5)                                   # ... and a pointer from the mouse's first move on
        self.tap(ESC)                                     # a fresh desktop starts in its overview: leave it
        self.pump(1.0)
        other = self.open('rgb-trial-other', 'another window', hold=False)
        self.tap(A)
        self.check("a plain window alone has the keyboard", other.focused and other.keys == [A], other.keys)
        self.move(40, 30)
        self.check("... and is told as the mouse moves the pointer over it", other.moves > 0 and other.at, other.at)

        refused = self.open('rgb-trial-refused', 'a picture to refuse', hold=True)
        self.tap(ESC)                                     # Esc on the question is its Deny
        self.pump(1.0)
        self.check("Esc on the question is its Deny: the desktop says nothing more, and the picture does not hold "
                   "the keyboard or the pointer", refused.hold == 'asked' and refused.focused and not refused.closed
                   and not refused.pointer_held, refused.hold)
        self.tap(ESC)
        self.check("... so Esc ends that picture, as it ends one that was never to hold", refused.closed)
        self.close(refused)

        picture = self.open(UNIT, 'RGB screen saver', hold=True)
        self.check("the picture, opened over it, was given the keyboard and the desktop put its question",
                   picture.hold == 'asked' and not other.focused, picture.hold)
        self.check("nothing is kept before the answer", entry not in self.stored(), self.stored())
        self.tap(ENTER)
        self.pump(1.0)
        self.check("Enter on the question is its Allow: the picture holds",
                   picture.hold == HELD and picture.focused, picture.hold)
        self.check("the answer is kept under the desktop entry's name",
                   self.stored().get(entry) == ['GRANTED'], self.stored())

        for keys, name in (((ALT, TAB), "the window switcher's keys"), ((SUPER,), "the Super key"),
                           ((A,), "a letter"), ((ESC,), "Esc")):
            picture.keys.clear()
            other.keys.clear()
            self.tap(*keys)
            self.check(f"held, {name} went no further than the picture: it keeps the keyboard, the other window "
                       "gets nothing, it stays open", picture.focused and not other.focused and picture.keys == list(keys)
                       and not other.keys and not picture.closed, (picture.keys, other.keys, picture.closed))

        # Where it stands is what counts: after its question the desktop tells the picture once more
        # where the pointer is, at the mouse's first move, without having moved it.
        spot, under = picture.at, other.moves
        self.move(7, 5)
        self.move(300, 200)
        self.check("held, the pointer is pinned: however the mouse is moved it stays where it was, and the window "
                   "under the picture is told nothing", picture.pointer_held and spot and picture.at == spot
                   and other.moves == under, (picture.pointer_held, spot, picture.at))
        told = (picture.moves,)

        self.tap(SUPER, ESC)
        self.pump(0.5)
        self.check("Super+Esc gives the shortcuts back", picture.hold == 'released' and not picture.closed, picture.hold)
        self.move(60, 40)
        self.check("... and frees the pointer: the mouse moves it again", not picture.pointer_held
                   and picture.moves > told[0], (picture.pointer_held, picture.moves))
        self.tap(ALT, TAB)
        self.pump(0.8)
        self.check("... and the window switcher then leads out of the picture", other.focused and not picture.focused)
        self.close(picture)

        self.move(3, 3)
        left = other.at                                   # where the owner leaves the pointer, on the window under the picture
        again = self.open(UNIT, 'RGB screen saver', hold=True)
        self.check("a second showing holds at once, with no question, keyboard and pointer",
                   again.hold == HELD and again.focused and again.pointer_held, (again.hold, again.pointer_held))
        self.move(-250, 150)
        self.move(90, -310)
        self.close(again)
        self.pump(0.5)
        self.check("when the picture ends the pointer is where it was left, however the mouse was moved meanwhile",
                   other.at == left, (left, other.at))

        again = self.open(UNIT, 'RGB screen saver', hold=True)
        third = self.open('rgb-trial-third', 'a third window', hold=False)
        self.check("a window opened over the picture takes the keyboard, and the pointer is free meanwhile",
                   third.focused and not again.focused and not again.pointer_held)
        self.check("the picture can ask to come forward", again.come_forward())
        self.pump(1.5)
        again.keys.clear()
        third.keys.clear()
        self.tap(ALT, TAB)
        self.check("... and has the keyboard again, and holds it and the pointer", again.focused and not third.focused
                   and again.hold == HELD and again.pointer_held and again.keys == [ALT, TAB] and not third.keys,
                   (again.keys, third.keys, again.pointer_held))

        for window in list(self.windows):
            self.close(window)
        self.ctx.close()
        self.call(RD, self.session, RD + '.Session', 'Stop')
        print(f"{self.good} held true, {self.bad} did not", flush=True)
        return 1 if self.bad else 0


def inside(folder):
    shell = desktop(folder)
    try:
        return Trial().run()
    finally:
        shell.terminate()
        try:
            shell.wait(10)
        except subprocess.TimeoutExpired:
            shell.kill()


if __name__ == '__main__':
    sys.exit(inside(os.environ['RGB_HOLD_TRIAL']) if os.environ.get('RGB_HOLD_TRIAL') else outside())
