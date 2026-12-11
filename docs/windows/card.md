# Windows: the graphics card's numbers, lights and fans

Every reading here is made **without administrator rights** (seen: the
shell's token is "Medium Mandatory Level" and is not in the administrators'
role). Setting the card's lights from our own code, and keeping its fans
turning at rest, are at the end of this page: "Its lights, tried" and "The
fans keep turning".

## The answer, in short

| Number | Can it be read? | By what | How it is known |
| --- | --- | --- | --- |
| Temperature | **yes** | AMD's library (both its forms) and Windows itself | measured |
| The hot spot, told apart | **yes** | AMD's library only | measured |
| The memory's temperature | **yes** | AMD's older form (ADL) only | measured |
| Each fan's speed | **one speed for the whole card, not three** | AMD's library and Windows; all three give the same single number | measured |
| Power in watts | **yes, the whole board's** | AMD's library only. Windows' own number stays 0 | measured |
| Load | **yes** | AMD's library and Windows' counters | measured |
| Memory in use | **yes** | AMD's library and Windows' counters | measured |
| Clock | **yes** | AMD's library and Windows itself | measured |

- **One reading costs about a millisecond of processor time** through
  AMD's older library (ADL), which has every number in the table. Read once
  a second that is a tenth of a percent of one core. All four ways together,
  once a second, took 0.36 percent of one core.
- **The card's lights**: AMD's library offers I2C calls, by name (below).
  **By itself the card shows one still colour, saved into the card's own
  memory** (told). The card takes our colours, in five parts ("Its lights,
  tried").

## Who the card is

Seen:

| | | Asked with |
| --- | --- | --- |
| What Windows calls it | "AMD Radeon RX 9070 XT" | `Get-CimInstance Win32_VideoController` |
| PCI ids | `1002:7550`, subsystem `1458:2426`, revision `C0` | the same (`PCI\VEN_1002&DEV_7550&SUBSYS_24261458&REV_C0`); Windows' graphics kernel and AMD's library say the same |
| Driver | 32.0.32015.7029, dated 2026-10-17 | the same |
| AMD's name for that driver | AMD Software: Adrenalin Edition 26.10.1 (`26.20.15.07-261015a-205306C`) | AMD's library, and Windows' list of installed programs |
| Memory | 16,304 MB, GDDR6 | AMD's library (ADLX) |
| The card's own program (its BIOS) | part `113-R907XTAEL-F1`, version 023.008.000.068, dated 2024-12-03 | AMD's library (ADLX) |

- The subsystem's first half, `1458`, is Gigabyte's number, and the BIOS part
  reads "R907XT AEL". That fits the Gigabyte AORUS Radeon RX 9070 XT ELITE
  16G; the model's name itself is not given by Windows or AMD's library, only
  by OpenRGB ("The card's lights, from outside").
- AMD's library lists the card five times, once for each of its outputs, all
  on one PCI bus. Any of the five answers for the sensors.
- The driver brought both forms of AMD's library (seen in
  `C:\Windows\System32`): `atiadlxx.dll` 7.26.20.1616 (ADL, 1,370 names) and
  `amdadlx64.dll` 1.5.0.124 (ADLX 1.5, 9 names).
- AMD's own programs run from sign-in (seen): `RadeonSoftware`,
  `cncmd`, `AMDRSServ`, `AMDRSSrcExt`, `amdow`, `atieclxx`, `CPUMetricsServer`,
  and the services "AMD External Events Utility" and "AMD Crash Defender
  Service".

## Four ways to the numbers

All four are in one small file, which only reads:

```
.venv\Scripts\python.exe tools\windows\card_numbers.py
.venv\Scripts\python.exe tools\windows\card_numbers.py --watch 600 --csv FILE
.venv\Scripts\python.exe tools\windows\card_numbers.py --names i2c
```

None of these numbers goes into the keeper or onto the line.

