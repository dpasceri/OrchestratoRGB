# deploy/

What puts the app on a Linux PC. `install.sh` (which runs `install.py`) installs or updates
the user services from `rgb-app.service` and `rgb-viewer.service`, and the screen saver's
desktop entry, `rgb-screensaver.desktop`; if the new app does not come up, it puts back the
services and settings it found, which it keeps under `~/.local/state/rgb/backups/`. What a
person runs with `sudo`: the rule that lets the app's user open its devices
(`install-hardware.sh` puts `99-rgb-app.rules` in place, the hub's control interface among
them), the two small helpers that each do one thing for the app, with their installers
(`cardfans/` with `install-cardfans.sh`, `numpad/` with `install-numpad.sh`), and
`remove-hub-service.sh`.
`host/gpu-fans-always-on.service` is a system unit apart from the app: at boot it switches
an AMD card's zero-RPM mode off, so its fans keep turning at rest.

A new device gets one line for its node in `99-rgb-app.rules`, the mousepad's line as the
pattern ([docs/ADDING.md](../docs/ADDING.md), "A device on the list as `not yet`", step 7,
which also says who installs it).

Read [SETUP.md](../SETUP.md), steps 4 and 5, which run `install-hardware.sh` and
`install.sh`, and
[docs/HARDWARE.md](../docs/HARDWARE.md), "Host provisioning and boot access".
