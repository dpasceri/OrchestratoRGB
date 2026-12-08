# HX1500i SHIFT telemetry

Start with [INTEGRATION.md](INTEGRATION.md) for consumers, or [the API guide](../API.md).

Firmware **4.1.656** on the PSU's integrated LINK hub does **not** prevent the
PSU's internal telemetry disconnect (below). 4.1.656 is Corsair's newest hub
firmware as of 2026-11-01.

The app validates both protocol error and command status, rail types, units and
sample age. Each sensor entry is a type byte, a status byte (0 = valid) and a
u16 reading. Voltage is in millivolts; main current sensor types 3–5 are in
centiamps. Extra OCP subrails are excluded from the main 12 V total. Root hub
voltage is never substituted for PSU power.

## The recurring sensor dropout

The PSU's own sensors stop answering its built-in hub and stay silent until the
PSU's main power goes away. Seen four times on one unit, each while a second
program, the hub service (OpenLinkHub), held the hub, after 7, 13 and at most 22
healthy days; twice, neither that program nor the kernel logged an error or a USB
removal when it began.

What it looks like: the hub inside the PSU keeps answering and the case fans
keep working, but everything that comes from the PSU's own side goes at once.
The voltage table flags all three rails with status 1 and reading 0, the current
table is empty, and channel 25's fan speed and temperature entries in the hub's
root tables turn non-OK. Once the PSU's replies turned into status 6
(`InvalidDeviceAddress`) after 30 seconds; another time they had not after nine
hours. The app reports
`The PSU's own sensors stopped answering its built-in hub` and
`sensors_offline_since_unix`.

The hub's own log from one episode recorded the moment:
`Device 25 "Set Duty Cycle", -15` and then `Disconnected device 25`. -15 is the
hub's "device did not answer"; fans get it now and then and recover, the PSU
does not. So the PSU's internal controller stops answering the hub and stays
silent until its main power goes away. Nothing on the host side has reset it.

Ruled out:

- **The fans' frame rate.** An episode came at 36 fps as well as at 95.
- **fwupd.** Its Corsair plugin claims five other Corsair product ids, not
  `1b1c:0c3f`, and `fwupdmgr get-devices` does not list the hub.
- **A load surge or anything at the desk.** One came with the machine at 5% CPU
  in the ten minutes around it, and the user journal had no app, deck or fan event
  in the 36 minutes before it. It came on its own.

What reaches the PSU: whoever holds the hub reads its voltage and current files
once a second (the app's keeper asks the same two places at the same pace as the
hub service did: `linkhub.SUPPLY_PLACES`), and the hub service's fan-speed packet
always carried channel 25 (the `HX1500i` profile: 0% below 50 °C), sent whenever any
channel's speed changed. The app's keeper never names channel 25 in a speed write.
Whether either triggers the dropout is not known.

Firmware: 4.1.656 is the hub's newest (above), and the PSU part behind it has no
update path at all (iCUE's `link_hx1500i` manifest lists no firmware update
connection). A firmware fix for the PSU side can only come from Corsair.

Recovery without a shutdown: the hub is self-powered (USB `bmAttributes` 0xc0), so
cutting USB power cannot restart it. During a dropout, `tools/psu_hub_reboot.py`
sent Bragi DeviceControl/RebootDevice (`1c 01`, from iCUE 5.49.34) to the hub; the
hub refused it (reply `00 0f 1c 00`, byte 1 = 15) and stayed up. Only a firmware
update restarts the hub chip, and the hub's own log (below) shows the hub is not
the stuck part, so a reflash is not expected to help.

The hub's log during a dropout holds only its last 4 KB: every few seconds to
minutes, on the hub's own 1 s tick, `Device 25 "Set Duty Cycle", -15` and 200 ms
later `-11`. The hub is healthy and keeps trying to set the PSU's fan; the PSU's
controller never answers. When the hub service stopped, the hub could not take over
its own cooling: `Command SELF_OPERATION failed, reason -33 (FAILED_TO_START_DEVICES)`
after `cooling configuration failed, reason -65`. The fans kept spinning and the
host took them back a minute later, but while the PSU was silent the hub had no
working fallback when the program that held it stopped. Whether the same holds
when the app stops nobody has tried.

A plain restart cleared it twice and once did not; why a restart sometimes reaches
the PSU's controller is not known. A sleep (S3, `deep`) turns the main outputs off
like a shutdown does; whether it clears the dropout is untested.

No firmware update or USB reset belongs in normal API operation.