| Way | What it is | What it gives |
| --- | --- | --- |
| **ADL** | AMD's older library, `atiadlxx.dll`, plain functions through `ctypes`. One call, `ADL2_New_QueryPMLogData_Get`, hands back every sensor the card has | clock, memory clock, temperature, memory temperature, hot spot, fan rpm, fan percent, load, memory load, voltage, board power; with `ADL2_Adapter_DedicatedVRAMUsage_Get`, memory in use |
| **ADLX** | AMD's newer library, `amdadlx64.dll`. It is reached through tables of functions (as COM is), so the file names every place it calls and checks each thing's kind before calling into it | load, clock, memory clock, temperature, hot spot, board power, fan rpm, memory in use, voltage. It samples by itself once a second, so its numbers are up to a second old |
| **Windows' graphics kernel** | `D3DKMTQueryAdapterInfo` in `gdi32.dll`, the question Task Manager asks | temperature, fan rpm, memory clock, clock, voltage. Its power number is 0 on this card |
| **Windows' counters** | the performance counters "GPU Engine" and "GPU Adapter Memory", through `pdh.dll` | load by kind of work, memory in use (dedicated and shared). No temperature, fan or power |

- **WMI** has the same counters and nothing more
  (`Win32_PerfFormattedData_GPUPerformanceCounters_*`, five kinds), and is
  slow: a reading of the engines and the memory took about 290 ms through
  PowerShell's `Get-CimInstance` (measured three times: 5,389 ms the first
  time, then 292 and 294), against half a millisecond for the same counters
  through `pdh.dll`. It is not in the file. WMI's own temperature class
  (`MSAcpi_ThermalZoneTemperature`) gave nothing without administrator
  rights, and is the board's, not the card's.
- ADL says of its sensors which the card has. **The card does not give**
  (ADL has no such sensor on it, and ADLX answers "not supported"): the
  chip's own power (only the whole board's), an intake temperature, a
  liquid temperature, a speed for each fan.
- ADL also has `ADL2_Adapter_VRAMUsage_Get`. It gave 22,778 to 23,227 MB on
  a card of 16,304 MB, so it is not the memory in use; what it counts is not
  known. The file prints it as "what VRAMUsage_Get says" and nothing here
  uses it.
- The numbers' units are a reading of them, borne out by the watch below (a
  temperature that climbs under load, watts that match the card's kind):
  AMD's header names the sensors and gives no units.
- Where the sensors' numbers and the tables' places come from, so that they
  can be checked: `adl_defines.h` (`ADL_PMLOG_SENSORS`) in AMD's
  display-library, `ISystem.h` and `IPerformanceMonitoring.h` in AMD's ADLX
  SDK, and Microsoft's page on `D3DKMT_ADAPTER_PERFDATA`. Read on the web.

## Ten minutes, a reading a second

Measured on one card: 600 readings a second apart, each of them all four
ways:

```
.venv\Scripts\python.exe tools\windows\card_numbers.py --watch 600 --csv FILE
```

**The load was a made-up one, not a game**: a page in a browser that draws
one heavy picture again and again (2,048 by 2,048 dots, a loop of 1,200
turns for each dot). It works the card hard and one core of the processor;
it does not load the whole PC the way a game does.

| Number | 3 minutes at rest | 4 minutes under load | 3 minutes after |
| --- | --- | --- | --- |
| Load | 0 % | 86 % in the middle (the counters: 84 %) | 0 % |
| Board power | 10 W | 340 W in the middle, 262 to 455 | 10 W |
| Temperature | 33 C | climbs from 39 to 48 C | falls from 41 to 36 C |
| Hot spot | 36 C | 90 C after 22 seconds, 94 in the middle, 96 at the highest | 42 C ten seconds after, 39 at the end |
| Memory temperature | 54 C | climbs from 58 to 72 C | falls from 66 to 56 C |
| Fan | 0 rpm: the fans stand still | turning 3 seconds into the load, 2,184 rpm (53 %) in the middle, 2,231 at the most | reads 0 again 9 seconds after the load ended |
| Clock | 0 MHz | 2,863 MHz | 0 MHz |
| Memory clock | 21 MHz | 909 MHz | 20 MHz |
| Voltage | 39 mV | 967 mV | 39 mV |
| Memory in use | 2,260 MB | 2,344 MB | 2,260 MB |

