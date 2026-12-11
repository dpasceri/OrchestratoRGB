# Windows: the baseline, with iCUE running

How iCUE is measured while it still runs, for step 1 of
[WINDOWS.md](../WINDOWS.md), and what is known of iCUE from doing it. What
is listed was seen with iCUE 5.52.93.

## iCUE at its best

iCUE as the PC runs it, its window closed, nobody at the PC, five minutes:
**this is what ours is compared with.** One table holds, for all of iCUE's
programs together, the processor and the memory, and how many programs and
services it is; for each hub, the colour updates a second, the usual time
between two and the longest, and how far apart the two hubs' frames are;
and every fan's speed at rest, the pump's, and the coolant's temperature.

How each is got:

- Processor and memory: measured with `tools/windows/program-load.ps1`, one
  reading a second (part 2).
- Everything about the hubs: heard with `tools/windows/hub_listen.py`,
  which listens to what the hubs answer iCUE and sends nothing (parts 3 and
  4). A colour update is counted as the hub's reply to the first packet of
  a frame. The speeds and the coolant are the middle of the tables each hub
  gives in the five minutes.
- Not in it: the processor's own temperature. iCUE does not write it
  anywhere this could be read.

## About this page

Each line says how it was got: **seen** (a command's answer, given with the
command), **measured**, **read** (in one of iCUE's own files, not seen in its
window), **heard** (in the hubs' own replies to iCUE, listened to and never
answered) or **told**. While the baseline is taken iCUE is never quit,
stopped or changed, and nothing is sent to either hub.

## 1. What is here

### Every Corsair device Windows sees

Seen: `Get-PnpDevice -PresentOnly | Where-Object InstanceId -match 'VID_1B1C'`,
and for where each one hangs, `Get-PnpDeviceProperty` with
`DEVPKEY_Device_Parent`, `DEVPKEY_Device_LocationInfo` and
`DEVPKEY_Device_BusReportedDeviceDesc`.

What each device the project knows calls itself there:

| USB id | What it calls itself |
| --- | --- |
| `1b1c:0c3f` | iCUE LINK System Hub (revision 0100) |
| `1b1c:0c4e` | CORSAIR iCUE LINK AIO LCD Screen Module (revision 0200): a cooler's screen |
| `1b1c:2b19` | "CORSAIR K100 MAX RGB MX KB": a USB hub, the GALLEON 100 SD keyboard's own |
| `1b1c:2b0c` | CORSAIR GALLEON 100 SD Mechanical Gaming Keyboard |
| `1b1c:2b18` | "K100 MK2": the keyboard's Stream Deck |
| `1b1c:1bc9` | CORSAIR MM700 RGB Gaming Mousepad |
| `1b1c:1b5c` | CORSAIR NIGHTSWORD RGB Gaming Mouse |

Two more that are not USB devices but drivers iCUE installed: "Corsair Bus"
and "Corsair composite virtual input device".

- Two hubs can have the same id, `1b1c:0c3f`. They have different serial
  numbers, and are told apart by them. Only a serial's short form is written
  in the repository, never the whole.
- The MM700 mouse pad has a USB hub of its own (`05e3:0610`), with the pad on
  its port 1.

### What iCUE lists on each hub

Read in `%APPDATA%\Corsair\CUE5\config.cuecfg`, under `Devices`, `LINK System
Hub`. Not seen in iCUE's window. The file lists what is on a hub, not which
of the hub's two ports or which place in the chain each thing has. The
channels are in "Channel by channel" below, from the hubs themselves.

- **A pump**: iCUE's file names it outright (`DetectedLinkPumpsSnsVector`),
  keeps a "Coolant Temp" sensor for it (`sensors\UserProps`), and its
  catalogue calls `0c4e` a "pump-display". A power supply with a hub built
  in shows up through that hub.
- The file remembers hubs and power supplies iCUE once saw, also when
  Windows sees them no more.
- iCUE's file has no entry for the GALLEON keyboard or its Stream Deck, and
  iCUE's catalogue of devices (`%LOCALAPPDATA%\Corsair\CUE5\cache\devices.json`,
  382 entries) does not name `2b0c`, `2b18` or `2b19` by USB id. Whether
  iCUE runs that keyboard at all is not known.

### Channel by channel

