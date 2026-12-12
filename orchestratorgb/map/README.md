# orchestratorgb/map/

Where the lights are. `kinds.py` is what is the same for everyone: a kind of fan or cooler as
its rings of lights, a kind of case as its places for a fan. `machine.py` keeps one machine's
own map, a file in that machine's folder and never in git
(`python3 -m orchestratorgb.map.machine show`).
`linkmap.py` is the twelve-fan stage the kept themes were written for (the part
`twelve-fans`), `lighting_layout.py` what every light is for the pages that draw the PC, and
`fan_speeds.py` how fast a fan turns at a percent.

A kind of fan, cooler or pump on a hub is an entry in `KINDS` and `OF_HUB` in `kinds.py`, with
`qx` as the one to copy (a fan on a plug of the board's light chip is a plain fan of its size,
`PLAIN` there); a case is an entry in `CASES` and `ABOUT` there, and a drawing
([docs/ADDING.md](../../docs/ADDING.md), "Where each kind of thing goes" and "A case").

Read [docs/MULTI_MACHINE.md](../../docs/MULTI_MACHINE.md),
"The map" and "The map, as it is built", and [SETUP.md](../../SETUP.md), step 6, for mapping
a PC's devices.