(AMD's older library's numbers, the middle one of each part unless said.)

- **Every number in the table moved as it should**, so each is a real
  reading and not a stuck one.
- **The fan is one number.** The card has three fans; AMD's library (both
  forms) and Windows give one speed, and the three ways agree on it to
  within a few turns a minute. At rest it is 0: the card stops its fans.
- **Power is the whole board's.** The chip's own power is not given by this
  card. One reading of 455 W stands alone above 400; ADLX, which gives the
  last second's, never went over 391.
- **How the ways agree**, reading by reading under load: temperature within
  1 degree; hot spot within 3; fan within a few turns once it is steady;
  memory in use the same to the megabyte in all three that give it; clock
  about 40 MHz lower by Windows than by AMD.
- **Load is the one that differs by the way it is taken.** AMD's older
  library gives the load of that instant (69 to 100 here), ADLX the last
  second's (40 to 97), Windows' counters the steadiest (82.5 to 85.1).
- **ADLX is a second behind**: it hands back its own last sample. While the
  fan sped up it read as much as 67 turns a minute under ADL.
- **Windows' own power number stayed 0.0** in all 600 readings. It is meant
  to be tenths of a percent of the card's most; this driver does not fill it.

### What a reading costs

Measured in the same run, as the processor's cycles spent by the reading
thread (3,400 MHz):

| Way | A reading, in the middle | At the most | All 600 |
| --- | --- | --- | --- |
| ADL | 0.92 ms | 2.32 ms | 575 ms |
| ADLX | 0.14 ms | 1.88 ms (the first reading of a run: 14.7 ms) | 101 ms |
| Windows' graphics kernel | 1.59 ms | 3.85 ms | 960 ms |
| Windows' counters | 0.54 ms | 0.87 ms | 320 ms |

- All four together: 1,956 ms in 600 seconds, **0.33 percent of one core**.
  A second run of one minute counted the whole program, Python and all:
  212 ms in 59 seconds, 0.36 percent.
- **Under load a reading cost the same as at rest** (ADL 0.87 ms in the
  middle under load, 0.95 before it).
- A reading's time by the clock and its processor time were the same in the
  middle to the hundredth of a millisecond, so a reading waits for nothing.
- Windows' usual tally of a program's processor time said 125 ms for the
  ten minutes. It is taken at the clock's ticks and misses most of a program
  that works one millisecond a second, so the file counts cycles instead.
- Not measured: what a reading costs inside AMD's own programs and its
  driver, beyond the calling thread.

## The card's lights, from outside

- **OpenRGB finds this card's light controller on the card's own I2C line,
  through AMD's library** (read, in its log): it takes an I2C line from
  AMD's library, "AMD ADL Device 1002:7550 Subsystem: 1458:2426", and then,
  under "Detecting I2C PCI devices", writes "[Gigabyte AORUS Radeon RX 9070
  XT Elite] Registering RGB controller". The log does not say at which
  address. `orchestratorgb/devices/cardlights.py` goes the same way ("Its lights, tried").
- **Two programs writing to one controller get in each other's way.**
- **Ours never saves a colour into the card's own memory**, on purpose, so
  the colour the card shows by itself at power-on can be changed only with
  a program that does. The keeper lights the card whenever it follows the
  master ("In the keeper", at the end); until it does after a start, the
  card shows its saved colour.
- **What the card shows with no program running: one still colour, kept in
  the card's own memory** (told). The card holds a colour by itself and
  needs no program to show it; a program that saves into the card is how a
  colour gets there.
  - What this means for a program of ours: whatever it sends stands in for
    that colour while it runs. Whether the card goes back to the saved
    colour when a program stops is not known.

### Whether AMD's library offers an I2C call

**Yes, by name.** Read from the file `atiadlxx.dll` itself (its list of
names, with `card_numbers.py --names i2c`):