Heard with [tools/windows/hub_listen.py](../../tools/windows/hub_listen.py)
(part 3 says how it listens). Each hub hands iCUE a table of speeds and a
table of temperatures, one place a channel.

- A power supply behind a hub answers on channel 25, with its fan's speed
  and its temperature (seen on two hubs).
- A cooler's pump and its lights are one device on one channel (read in the
  source of the program [THANKS.md](../../THANKS.md) names for the hub),
  with the coolant's temperature.
- A QX fan gives a temperature of its own; the RX and LX fans give none.
- A hub with twelve fans was seen with them on channels 1 to 6 and 13 to 18,
  so a hub's two ports look to be channels 1 to 12 and 13 to 24. Not seen on
  the hubs themselves.
- Every hub also gives a temperature for channel 0. What it measures is not
  known.

### iCUE itself

Seen (the registry's list of installed programs, and iCUE's log, which says
`iCUE version: 5.52.93`):

- **Corsair iCUE5 Software 5.52.93**, in `C:\Program Files\Corsair\Corsair
  iCUE5 Software`. Its own uninstaller is `icue-uninstaller.exe`.
- Installed beside it: Corsair iCUE Audio Drivers 2.4.2.18 and Corsair iCUE
  VHID Drivers 3.0.88.9 (each listed twice, once as a package and once as
  its installer).
- "Corsair Web Hub App" 1.0 is a web page pinned through Chrome, not a part
  of iCUE.
- iCUE starts with Windows: `iCUE Launcher.exe --autorun`, from
  `HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Run`. No scheduled task.
- Its own log is in `%LOCALAPPDATA%\Corsair\Logs\CUE5`.

Its programs, services and drivers (seen: `Get-CimInstance` of
`Win32_Process`, `Win32_Service`, `Win32_SystemDriver`, matched on "corsair",
"icue" and the folder):

| Name | What | How it starts |
| --- | --- | --- |
| `iCUE.exe` | the program; with its window closed it sits in the tray | with Windows, by the launcher |
| `QmlRenderer.exe` | a helper iCUE starts to draw pictures | by iCUE |
| `crashpad_handler.exe` | iCUE's crash reporter | |
| `CorsairCpuIdService` | service, reads the PC's sensors | on demand |
| `iCUEUpdateService` | service, updates | on demand |
| `CorsairGamingAudioConfig` | service, in `C:\WINDOWS\System32` | **with Windows** |
| `CorsairDeviceListerService` | service | on demand |
| `CorsairVBusDriver`, `CorsairVHidDriver` | drivers: the "Corsair Bus" and the made-up input device | |
| `CorsairGamingAudioService` | driver | |

Its files: `C:\Program Files\Corsair`, `C:\ProgramData\Corsair`,
`%APPDATA%\Corsair`, `%LOCALAPPDATA%\Corsair`.

### What would be left without its program once iCUE is gone

- **The fans' speeds and the pump's speed.** iCUE sets them (part 3). This
  is the one that matters.
- The fans' lights and the cooler's lights.
- A cooler's screen (`0c4e`): iCUE's settings count it as a connected
  screen, and drawing pictures is what its helper is for. By itself the
  screen shows the liquid's temperature, its own default
  ([screen.md](screen.md)).
- The mouse and the mouse pad: iCUE lights them. They work without it.
- The keyboard and its Stream Deck: not known whether iCUE does anything for
  them (above).
- A power supply: its fan is on "BuiltIn" in iCUE's profile (read), which
  reads as the supply running its own fan. iCUE shows its power readings;
  those would have no reader.

## 2. How heavy iCUE is

Measured with [tools/windows/program-load.ps1](../../tools/windows/program-load.ps1),
written for this. Its header says what each number is. Run as:

```
powershell -ExecutionPolicy Bypass -File tools\windows\program-load.ps1 -Seconds 300 -Out <a file outside the repository>
```

Processor use is a share of **one** core: 100 is one core fully busy. Divide
by the PC's count of cores for a share of the whole PC. The memory is the
lasting programs'; a helper's that comes and goes is not in it. Not in any
of it: work done inside Corsair's drivers.

### The crashing helper

