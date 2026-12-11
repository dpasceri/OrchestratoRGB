# tools/windows/

What an agent runs on a PC running Windows: tools that read and try that PC's hubs, graphics
card, cooler screen and USB; tools that measure the app's own themes and the beat on its hubs
(`frame_test.py`, `beat_test.py`); and PowerShell scripts for the beat's door in the firewall
(`allow-beat.ps1`, `forbid-beat.ps1`) and for what iCUE leaves behind
(`remove-icue-leftovers.ps1`). Each says at its top how it is run.

A new tool is one file here whose top says how it is run, what it touches and which page
under `docs/windows/` it serves, as the top of `card_lights_try.py` does.

Before running any of them, read [docs/WINDOWS.md](../../docs/WINDOWS.md), "Rules on this PC",
and the page under `docs/windows/` for the part in hand.
