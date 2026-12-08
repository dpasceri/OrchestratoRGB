# Windows: taking iCUE off

How iCUE is taken off a PC running Windows, how to see that nothing of it is
left, and how it comes back. What is listed was seen with iCUE 5.52.93.

## What was done

- iCUE is quit first. It may have to be stopped outright: it was seen not to
  close when asked.
- Then iCUE's own uninstaller, the one Windows lists for it, with the owner
  at the PC:

  ```
  "C:\Program Files\Corsair\Corsair iCUE5 Software\icue-uninstaller.exe" --action=uninstall
  ```

- The owner clicks through it, and the PC has to be restarted for it.

## What was there before

What iCUE had put on the PC ([baseline.md](baseline.md), part 1):

- Corsair iCUE5 Software 5.52.93, with Corsair iCUE Audio Drivers 2.4.2.18
  and Corsair iCUE VHID Drivers 3.0.88.9 (each listed twice).
- Four services: `CorsairCpuIdService`, `CorsairDeviceListerService`,
  `CorsairGamingAudioConfig` (started with Windows), `iCUEUpdateService`.
- Three drivers: `CorsairVBusDriver`, `CorsairVHidDriver`,
  `CorsairGamingAudioService`, and the two made-up devices "Corsair Bus" and
  "Corsair composite virtual input device".
- A start with Windows: `iCUE Launcher.exe --autorun`.
- Four folders: `C:\Program Files\Corsair`, `C:\ProgramData\Corsair`,
  `%APPDATA%\Corsair`, `%LOCALAPPDATA%\Corsair`.

## What is gone

Asked after the restart, each line with the command beside it:

| What | Once iCUE is gone | Asked with |
| --- | --- | --- |
| Corsair programs running | none | `Get-CimInstance Win32_Process`, by name and by path |
| Corsair services | none, running or set to start | `Get-CimInstance Win32_Service` |
| Corsair drivers | none | `Get-CimInstance Win32_SystemDriver` |
| The two made-up devices | gone | `Get-PnpDevice` |
| A start with Windows | none: no Run or RunOnce entry, no startup command, no scheduled task | the registry's Run keys, `Win32_StartupCommand`, `Get-ScheduledTask` |
| Driver files in Windows' own folders | none | `System32\Corsair*`, `System32\drivers\Corsair*` |
| Corsair packages in Windows' driver store | none | `pnputil /enum-drivers` |
| Windows' list of installed programs | no iCUE, neither driver package | the registry's Uninstall keys |

**Left in the list of programs, on purpose:** "Corsair Web Hub App 1.0". It
is a web page pinned through Chrome, the one Corsair's keyboards are set up
with, and not a part of iCUE. It is not touched.

## What was left on the disk, and is gone now

The uninstaller's restart removes none of these:

| Folder | What |
| --- | --- |
| `C:\Program Files\Corsair` | an older copy of the program, in a folder of its own (seen as `Corsair iCUE5 Software.5y7dp2`). The program's own folder and both drivers' folders are gone |
| `C:\ProgramData\Corsair` | `iCUE Update Service`, `iCUE5 Initial Installer`, `Logs` |
| `%APPDATA%\Corsair` | `CorsairRenderService` |
| `%LOCALAPPDATA%\Corsair` | `CorsairRenderService`, `CrashData` |

Nothing in them runs: they are what iCUE leaves behind, and they go too.

- `%APPDATA%\Corsair` and `%LOCALAPPDATA%\Corsair` can be deleted as this
  user.
- `C:\ProgramData\Corsair` and `C:\Program Files\Corsair` are refused
  without administrator rights ("Access to the path is denied"). This
  deletes these two folders and nothing else, and refuses if iCUE is
  installed again; Windows asks for permission once, and that click is the
  owner's. It cannot be undone:

  ```
  powershell -ExecutionPolicy Bypass -File tools\windows\remove-icue-leftovers.ps1
  ```

## The hubs after the restart

- Windows sees the hubs and the other Corsair devices as before.
- A hub that drives itself gives its firmware and refuses the rest. Taken by
  our file, each says what is plugged in, the same as before.
- What the lights show when the hubs drive themselves has not been said by
  anyone who saw it.

## How iCUE comes back

Corsair's installer, from corsair.com, puts back the program, its services
and its drivers. Its profiles come back from its own export, made before it
went ([WINDOWS.md](../WINDOWS.md), step 1, part 6); putting iCUE back from a
plain copy of its settings files has not been tried.

## From here on

Once iCUE is gone, the keeper keeps the hubs from the owner's sign-in on,
the pump at 70 percent ([keeper.md](keeper.md)). Whenever it is not running,
**the hubs drive themselves** ([hub.md](hub.md)).
