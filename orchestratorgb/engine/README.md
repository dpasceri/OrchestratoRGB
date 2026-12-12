# orchestratorgb/engine/

The app itself, started by `python3 -m orchestratorgb`. `app.py` runs the API and a worker for each
part the PC's config names; `api.py` and `schema.py` are the HTTP API, and `state.py` the
settings it keeps; `engine.py` draws every frame and hands it to the devices' workers;
`keeper.py` lights the devices on this PC's own map, however each is plugged in, and holds
the iCUE LINK hubs, with `stage.py` between it and the engine; it also runs by itself where
the app cannot ([docs/windows/keeper.md](../../docs/windows/keeper.md)).
The rest serve those: Time Warp (`timewarp.py`, `fanhold.py`, `warp_match.py`), readings
(`telemetry.py`, `sync_probe.py`), a PC on its own playing its own settings (`ownshow.py`),
and the pictures' nearest-neighbour stretch (`stretch.py`).

Nothing is added here one at a time. A new device gets its worker here (`engine.Peripheral`)
as one step of adding it
([docs/ADDING.md](../../docs/ADDING.md), "Where each kind of thing goes");
a new scene goes in `orchestratorgb/themes/anims.py`.

Read [docs/ENGINE.md](../../docs/ENGINE.md) before changing anything here,
[docs/API.md](../../docs/API.md) for the API, and [docs/HARDWARE.md](../../docs/HARDWARE.md),
"Ownership and timing", for which device is held by whom.
