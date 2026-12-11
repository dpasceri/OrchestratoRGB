"""The deck's second row of keys: shortcuts that open apps on the desktop.

Which apps, and whether any, is this PC's own: its config's launchers (config.py), which
the deck's controls read when they are made (controls.Controls.launchers). Nothing here
names a program.

Each app is started as its own transient systemd user unit, so it gets the
desktop session's environment (Wayland display, session bus) and lives in
its own cgroup: restarting this service never takes an open terminal or
chat window down with it. ExitType=cgroup keeps the unit alive as long as
the app runs; --collect cleans it up after.
"""
import subprocess
import threading
import time

KEYS = (3, 4, 5)           # the launcher keys: left to right on the second row from the top
# shown on a key until its animated picture is ready (or if it failed to build): one for
# each picture a launcher key can wear (key_icons.NAMES)
KEY_COLORS = {'claude': (217, 119, 87), 'chatgpt': (16, 163, 127), 'terminal': (40, 220, 90)}
DEBOUNCE_S = 1.0           # a second press within this is the same press


def launch_keys(launchers):
    """{deck key: (picture, what it opens)} of a config's launchers (config.check: one for
    each of KEYS, None an empty key)."""
    return {key: launcher for key, launcher in zip(KEYS, launchers) if launcher is not None}


class Shortcuts:
    def __init__(self, run=subprocess.run):
        self.run = run
        self.last = {}
        self.launchers = {}     # deck key -> (picture, what it opens): the controls hand them over

    def press(self, key, now=None):
        """Open the key's app (once per DEBOUNCE_S), off the calling thread."""
        if key not in self.launchers:
            return False
        now = time.monotonic() if now is None else now
        if now - self.last.get(key, -DEBOUNCE_S) < DEBOUNCE_S:
            return False
        self.last[key] = now
        name, command = self.launchers[key]
        threading.Thread(target=self._launch, args=(name, command), name=f"open-{name}",
                         daemon=True).start()
        return True

    def _launch(self, name, command):
        try:
            done = self.run(['systemd-run', '--user', '--collect', '--quiet', '-p', 'ExitType=cgroup',
                             '--', *command], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.PIPE, timeout=15)
            if done.returncode:
                print(f"deck: opening {name} failed: {done.stderr.decode(errors='replace').strip()}",
                      flush=True)
            else:
                print(f"deck: opened {name}", flush=True)
        except (OSError, subprocess.SubprocessError) as error:
            print(f"deck: opening {name} failed: {error}", flush=True)


def paint_shortcut_keys(keys, launchers):
    """Fallback colors for the shortcut keys (their pictures cover them once ready)."""
    for k, (name, _) in launchers.items():
        keys[k] = KEY_COLORS[name]
