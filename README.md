# OrchestratoRGB

One app that runs a PC's lighting and fans, with a live 3D page of the PC and
its desk, and one local JSON API that other programs read and send small
commands to.

It is made to be set up, and changed, by an agent, with the person whose PC
it is answering the agent's questions. We assume future agents are better than the current frontier (Fable 5.2)

https://github.com/user-attachments/assets/d556fe97-ba8f-4d6a-842a-56bc6d3b6618

## How it gets onto a PC

Point an agent at this repository. It starts from [SETUP.md](SETUP.md).

1. It reads what devices it can identify, without touching a device.
2. It asks the person the rest, one question at a time: which case the PC is
   in, which fans are in it and where each one sits, what stands on the desk,
   whether other PCs keep time with this one.
3. It makes the project match that PC, with the project's own tools (below).
   The person says which case the PC is in, and the agent edits the case
   tools to match it: that case's places for a fan, then its drawing, from the
   maker's measurements, with the cases already made as the pattern
   ([docs/ADDING.md](docs/ADDING.md), "A case"). A device, a kind of fan, a
   thing on the desk and a theme's look are done the same way. What the
   project already has for a part of the PC is used as it is.
4. It writes the PC's own two files, its config (which parts it has) and its
   build (where they stand and what they are called), into the PC's own
   folder, and it can take everything off again.

