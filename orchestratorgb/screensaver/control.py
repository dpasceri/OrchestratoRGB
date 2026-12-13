"""Starting and stopping the screen saver from the RGB app (the deck's key).

The screen saver runs as its own systemd user unit, `rgb-screensaver.service`:
it gets the desktop session's environment (the Wayland display) and lives apart
from this service, so restarting the RGB app never blanks it. While it runs it
holds a lock file; that is how the app knows, without asking systemd, whether
to start it or stop it and whether the key should look awake.

The key's showing holds the keyboard and the pointer (`show --hold`, window.py):
until this key ends it, no key or shortcut leaves the picture or reaches a window
under it, and the mouse moves nothing. So the stop must not depend on a key or
the mouse: it is systemd stopping the unit.

Nothing here imports the drawing code: the RGB app stays light.
"""
import os
import subprocess
import sys
import threading
import time

try:
    import fcntl                  # the lock is Linux's flock
except ImportError:               # not Linux: this file still loads; no screen saver runs there
    fcntl = None

UNIT = 'rgb-screensaver'
DEBOUNCE_S = 1.0           # a second press within this is the same press
START_GUARD_S = 3.0        # after a start, presses this soon do not stop it: a scene can take
                           # 2 s to appear, and an impatient second press would cancel it
COMING_S = 10.0            # a start asked this long ago may still be on its way up (a busy PC): end() stops
                           # it though nothing shows yet. Longer than the deck's wallpaper page waits for
                           # one (wallpaper.START_S), so its Back always reaches the one its key started
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_CLOEXEC = getattr(os, 'O_CLOEXEC', 0)     # Windows has none: Python hands no file on there unless asked


def lock_path():
    return os.path.join(os.environ.get('XDG_RUNTIME_DIR') or '/tmp', UNIT + '.lock')


def hold_lock():
    """Called by the screen saver itself: returns the open lock (keep it for the
    program's life), or None if another one is already showing."""
    fd = os.open(lock_path(), os.O_RDWR | os.O_CREAT | _CLOEXEC, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(fd)
        return None
    return fd


def running():
    """True while a screen saver holds the lock."""
    try:
        fd = os.open(lock_path(), os.O_RDONLY | _CLOEXEC)
    except OSError:
        return False
    try:
        fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        return False
    except OSError:
        return True
    finally:
        os.close(fd)


class Switch:
    """The key's job: press() turns the screen saver on if it is off and off if it
    is on, once per DEBOUNCE_S, off the calling thread; for START_GUARD_S after a
    start a press does nothing. end() stops it outright (the deck's wallpaper page's
    Back key). `on` is its state, read from the lock at most four times a second.
    The calls go to the desktop one at a time: a stop asked while a start is still
    on its way waits for it, and stops what that start made."""

    def __init__(self, run=subprocess.run, is_running=running):
        self.run, self.is_running = run, is_running
        self.last = -DEBOUNCE_S
        self.started = float('-inf')        # when the last start was asked
        self._on, self._checked = False, -1.0
        self._calls = threading.Lock()      # one call to the desktop at a time

    @property
    def on(self):
        now = time.monotonic()
        if now - self._checked >= 0.25:
            self._on, self._checked = self.is_running(), now
        return self._on

    def press(self, now=None):
        """A press of the key: 'start' or 'stop' for what it set going, False for a
        press that did nothing (too soon after the last, or after a start)."""
        now = time.monotonic() if now is None else now
        if now - self.last < DEBOUNCE_S or now - self.started < START_GUARD_S:
            return False
        self.last = now
        stop = self.is_running()
        if not stop:
            self.started = now
        self._go(stop)
        return 'stop' if stop else 'start'

    def end(self, now=None):
        """Stop the screen saver, showing or still on its way up: True when a stop was
        set going. Not held back by a start just made: that wait is for a second press
        of the key that started it, and this is another key's. A press of the key
        right after is the same press (DEBOUNCE_S)."""
        now = time.monotonic() if now is None else now
        coming = now - self.started < COMING_S
        if not (coming or self.is_running()):
            return False
        self.last, self.started = now, float('-inf')
        self._go(True)
        return True

    def _go(self, stop):
        """Set a call going, off the calling thread."""
        threading.Thread(target=self._toggle, args=(stop,), name='screensaver-key', daemon=True).start()

    def _toggle(self, stop):
        with self._calls:                          # behind a call still on its way: a stop then stops what a start made
            if stop:
                self._call('stopping', ['systemctl', '--user', 'stop', UNIT + '.service'])
            else:
                self._call('starting', [
                    'systemd-run', '--user', '--collect', '--quiet', f'--unit={UNIT}',
                    '-p', f'WorkingDirectory={REPO}', '-p', 'Environment=PYTHONUNBUFFERED=1',
                    '--', sys.executable, '-m', 'orchestratorgb.screensaver', 'show', '--hold'])
        self._checked = -1.0                       # look at the lock again at once

    def _call(self, doing, command):
        try:
            done = self.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.PIPE, timeout=15)
            if done.returncode:
                print(f"deck: {doing} the screen saver failed: "
                      f"{done.stderr.decode(errors='replace').strip()}", flush=True)
            else:
                print(f"deck: {doing} the screen saver", flush=True)
        except (OSError, subprocess.SubprocessError) as error:
            print(f"deck: {doing} the screen saver failed: {error}", flush=True)