- `ADL_Display_WriteAndReadI2C`, `ADL2_Display_WriteAndReadI2C`
- `ADL_Display_WriteAndReadI2CLargePayload`, `ADL2_Display_WriteAndReadI2CLargePayload`
- `ADL_Display_WriteAndReadSMUI2C`, `ADL2_Display_WriteAndReadSMUI2C`
- `ADL_Display_WriteAndReadI2CRev_Get`, `ADL2_Display_WriteAndReadI2CRev_Get`
- `ADL_Display_I2CPresent_Get`, `ADL2_Display_I2CPresent_Get`
- `ADL2_Overdrive6_ControlI2C`
- beside them, for the monitors' line: `ADL_Display_DDCBlockAccess_Get`,
  `ADL_Display_DDCInfo_Get`, `ADL_Display_DDCInfo2_Get` and their `ADL2_`
  twins.

The library also has names with LED in them, none tried:
`ADL2_Adapter_LED_Support_Cap`, `ADL2_Adapter_Radeon_LED_Pattern_Control_Set`,
`ADL2_Adapter_Radeon_USB_LED_Support_Get`,
`ADL2_Adapter_Radeon_USB_LED_Supported_Controls_Get`,
`ADL2_Adapter_Radeon_USB_LED_Pattern_Supported_Controls_Get`,
`ADL2_Adapter_Radeon_Usb_Led_Flash_Save`. By their names they are for the
light on AMD's own cards; whether this card answers them is not known and
was not asked.

ADLX has an I2C door too, by AMD's header: `GetI2C`, the last place in the
table of `IADLXSystem`. Read in the header; not called.

## Its lights, tried

Our own code sets the card's lights: `orchestratorgb/devices/cardlights.py`, through AMD's
library. [tools/windows/card_lights_try.py](../../tools/windows/card_lights_try.py)
tries it with a person looking at the card. **The card lights as told, in
every part** (seen). Nothing is saved into the card.

| | | How it is known |
| --- | --- | --- |
| The controller | answers at `0x73`, the first of the two addresses it is looked for at. `0x75` has not been tried | seen |
| Lit parts | **five**: three fans and two logos | seen |
| Every part red, green, blue | every part takes each | seen |
| Changes a second | **88.7** with four parts set, **70.9** with five | measured |

### Before the card was touched

