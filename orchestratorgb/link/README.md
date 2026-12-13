# orchestratorgb/link/

PCs that keep time together, a master and its slaves: how a PC is used (`role.py`,
`python3 -m orchestratorgb.link.role`), pairing by the master's PIN (`pair.py`, with `private.py`
keeping the key where only its owner can read it), the beat's show time and messages
(`beat.py`) and its sealed line (`beatlink.py`), the master's settings sent to each slave
(`leading.py`), the plain picture a slave shows from the beat (`follow.py`), and the mapper's
orders to a slave (`map_order.py`).

Nothing is added here one at a time. What may travel between PCs is ruled in
[docs/MULTI_MACHINE.md](../../docs/MULTI_MACHINE.md), "What may cross the network".

Read that page before changing anything here (above all "The beat, as it is built" and "The
map over the line"), and [AGENTS.md](../../AGENTS.md), "What holds for every change", for the rules of the line itself.
