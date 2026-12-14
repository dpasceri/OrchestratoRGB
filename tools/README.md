# tools/

Programs run by hand beside the app, each saying at its top what it does and how it is run.
In folders of their own:

- `verify/`: the checks a change goes through before it is committed.
- `walk/`: a made-up PC to walk [SETUP.md](../SETUP.md) on, end to end.
- `windows/`: what an agent runs on a PC running Windows, to read and try its parts.
- `synctest/`: the engine's frame loop on fake devices that only note the time, to measure how
  in step the devices are (its top says what it opens).
- `cooler_screen_ember/`, `cooler_screen_beads/`, `cooler_screen_firefly/`: the shaders of the
  tools that draw each theme's pictures for a cooler's round screen.

- `theme_starter/`: the plain theme a PC's own theme is made from (`theme.py new`): a file
  for each part, each one's top its agreement.

Loose here, among others: a PC's own theme made, checked and seen off the hardware
(`theme.py`, and `monitor_shot.mjs`, which draws a theme's copy for the 3D page's monitor through the page's own code), the room as bare points, every light a dot where it is and every screen the line round its picture with what it shows as smaller dots (`dots.py`), the 3D copy as a canvas for designing a theme (`twin.py`), looks
seen off the hardware (`kbview.py`, `gaugeview.py`, `tornadoview.py`, `talkview.py`, `wallview.py`), those picture drawers
(`cooler_screen_*.py`), trials that touch nothing real (`map_trial.py`, `hold_trial.py`), and
`moved.py`, which brings a PC's own tests and notes along when the repository's files move.

A new tool is one file here whose top says what it is and how it is run, as `kbview.py`'s
does, with one short test in `tests/` that it does its one job ([AGENTS.md](../AGENTS.md),
"What goes in the repository, and what stays on the PC").

Read [README.md](../README.md), "The agent sees what it makes", for `twin.py`; each folder
above has its own note.
