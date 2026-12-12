# orchestratorgb/devices/

A file for each device the app lights, sets or reads: `linkhub.py` for an iCUE LINK hub,
`plug_fans.py` for fans chained on a plug of the board's light chip, `galleon.py` for the
keyboard, `mm700.py` for the mousepad, `ram.py` for the memory sticks, and so on; some are
for a PC running Windows (`boardlight.py`, `cardlights.py`). Beside them,
`parts.py` is the shelf of every part the app can drive and the lights each brings, and
`known.py` every device the project knows by name, `added` or `not yet`
(`python3 -m orchestratorgb.devices.known`). The Stream Deck is in `deck/`.

A new device: `mm700.py` is the file to copy (it has every guard; `st100.py` is the
smallest), by [docs/ADDING.md](../../docs/ADDING.md), "A device on the list as `not yet`". A
new kind of fan, cooler or pump on a hub is an entry in `KINDS` in `linkhub.py` and its rings
in `orchestratorgb/map/kinds.py` (the same page, "Where each kind of thing goes").

Read [docs/HARDWARE.md](../../docs/HARDWARE.md) for each device's limits, and
[docs/PARTS.md](../../docs/PARTS.md), "Device drivers", for what each file drives and how
sure it is.
