"""Install or update the user services, reversibly. Does not restart the hub service or alter hardware setup.
Where the rgb-app service is not active and something still answers at the app's address (an app started by
hand), it says so and stops before anything is written."""
from datetime import datetime
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from orchestratorgb.engine.state import State, STATE_DIR

UNITS = Path.home() / '.config/systemd/user'
APPLICATIONS = Path.home() / '.local/share/applications'
ENTRY = 'rgb-screensaver.desktop'      # the wallpaper's window, known to the desktop by name (the file says why)
SERVICES = ('rgb-app', 'rgb-viewer')   # the app first: the viewer reads its API
HEALTH = 'http://127.0.0.1:27600/health'
BY_HAND = ('An app that was started by hand still runs on this PC: something answers at http://127.0.0.1:27600, and the '
           'rgb-app service is not active. Stop that app first and see that it has stopped (nothing answers there any more); '
           'then run this again. Nothing was installed.')


def systemctl(*args, check=True):
    return subprocess.run(['systemctl', '--user', *args], check=check,
                          capture_output=True, text=True)


def answers():
    """Whether something answers where the app listens, whoever started it."""
    try:
        with urllib.request.urlopen(HEALTH, timeout=1):
            return True
    except urllib.error.HTTPError:          # it answered, if only to refuse
        return True
    except (OSError, ValueError):
        return False


def wait_healthy():
    for attempt in range(30):
        try:
            with urllib.request.urlopen(HEALTH, timeout=1) as response:
                value = json.load(response)
            if value.get('hardware_enabled') and value.get('engine', {}).get('frames', 0) > 0:
                return
        except (OSError, ValueError):
            pass
        time.sleep(0.5)
    raise RuntimeError('New app did not become healthy')


def desktop_entry():
    """Put the wallpaper's desktop entry where the desktop reads the user's own."""
    APPLICATIONS.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / 'deploy' / ENTRY, APPLICATIONS / ENTRY)


def main():
    if '\n' in str(ROOT) or '\r' in str(ROOT):
        raise ValueError('Project path cannot contain a newline')
    before = {}
    for name in SERVICES:
        before[name] = {'active': systemctl('is-active', name, check=False).stdout.strip() == 'active',
                        'enabled': systemctl('is-enabled', name, check=False).stdout.strip() == 'enabled'}
    # An app started by hand that still runs holds the hardware: the service's own app could not start beside it,
    # and wait_healthy() below would take the old app's answer for the new one's. So it is said and nothing is
    # written. Where the service is active, what answers is the service's own app, which is stopped and started
    # below as ever.
    if not before[SERVICES[0]]['active'] and answers():
        raise SystemExit(BY_HAND)
    backup = STATE_DIR / 'backups' / ('services-' + datetime.now().strftime('%Y%m%d-%H%M%S'))
    backup.mkdir(parents=True)
    for name in SERVICES:
        source = UNITS / (name + '.service')
        if source.exists():
            shutil.copy2(source, backup / source.name)
    (backup / 'states.json').write_text(json.dumps(before, indent=2) + '\n')
    if (STATE_DIR / 'settings.json').exists():
        shutil.copy2(STATE_DIR / 'settings.json', backup / 'settings.json')
    try:
        for name in reversed(SERVICES):
            if before[name]['active']:
                systemctl('stop', name)
        State(STATE_DIR / 'settings.json')     # refuse to start on invalid saved settings
        UNITS.mkdir(parents=True, exist_ok=True)
        for name in SERVICES:
            unit = (ROOT / 'deploy' / (name + '.service')).read_text().replace(
                '@PROJECT_ROOT@', str(ROOT).replace('%', '%%'))
            (UNITS / (name + '.service')).write_text(unit)
        systemctl('daemon-reload')
        systemctl('enable', '--now', 'rgb-app')
        # The default listener is local. Custom bindings are checked by systemd status.
        if not (Path.home() / '.config/rgb/environment').exists():
            wait_healthy()
        systemctl('is-active', 'rgb-app')
        systemctl('enable', '--now', 'rgb-viewer')
    except BaseException:
        for name in reversed(SERVICES):
            systemctl('stop', name, check=False)
        for name in SERVICES:
            saved, target = backup / (name + '.service'), UNITS / (name + '.service')
            if saved.exists():
                shutil.copy2(saved, target)
            else:
                target.unlink(missing_ok=True)
        systemctl('daemon-reload', check=False)
        if (backup / 'settings.json').exists():
            shutil.copy2(backup / 'settings.json', STATE_DIR / 'settings.json')
        for name, status in before.items():
            systemctl('enable' if status['enabled'] else 'disable', name, check=False)
            if status['active']:
                systemctl('start', name, check=False)
        raise
    desktop_entry()
    print(f'RGB app active. API: http://127.0.0.1:27600 · fan map: http://127.0.0.1:27602\n'
          f'Service backup: {backup}')


if __name__ == '__main__':
    main()
