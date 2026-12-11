# orchestratorgb/pc/

What is one PC's own, and what can be read of a PC without touching a device. `config.py`
reads its `config.json` (which parts it has), `build.py` its `build.json` (what its page
draws besides them, where they all stand and what they are called; `sample-build.json`
stands where there is none), and `notes.py` names the folder its notes are kept in.
`found.py` says which parts are on the PC (`python3 -m orchestratorgb.pc.found`), `pictures.py` whether the picture tools'
two programs are there, and `usb_ports.py`, `pci_cards.py`, `cpu_sensor.py`,
`display_link.py` and `sysfs.py` are readings for the viewer and the sensors.

No PC's own file comes here
([AGENTS.md](../../AGENTS.md), "What goes in the repository, and what stays on the PC").
A new USB part is found by its entry in `USB` in `found.py`, and a new place in a build is a
name in `build.py` with its value in `sample-build.json`
([docs/ADDING.md](../../docs/ADDING.md), "Where each kind of thing goes" and "A drawing of a part").

Read [SETUP.md](../../SETUP.md), steps 3 and 7, for the config and the build, and
[docs/MULTI_MACHINE.md](../../docs/MULTI_MACHINE.md), "For anyone's PC".
