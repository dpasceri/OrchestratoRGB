# tools/walk/

A made-up PC to walk [SETUP.md](../../SETUP.md) on, end to end, with nothing of the real PC
touched. `pc.py` is the way in (`--make`, then one prefix before every command), `madeup.py`
is the PC itself, `inside.py` and `site/` are what every program of a walk sees of it, and
`standins.py` with `bin/` stands in for the system's own commands.

What the made-up PC can be given is `MAKES` in `pc.py`, each a choice `madeup.make` takes. A
stand-in for one more command is a small file in `bin/`, as `bin/udevadm` is, and its
function in `standins.py`.

Read [docs/WALK.md](../../docs/WALK.md) before a walk: what the agent under trial is told, who
plays the person, and what a walk does not prove.
