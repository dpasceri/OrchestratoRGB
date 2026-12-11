"""The processor's model and temperature, for the case viewer.

The model name from /proc/cpuinfo and the k10temp driver's control
temperature (Tctl) from hwmon, to the whole degree, so the stream sends only a
change. Read-only; no device is opened."""
from fnmatch import fnmatchcase
import os
from pathlib import Path

from .sysfs import names as listing, read_text

CPUINFO, HWMON = Path('/proc/cpuinfo'), Path('/sys/class/hwmon')


def read_cpu(cpuinfo=CPUINFO, hwmon=HWMON):
    """{'model': name or None, 'temperature_c': whole degrees or None}."""
    model = temperature = None
    try:
        model = next((line.split(':', 1)[1].strip() for line in read_text(cpuinfo).splitlines()
                      if line.startswith('model name')), None)
    except OSError:
        pass
    base = os.fspath(Path(hwmon))
    for name in _glob(base, 'hwmon*'):           # sorted(Path(hwmon).glob('hwmon*'))
        directory = f'{base}/{name}'
        try:
            if read_text(f'{directory}/name').strip() != 'k10temp':
                continue
        except OSError:
            continue
        for sensor in _glob(directory, 'temp*_input'):
            try:
                if read_text(f"{directory}/{sensor.replace('_input', '_label')}").strip() == 'Tctl':
                    temperature = round(int(read_text(f'{directory}/{sensor}').strip()) / 1000)
            except (OSError, ValueError):
                pass
        break
    return {'model': model, 'temperature_c': temperature}


def _glob(directory, pattern):
    """The names Path(directory).glob(pattern) gives for a one-level pattern, in
    sorted order; none when the directory cannot be listed."""
    try:
        return [name for name in listing(directory) if fnmatchcase(name, pattern)]
    except OSError:
        return []
