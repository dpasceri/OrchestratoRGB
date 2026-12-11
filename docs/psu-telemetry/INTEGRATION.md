# PSU integration

The producer is the **`rgb-app.service` user service**, implemented in
`orchestratorgb/devices/psu.py`. The app holds the hub itself: its keeper asks
the hub for the PSU's volts and amps once a second (`orchestratorgb/engine/keeper.py`),
`orchestratorgb/devices/psu.py` checks every answer, and an atomic file is published about
once per second:

`~/.local/state/rgb-psu/telemetry.json`

It is written only on a PC whose config names the part `icue-link-psu`
(`orchestratorgb/devices/parts.py`).

Reopen the file for every read. For a container, mount its parent directory
read-only; binding a single file can pin the old inode after atomic replacement.
Prefer the HTTP endpoint when useful:

```bash
curl -s http://127.0.0.1:27600/v1/psu
systemctl --user status rgb-app
```

Fields: `status`, `output_watts`, `rails`, `updated_unix`, `hub_serial`,
`psu_enumerated`, `oldest_sample_age_seconds`, `input_watts` and unavailable `reason`.
While the PSU's own sensors are offline ([README](README.md)), unavailable
replies also carry `sensors_offline_since_unix`, when this app first saw it.
`input_watts` remains null. Display output as **PSU DC output watts**. Missing data
is unavailable, not zero; energy integrations should record gaps rather than
integrating stale samples.

```python
import json
import math
import time
from pathlib import Path

TELEMETRY = Path.home() / '.local/state/rgb-psu/telemetry.json'

def read_psu_watts():
    try:
        data = json.loads(TELEMETRY.read_text())
        age = time.time() - float(data['updated_unix'])
        watts = data.get('output_watts')
        if (data.get('status') != 'ok' or not data.get('psu_enumerated')
                or not 0 <= age <= 10
                or type(watts) not in (int, float)
                or not math.isfinite(watts) or watts < 0):
            return None
        return watts
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
```

The HTTP endpoint additionally expires sensor samples against their original age.
It returns null power when its observations are unavailable. No integration
should open another hardware poller, reset USB, rerun a firmware updater, reboot
the host, power-cycle it or change fan settings merely to obtain readings.

The hub's identity (`hub_serial`) is the two ends of the hub's serial, as the app
reads it from the hub it holds. It is not written in the project, so it is null
until the app has taken the hub; PSU channel is 25.
Raw root sensor tables supply fan RPM and temperature in the same listener as the
PSU's readings.