What is true of one PC is kept on that PC and never in this repository
([AGENTS.md](AGENTS.md), "What goes in the repository, and what stays on the
PC").

## The agent sees what it makes

The 3D page is a copy of the PC and its desk, lit as the real lights are
lit. A person looks at it in a browser. An agent looks at it the same way:

- **It looks.** `python3 tools/verify/page.py shoot` loads the page as a
  person would, presses each of its tabs and gives back a picture of each,
  and says whether each one drew.
- **It paints.** `python3 tools/twin.py map` says where every light is, as
  the code has it at that moment. `python3 tools/twin.py look` shows any
  lights the agent likes on the drawn PC (one fan red, a theme at its twelfth
  second) and gives back pictures of it from each view. No real light
  changes for it.

Both draw in Chromium, driven by playwright-core under node: `python3 -m
orchestratorgb.pc.pictures install` puts the two in a folder of the project's own on the
PC.

So an agent can design a theme or change one, look at what it made and
change it again, before the person sees anything. Then the theme plays on the
real PC, the person says what they see, and the agent goes round again.
[AGENTS.md](AGENTS.md), "The lights and the engine", has the rule this comes
from: whoever designs a theme is shown the whole render first.

## What a person makes of it

The project fixes none of this:

- **Themes** are files in the project. Three are there. A person's agent
  changes them, or writes as many more as the person wants
  ([docs/ADDING.md](docs/ADDING.md), "A theme").
- **The remote** is wherever the person wants it. Picking a theme, setting
  the brightness and setting the fans' speed is one call to the local API
  (below). The remote that is already made is a Stream Deck's keys and
  dials; a key, a page or a button in a home automation system makes the
  same call.
- **The parts** are whatever the PC has. One that is not made yet is made the
  way the others were ([docs/ADDING.md](docs/ADDING.md)).

## The tools

The project is the tools an agent does that with:

- **The engine and its API.** One program lights every part and sets the
  fans' speeds, and answers on a local port. It takes lights and cooling
  only: it never reads or sets a key, a button or a macro.
- **A driver for each device.** One file that finds a device, lights it and
  hands it back (`orchestratorgb/devices/<device>.py`; the Stream Deck's in `orchestratorgb/devices/deck/`).
- **The map.** Where each fan and each light sits in the case, made fan by
  fan with test lights to tell them apart, by clicks on a page
  (`http://127.0.0.1:27602/map`) or by typed commands
  (`python3 -m orchestratorgb.map.machine`).
- **The 3D page and its drawings.** A case, a part or a thing on a desk is
  one file of geometry in millimetres (`orchestratorgb/page/case-<thing>.js`), lit from
  the stream the real lights are lit from. A new one is written beside the
  nearest one already made.
- **Themes.** A theme's look for a mapped PC gives every light its colour
  from the show's time and the light's place in that PC's map
  (`orchestratorgb/themes/<theme>/look.py`).
- **The build.** One PC's composition as data, every value checked
  (`python3 -m orchestratorgb.pc.build`).
- **The checks.** Every test in a sandbox that cannot reach the real PC, old
  against new byte for byte, the whole app on made-up devices, and the 3D
  page drawn and compared (`tools/verify/`): an agent's change is proven
  before it runs on a person's hardware.

What has been made with them so far, each driver, kind of fan, case, drawing
and theme with its file, what it was learned or drawn from and how sure it
is, is in [docs/PARTS.md](docs/PARTS.md); `python3 -m orchestratorgb.modules` lists
it as the code has it. It ships with the project. An agent uses what a PC
has and takes the rest as patterns.

## The API

**Running:** `http://127.0.0.1:27600` · **Service:** `rgb-app.service` (user)

| Endpoint | Purpose |
| --- | --- |
| `GET /v1/devices` | Device IDs, capabilities, settings and readings |
| `GET /v1/fans` | Case, PSU and GPU fan readings; capabilities identify writable fans |
| `GET /v1/state` | All desired state and current observations |
| `GET /v1/psu` | Validated PSU DC output watts |
| `GET /v1/sensors` | CPU/GPU/RAM/storage temperatures, GPU fan RPM and other kernel sensors |
| `PUT /v1/fans` or `/v1/fans/fan-1` | All case fans or one fan: duty percent; there are no fan curves, and a profile is refused |
| `PUT /v1/lighting/keyboard` | Scene, off, solid color or individual LED colors (also `mouse`, `deck-keys`, ...) |
| `PUT /v1/controls` | Scene, main brightness and global case-fan duty |
| `GET /v1/own` | On a PC whose iCUE LINK hubs the app drives itself (the part `hubs`): what is on them, what they show and what their fans go by |
| `GET /openapi.json` | Machine-readable API contract |

```bash
curl -s http://127.0.0.1:27600/v1/psu
systemctl --user status rgb-app
journalctl --user -u rgb-app -f
```

[Every page, with what it is for](docs/README.md) ·
[API and examples](docs/API.md) · [Hardware constraints](docs/HARDWARE.md) ·
[Viewer API](docs/VIEWER_API.md) · [Engine internals](docs/ENGINE.md) ·
[PSU consumer compatibility](docs/psu-telemetry/INTEGRATION.md) ·
[Time Warp findings](docs/TIMEWARP.md) ·
[More than one machine, and anyone's PC](docs/MULTI_MACHINE.md) ·
[The modules it has](docs/PARTS.md) ·
[The viewer's pages and the screen saver](docs/VIEWER.md) ·
[On Windows](docs/WINDOWS.md) ·
[Rules for anyone changing this project](AGENTS.md) ·
[Thanks and licence](THANKS.md)

## Install or run

A PC that has never run the project starts from [SETUP.md](SETUP.md).

On a PC that is already set up, `bash deploy/install.sh` installs or updates the
two user services, `rgb-app` and the `rgb-viewer` fan map. It saves the previous unit
files, their enabled/running states and the settings under `~/.local/state/rgb/backups/`,
and puts them back if the new app does not come up. The fans' hub, the mouse and
the mouse pad are taken by the app itself, and none of them while a hub service runs
or is set to start; a hub service that is still installed is neither started nor
stopped. While the app lights the mouse, its DPI and sniper buttons rest
([docs/HARDWARE.md](docs/HARDWARE.md), "The mouse, lit by the app itself"). Python 3.11+ and Pillow 10–12 are required.

For development, `python3 -m orchestratorgb --no-hardware --port 27601` starts an isolated
API with temporary settings and unavailable hardware. It never opens devices.
Use `--state-dir /some/directory` to retain development settings. Stop with Ctrl-C.
It lists the lights of the parts the `config.json` in its folder names
(`orchestratorgb/devices/parts.py`): with temporary settings there is no such file and no light.
For a packaged installation, `pip install .` supplies the `rgb-app` command.

The source service uses the project's actual path; the folder can move if you
rerun the installer. Settings live outside the code in
`~/.local/state/rgb/settings.json`, and the old PSU JSON remains at
`~/.local/state/rgb-psu/telemetry.json`.

Tests: `python3 tools/verify/check.py` (above). Before changing a scene, a
look or anything the app draws or sends, `python3 tools/verify/regress.py` proves
what was meant to stay the same did (HEAD against the working tree, every surface it
has: `--list` says what each holds).
The `orchestratorgb/` package contains the engine, adapters and API; `deploy/` contains
service installation and the optional boot-time HID permission setup.

## Thanks and licence

This project is built on other people's open work, above all OpenLinkHub and
three.js. [THANKS.md](THANKS.md) names them and what each gave. Its own work
is Copyright (C) 2026 Buffalo Semi Group, LLC. It is free
software under the GNU General Public License, version 3 or later
([LICENSE](LICENSE)), and comes with no warranty. It is not a product of Corsair or
of any other company whose hardware it drives.
