"""The monitor's sleep switch, for the deck's key.

Off is the desktop's own power saving, the same thing it does by itself after
ten idle minutes: the monitor gets no picture and goes to sleep, its panel dark.
That is the rest an OLED's pixels get: one that is not lit does not wear.

On asks the desktop to light the screens again. What was seen on one PC, with an LG
monitor:
- After the key's off the monitor stays on its socket for a while (still there
  30 s later), and through that time the key's on brings the picture back.
- Mouse and keyboard do not: the desktop's power mode stayed "off" through half
  a minute of input. Only this key (or anything else that sets the mode) undoes
  the key's off.
- Left long enough the LG falls fully asleep: it drops off its socket and its
  control channel goes dead with it. Then nothing the PC sends reaches it (the
  power mode off and on, a re-read of the screens, DDC on both of its buses), and
  the desktop's power mode goes back to "on" by itself.

So the monitor is lit when it is on a socket AND the power mode is on. A press
asks the desktop for the mode (one short command); the key's picture goes by
the socket and by what this switch last sent, which costs nothing to read.
"""
import glob
import re
import subprocess
import threading
import time

DEBOUNCE_S = 1.0           # a second press within this is the same press
REST_AFTER_S = 30 * 60     # the screen saver on a lit monitor this long: the monitor goes to sleep
ON, OFF = 0, 3             # org.gnome.Mutter.DisplayConfig PowerSaveMode
_BUS = ['gdbus', 'call', '--session', '--dest', 'org.gnome.Mutter.DisplayConfig',
        '--object-path', '/org/gnome/Mutter/DisplayConfig', '--method']
_PROPERTY = ['org.gnome.Mutter.DisplayConfig', 'PowerSaveMode']


def connected():
    """True while a monitor sits on a socket (one fully asleep has dropped off)."""
    for status in glob.glob('/sys/class/drm/card*-*/status'):
        try:
            with open(status) as text:
                if text.read().strip() == 'connected':
                    return True
        except OSError:
            pass
    return False


class MonitorSwitch:
    """The key's job: press() puts a lit monitor to sleep and asks for a dark one
    back, once per DEBOUNCE_S, off the calling thread. `on` is whether the monitor
    is lit as far as the key can tell for free, read at most twice a second."""

    def __init__(self, run=subprocess.run, is_connected=connected):
        self.run, self.is_connected = run, is_connected
        self.last = -DEBOUNCE_S
        self._dark = False               # this switch sent "off" and nothing has undone it
        self._on, self._checked = True, -1.0

    @property
    def on(self):
        now = time.monotonic()
        if now - self._checked >= 0.5:
            there = self.is_connected()
            if not there:
                self._dark = False       # fully asleep: the desktop's mode is "on" again by itself
            self._on, self._checked = there and not self._dark, now
        return self._on

    def press(self, now=None):
        now = time.monotonic() if now is None else now
        if now - self.last < DEBOUNCE_S:
            return False
        self.last = now
        threading.Thread(target=self._toggle, name='monitor-key', daemon=True).start()
        return True

    def _call(self, *words):
        return self.run(_BUS + list(words), stdin=subprocess.DEVNULL, capture_output=True, timeout=10)

    def mode(self):
        """The desktop's power mode for the screens (0 on, 3 off), or None if it will not say."""
        try:
            done = self._call('org.freedesktop.DBus.Properties.Get', *_PROPERTY)
        except (OSError, subprocess.SubprocessError):
            return None
        found = re.search(rb'<(?:int32 )?(-?\d+)>', done.stdout or b'')
        return int(found.group(1)) if found and not done.returncode else None

    def sleep(self, why=''):
        """Put a lit monitor to sleep (and leave a dark one alone): the key's off, for
        callers that never mean "on". Returns whether it sent the off."""
        return self._toggle(only_off=True, why=why)

    def _toggle(self, only_off=False, why=''):
        mode = self.mode()
        lit = self.is_connected() and (mode == ON if mode is not None else not self._dark)
        if only_off and not lit:
            return False
        want = OFF if lit else ON
        try:
            done = self._call('org.freedesktop.DBus.Properties.Set', *_PROPERTY, f'<int32 {want}>')
        except (OSError, subprocess.SubprocessError) as error:
            print(f"deck: switching the monitor failed: {error}", flush=True)
            return False
        if done.returncode:
            print(f"deck: switching the monitor failed: "
                  f"{(done.stderr or b'').decode(errors='replace').strip()}", flush=True)
            return False
        print(f"deck: monitor {'to sleep' if want == OFF else 'asked back on'}{why}", flush=True)
        self._dark, self._checked = want == OFF, -1.0
        return True


class ScreenRest(threading.Thread):
    """Presses the monitor's key for the owner: when the screen saver has shown on a
    lit monitor for REST_AFTER_S without a break, the monitor is put to sleep. The
    screen saver itself is left running, as a press of the key would leave it. The
    count starts again whenever the screen saver or the monitor has been off.

    The desktop's own idle timer is not touched: with nobody at the keyboard it
    still sleeps the monitor first, after its ten minutes."""

    def __init__(self, screensaver, monitor, stop, after=REST_AFTER_S):
        super().__init__(name='screen-rest', daemon=True)
        self.screensaver, self.monitor, self.stopping, self.after = screensaver, monitor, stop, after
        self.since = None                # when the screen saver began showing on a lit monitor

    def tick(self, now):
        """One look. Returns True when it put the monitor to sleep."""
        if not (self.screensaver.on and self.monitor.on):
            self.since = None
            return False
        if self.since is None:
            self.since = now
        if now - self.since < self.after:
            return False
        self.since = None
        minutes = round(self.after / 60)
        return self.monitor.sleep(f" after {minutes} minutes of screen saver")

    def run(self):
        while not self.stopping.is_set():
            try:
                self.tick(time.monotonic())
            except Exception as error:           # never let a bad read end the watch
                print(f"screen rest: {error!r}", flush=True)
            time.sleep(2.0)