iCUE's picture helper, `QmlRenderer.exe`, can crash in a loop: it was seen
starting about nine times a second, each one crashing, which cost one whole
core all the time and wrote a log file of 100 MB every 8.3 minutes (iCUE
keeps the newest ten). iCUE's log (`%LOCALAPPDATA%\Corsair\Logs\CUE5`) then
ends each one "Renderer process crashed", and `program-load.ps1` catches the
helpers that come and go within a second and counts their processor time.
The cause told was a cooler's screen set to show a sensor that was no longer
there after the graphics driver was installed. iCUE measured so is iCUE as
found, not at its best: the numbers ours is compared with are taken with no
helper crashing.

## 3. What iCUE does to the fans' speeds

Read in the profile iCUE's settings name as its default
(`%APPDATA%\Corsair\CUE5\profiles\{...}.cueprofiledata`); iCUE may keep
others beside it, so which one is in use is asked of the owner. Not seen in
iCUE's window. For each hub: its mode, the sensor it follows (seen: a
cooler's own coolant temperature; the processor's package temperature) and
its curve, temperatures in C against speeds in %.

- One setting a hub, not one a fan: the file has a single entry for each.
- What a cooler's `pumpMode` 1 is called in iCUE's window is not known. The
  entry also carries a fixed 85 % and a fixed 500 rpm, which read as values
  kept for the fixed modes, not ones in use.
- A power supply's fan is on "BuiltIn": its own.
- iCUE writes no speed and no temperature to a file. So they are taken from
  the hubs.

### Speeds and temperatures at rest

Heard, nobody at the PC, no game running:

```
.venv\Scripts\python.exe tools\windows\hub_listen.py --seconds 90 --out <a file outside the repository>
```

How it listens: iCUE asks each hub for its speeds and temperatures 1.2 times
a second. Windows hands a hub's replies to every program that has the hub
open for reading, so the tool opens each hub's control interface for reading
only, shared, and hears the same replies iCUE gets. It writes nothing and
asks nothing. The way to a hub and the reading of its tables are the hub
file's (`orchestratorgb/devices/linkhub.py`).

**Not known from the hubs: the processor's temperature**, which a curve may
follow. It is not in the hubs' tables; iCUE reads it from the PC. It is in
iCUE's window.

## 4. How fast it paints the fans

Heard with the same tool, nothing installed.

What is counted, and what is not:

- Counted: the hub's replies to the first packet of a write (command
  `0x06`). The hub gives one for every colour frame it takes; the app counts
  its own frames the same way (each frame the hub acknowledges:
  `orchestratorgb/engine/stage.py`, `frames`). Where a frame is two packets, each is
  followed by one reply to the second (`0x07`).
- This is the half of the USB traffic that comes back from the hub. What
  iCUE sends is not seen, so that these writes are colours is a reading:
  nothing else is written at a steady rate, and iCUE's other traffic
  (opening, reading and closing the sensor tables, 2.4 times a second) is
  told apart by its commands.
- A capture tool would add the other half: what iCUE sends, byte for byte.
  That is not needed for the count.

## 5. What the hub does alone

It needs iCUE quit, and the owner looking for what the lights show; the
speeds and temperatures are asked of the hubs themselves
([hub.md](hub.md)).

## 6. iCUE's profiles

iCUE's own export saves its profiles to a folder outside the repository: it
is how iCUE can be put back as it was. Its settings files are in
`%APPDATA%\Corsair\CUE5`: `config.cuecfg`, `hw_config.json` and the folders
`profiles`, `hw_profiles`, `cooling`, `sensors`, `libraries`, `dpi`, `ocp`,
`quicklightingzones` and `additional_data`. `CUE Backup` holds backups iCUE
made by itself when it updated. Putting iCUE back from a plain copy of these
files has not been tried.

## How the baseline is taken, and why

- **The hubs are listened to, and nothing is sent to them.** A listener
  cannot change what iCUE or a hub does. The hub without the pump first,
  five seconds, then both.
- The replies are kept outside the repository, with the load samples.
- iCUE listens on one port, 50123, on this machine only (`127.0.0.1`; seen
  with `Get-NetTCPConnection -State Listen`; its log calls it a web server).
  Nothing is sent to it.
- Short forms of the hubs' serials only, in the repository.
- **No capture tool.** The count needs none (part 4), and how the hub is
  written to can be read in the source of the program
  [THANKS.md](../../THANKS.md) names for the hub. Nothing is installed.