- **`READ, WRITE = 1, 2` are AMD's.** `adl_defines.h` has
  `ADL_DL_I2C_ACTIONREAD 0x00000001` and `ADL_DL_I2C_ACTIONWRITE
  0x00000002` (read on the web, in AMD's display-library). Also AMD's, in
  the same two headers: line 1 is `ADL_DL_I2C_LINE_OEM`, speed 100 is
  `ADL_DL_I2C_SPEED_100K`, and the transfer's eight fields are `ADLI2C`'s in
  that order, its address "shifted one bit left", as the file has it.
- The transfer is 40 bytes.

### One mend, in the Windows way only

- **Only the word that comes straight after the probe's answer was read is
  refused, and only once** ("ADL2_Display_WriteAndReadI2C said -1"; seen
  with the words offered one at a time). Offered again 20 ms later it is
  taken. A word that follows a word is taken at once, in about a
  millisecond.
- **So `Line.write` offers a refused word again** after 5, then 20, then
  50 ms (`cardlights.LATER`). **No byte changes for it**: `words()` and
  `PROBE` are the same either way, and nothing goes to any address but the
  one named. What the controller is busy with after it was read from is not
  known.

### What it comes to

- **The card has five lit parts**: 1 the fan nearest the HDMI port, 2 the
  middle fan, 3 the far fan, 4 the AORUS logo on the card's top edge, 5 the
  AORUS logo on its backside. Each is one colour: a fan is not a ring of
  lights that can be lit one by one.
- **`cardlights.PARTS` names the five in that order, and `cardlights.ZONES`
  is their count.** `Lights(line, zones=5)` and `--zones 5` are what set the
  whole card.
- **A clear fin beside the far fan catches light too** (seen). It is not a
  part of its own as far as was tried. Which part's light it catches is not
  known for sure: it was seen with part 4 lit alone.
- **A part that is not set stays lit in a colour not ours**: with four parts
  set, the backside logo was lit though nothing had been sent to it, most
  likely in the colour saved into the card.
- A sixth part has not been tried: with five, every light on the card
  follows (seen).
- **How fast**: a change is two words for each part. Eight words went 88.7
  times a second and ten words 70.9 times, which is about 710 words a
  second either way, 1.4 ms a word. So all five parts can change colour
  about 70 times a second.
- Nothing is saved into the card, so the colour saved in it should be back
  at the card's next power-on; that has not been seen. (A restart does not
  take the card's power away, so it does not show this.)

## What else its lights can do: a quick test

[tools/windows/card_lights_more.py](../../tools/windows/card_lights_more.py)
tries what more the controller can do, with a person looking.

The effects below are words that `cardlights.words()` does not have. They
are the ones OpenRGB's source has for this controller
(`GigabyteRGBFusion2GPUController`, read on the web), sent to `0x73` only.
**The word that makes the card keep something in its own memory (it begins
`0xAA`) is never sent.**

### How fast

Measured, two seconds each, colours going round:

| What is sent for one change | Words | Changes a second |
| --- | --- | --- |
| Every word of `cardlights.words()`, five parts | 10 | 66.2 (70.9 in "Its lights, tried") |
| The colour words alone, five parts | 4 | **160.6** |
| The colour words alone, the three fans | 2 | **388.5** |

- **A part that stands on "still" changes colour by its colour word
  alone**; the word naming the way of lighting need not be sent again. The
  colour words are the same bytes as in `words()`: `b0 01` with the first
  two fans' colours, `b1 01` with the third's, `40` with a logo's colour
  and its number.
- **With the colours going round on the colour words alone**, each part a
  different colour, all five parts change, and smoothly (seen).

### The controller's own effects

The ways of lighting OpenRGB's source names for it: still `0x01`,
breathing `0x02`, colours going round `0x03`, flashing `0x04`, gradient
`0x05`, colour shift `0x06`, wave `0x07`, double flash `0x08`, tricolor
`0x0B`; a speed from 0 to 5 and a brightness from 0 to `0x63`. Four were
tried on the three fans, the two logos left still white:

| Effect | The words, for each fan (its number as `n`) | Seen |
| --- | --- | --- |
| Wave | `88 07 02 63 00 n 00 00`, then the fan's colour word as for still but with `07` | several colours move around on the fans |
| Tricolor, sent with red, green, blue | `88 0b 02 63 08 n 00 00`, then four words of two colours each, beginning `b0`, `b4`, `b8` for the three fans and counting up | more an effect on the fans' rims than three true colours: red with a purple rim, say |
| Gradient, sent with red, green, blue for the three fans | `88 05 02 63 08 n 00 00`, then the colour word with `05` | the fans are dark |
| Colour shift, sent with eight colours of the rainbow | `88 06 02 63 08 n 00 00`, then the four words of two colours | the colours shift from one end of the card to the other |

Not tried: breathing, flashing, double flash, colours going round.

### What the effects come to

- **A fan is more than one light.** The controller's own effects put
  several colours on a fan at once and move them (wave), and light a fan's
  rim apart from the rest of it (tricolor).
- **Our own words still give a fan one colour.** Whether a fan's rim and
  the rest can be given colours of ours that stand still (through
  tricolor's eight colours, say) is not known and has not been tried.
- **Gradient, as sent, left the fans dark.** Whether the words are wrong
  for this card or the effect wants something more has not been looked
  into.
- An effect runs inside the card by its own clock; nothing here says it
  can be kept in step with the show time.

## The fans keep turning: Zero RPM switched off

- **Why.** The card's lights are on its fans, and they cannot be seen while
  the fans stand still (told). At rest the card stops its fans (0 rpm: "Ten
  minutes, a reading a second").
- **How**: a small file that sets this one thing and nothing else:

  ```
  .venv\Scripts\python.exe tools\windows\card_fans.py --zero-rpm off
  ```

  It goes through AMD's own newer library (ADLX: `SetZeroRPMState` of
  `IADLXManualFanTuning`), the door AMD offers for exactly this, so that it
  does not pull against AMD's own program. No administrator rights are
  needed.
- **Before** (seen): "the card's tuning is as it came from the maker",
  Zero RPM on, the fan at 0 rpm. **After** (seen): Zero RPM off; the fan
  turning within two seconds, 673 rpm, then 961 to 992 at rest, at 28 to
  29 C.
- **AMD's own programs are not disturbed** (seen: all of them still
  running after it). Zero RPM stays off, and AMD's library says "the card's
  tuning has been changed from the maker's", which this is. What
  Adrenalin's window shows has not been looked at.
- **The fan curve was read and not written**: 20 % at 30 C, 36 % at 50 C,
  52 % at 56 C, 68 % at 63 C, 100 % at 70 C. With Zero RPM off the fans
  rest on its lowest step.
- **It is switched off again at every sign-in, by a small task.**
  - The task is "rgb-hardware card fans" in Windows' Task Scheduler, made
    like the keeper's: it starts at the owner's sign-in, with no
    administrator rights, and runs

    ```
    .venv\Scripts\pythonw.exe tools\windows\card_fans.py --zero-rpm off --quietly
    ```

    at the sign-in and then once a minute for ten minutes, since AMD's
    program sets its own settings anew a while after a sign-in. Each run is
    one look: it switches Zero RPM off if it finds it on, and ends. It
    reads nothing else of the card and sets nothing else.
  - It writes a line only when it had to switch or could not look, into
    `%LOCALAPPDATA%\rgb-hardware\card-fans.log`. When Zero RPM is off
    already it writes nothing. (The same log also has a line for each time
    the master's Tornado Mode put the fans to their most or gave them back:
    [keeper.md](keeper.md).)
  - **Each look is a program of its own**: AMD's library does not take
    being opened a second time in one program. A second look in the same
    program fails ("access violation", then "ADLXInitialize said 2").
  - Its log says "Zero RPM was on: switched off, so the fans keep turning"
    when it had to switch (seen, with Zero RPM switched on by hand first).
  - Seen on one PC: once off, Zero RPM held by itself over a restart, with
    AMD's own programs starting between the task's first look and its
    second, and over a night with the power cut; the task found it off at
    every look and wrote nothing.
  - If AMD's program does put it back after some other start, the task
    switches it off within the minute and its log says so.
  - To take it out: `schtasks /delete /tn "rgb-hardware card fans" /f`.
    Nothing of it is in the keeper.
- **To put it back as the card came**: the same file with `--zero-rpm on`.
- **Fan curves.** By AMD's header, the same door has the curve to set
  (`SetFanTuningStates`), a least speed and a target speed. The curve is set
  while the master's Tornado Mode blows and put back after it
  ([keeper.md](keeper.md)); asked, the card says it has no least speed and
  no target speed to set.

## In the keeper

**The card's lights follow the master by themselves, whenever the keeper
does**: its five parts are one more row of five lights, lit by the same call
as the fans' rows, 21 times a second (measured). [keeper.md](keeper.md), "The
graphics card and the cooler's screen follow the master", has all of it.
What bears on the card:

- **Seen**: the card's five parts change with the fans when the theme
  changes at the master, and with Time Warp on the card goes to its still
  colour as the fans do.
- It is in what the keeper found as `7550-1 aorus 5` (`cardlights.MAP_ROW`).
- **The cost**: 84 words a second through AMD's library, which took the
  keeper from about 10 to about 21 percent of one core (measured on one
  PC). Whether a game feels them is not known.
- The keeper sets the still way of lighting once and then the colour words
  alone. It never sends the word that saves into the card, and when it
  stops following the card keeps the colour it last had.
