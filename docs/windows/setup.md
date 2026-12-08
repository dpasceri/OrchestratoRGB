# Windows: getting set up

For step 0 of [WINDOWS.md](../WINDOWS.md): what a PC running Windows needs
installed and how the tests run there, and then what it needs to be a slave:
one copy of the app at a time, a file only its owner can read, the door and
the key. Each line says whether it was seen, measured or told.

## What Windows has to begin with

- On a PC with no Python, `python` and `python3` are only Windows' own empty
  shortcuts to its Store (0 bytes each). Seen.
- The `node --test` checks in AGENTS.md ("Checking") need Node.js. Step 0
  does not ask for them, so nothing is installed for them.
- git turns line ends into Windows' own as it checks files out when
  `core.autocrlf` is `true` (seen: files that are LF in git are CRLF on the
  disk). The repository has no `.gitattributes`. A test that compares a file
  byte for byte would see the difference.

## What is installed

Each only with the owner's yes, asked first:

- **Python**, the python.org program, through Windows' own `winget`
  (`winget install --id Python.Python.3.14 --source winget --scope user`).
  For this user only, in `%LOCALAPPDATA%\Programs\Python\Python314`. It adds
  itself and the `py` launcher to this user's PATH. No service, nothing that
  starts with Windows. To take it off:
  `winget uninstall --id Python.Python.3.14`.
- **Pillow**, the one package the project needs (`pyproject.toml`), in a
  `.venv` folder inside the checkout, which git ignores. To take it off,
  delete the folder.

So on this PC the project's Python is `.venv\Scripts\python.exe`.

## The tests

Run from the checkout:

```
.venv\Scripts\python.exe -m unittest discover -s tests -v
```

A test file that cannot be loaded counts as one error, however many tests
are in it, so the count at the end can hide most of the tests. No test is
changed, skipped or deleted to make a run pass.

## Every file loads on Windows

Every test file and every file of the app loads on Windows, and
`tests/test_loads_anywhere.py` holds that: it loads each one in a Python of
its own with what Windows' Python lacks taken away. Run it first, then the
whole run, the same line as above:

```
.venv\Scripts\python.exe -m unittest -v tests.test_loads_anywhere
```

### What still fails, by reason

Every one of these is a test that runs and then reaches for something only
Linux has. None of it is about the fans or the hubs.

| Why | Which tests | Where |
| --- | --- | --- |
| **The fonts are named by their Linux paths**, and Pillow says "cannot open resource": `ledlab/gauges.py` (Ubuntu Sans, DejaVu Sans Bold), the same two again in `ledlab/pad_keys/ember.py`, `ledlab/key_icons/terminal.py` (DejaVu Sans Mono Bold) | test_numpad, test_gauges, test_deck_view, test_warp_page. And 2 failures that seem to follow, the number pad's keys having fallen back to the plain ones: test_numpad's `test_every_family_draws_every_sign_key_sized` ("beads" and "ember" fell back), test_deck_view's `test_a_theme_change_waits_and_then_changes_its_keys_alone` (key 0 did not change) | the deck's and the number pad's pictures |
| **The copy of Linux's `/sys` has colons in its folder names** (`0000:0d:00.0`), which Windows allows in no name (`WinError 123`). test_pci_cards and test_usb_ports skip for this, with the reason said; test_display_link was not given the skip | all of test_display_link | the monitor's socket |
| **`socket.AF_UNIX`**: Windows' Python has no such name | test_numpad, test_app, test_screensaver | the number pad's door, the keyboard's and the screen saver's sockets |
| **`os.confstr`**: Windows' Python has no such name. `ledlab/deck_icons.py` asks it for the C library's version to name a kept picture, so on Windows nothing is kept or read back | all of test_icon_cache but one test | the deck's kept pictures |
| **`fcntl`**, where it is used and not only loaded: the screen saver's lock (`screensaver/control.py`, where the guard leaves `fcntl` as `None`), the number pad's typist (its class's setup, so its tests never start) | test_screensaver, test_numpad's `TypistTests` | the screen saver's lock, the number pad's typist |
| **A file made for its owner alone is not so on Windows.** The tests want mode 600 and find 666: Windows keeps no such bits. So the settings file and the fans' layout are as private as their folder and no more | test_app `test_telemetry_remains_readable_while_settings_are_private`, test_fan_map `test_layout_round_trip_is_separate_from_hardware` | where settings are saved |
| **A source file read with no encoding named**: Linux reads it as UTF-8, Windows as its own old code page (cp1252), which trips on the first character that page does not have. Naming the encoding (`read_text(encoding='utf-8')`) makes such a test pass on both; run with `python -X utf8` it passes here too | test_numpad `test_only_the_real_app_makes_a_typer` | the test itself |
| **An error's number**: the test wants "[Errno 110] Connection timed out" and Windows numbers the same error 10060 | test_device_sync `test_a_write_the_deck_never_answers_names_itself_and_the_write_before` | the test itself |
| **The keyboard is looked for under `/dev/`** (`ledlab/galleon.py`) | test_app `test_keyboard_opens_only_its_command_interface` | the keyboard |
| Skipped, each with its reason said | test_pci_cards and test_usb_ports (Linux's `/sys`), test_screensaver ("no graphics card to draw on") | |

## Ready to be a slave

What a PC running Windows needs before it can be a slave: one copy of the
app at a time, a file only its owner can read, and the door.

### "Only one of us runs", on Windows

`ledlab/app.py`, `lock_instance`. On Linux it is Linux's file lock, behind
one `if os.name == 'nt'` that is false there. On Windows it locks one byte
of the lock file through Windows' own C library (`msvcrt.locking`, without
waiting); Windows lets go when the file is closed, also when the program is
killed. The lock file is in `XDG_RUNTIME_DIR` when that is set, as on Linux,
and otherwise in `%LOCALAPPDATA%\rgb-hardware`.

Tests, in `tests/test_app.py`: a second owner in the same program is
refused, and let in after the first has gone; a second program, a fresh
Python, is refused the same way, on both systems; and one, Windows only,
says where the file is.

### A file only its owner can read

`ledlab/private.py`: `write_private(path, data)` and `is_private(path)`. It
imports nothing from the app.

- On Linux: mode 600 whatever the umask, and `is_private` wants the file to
  be this user's with nothing for group or others.
- On Windows the file is made with a list of permissions of its own that
  names one user, the one running it, and takes nothing from its folder
  (`CreateFileW` with a security descriptor, through `ctypes`). It has that
  list from the instant it exists. `is_private` asks Windows for the file's
  owner and list (`GetNamedSecurityInfoW`) and says yes only when the owner
  is this user, the list is the file's own and nobody else is let in.
- Both write under another name beside the file and then put it in place.
- An administrator of this PC can still take any file over, as root can on
  Linux. That is not what this guards against.

`tests/test_private.py` runs in a temporary folder; one of its tests is
Linux's own (mode 600 under an open umask) and skips here. Asking Windows
another way agrees (seen): its own `icacls` lists exactly one user for a
file written so, this one with full access and nothing inherited, and more
than one for a file written the usual way in the same folder; and when the
Users group is let in afterwards, `is_private` says no.

### The door, made ready and not opened

Two scripts, each asking for Windows' permission box, and each doing one
thing:

- `tools\windows\allow-beat.ps1 -Leader <address>` makes the firewall rules
  named "rgb-hardware beat": in, allow, TCP, port 27610, from that one
  address, on wired networks, on the profile the wired network has at that
  moment. It refuses anything that is not one address (a range, a subnet, a
  name, "any", this PC itself). `-Show` says what it would make and makes
  nothing.
- `tools\windows\forbid-beat.ps1` removes the rules of that name and no
  others.
- **"This checkout's Python" cannot be meant to the letter**, and the
  script's top says so: `.venv\Scripts\python.exe` is a small starter, and
  the program that would hold the door is the Python it starts (with the
  install above, in `%LOCALAPPDATA%\Programs\Python\Python314`). Windows'
  firewall goes by the program that holds the door. So the rules name that
  Python (one rule for `python.exe`, one for `pythonw.exe`), which is this
  user's Python for anything. The port and the one address are what keep
  them narrow.

What to read from Windows first, changing nothing:

| What | Asked with |
| --- | --- |
| Is Windows' firewall on | `Get-NetFirewallProfile` |
| What it does with a call in that no rule allows | `netsh advfirewall show currentprofile` |
| The wired network | `Get-NetAdapter` |
| Its profile | `Get-NetConnectionProfile` |
| Its address: fixed, or handed out anew | `Get-NetIPInterface`, `Win32_NetworkAdapterConfiguration` |
| Does anything listen on 27610 | `Get-NetTCPConnection` |
| Is there already a rule for that port | `Get-NetFirewallPortFilter`, which Windows refuses without administrator rights; the rules as Windows keeps them can be read without ("Step 2: the door", below) |

What follows:

- The rule sits on the profile the wired network has. Nothing here changes
  the profile; that is the owner's.
- **A PC's address may change**, and so may the master's if it is handed
  out the same way. The master calls this PC by address and the rule names
  the master's, so both want to stay put: the router can be told to always
  hand each PC the same one. That is the owner's to do, on the router; an
  address that moved is the first thing to look at if the master cannot
  call one day.
- No address is in the repository. This PC's and the master's go into
  `%LOCALAPPDATA%\rgb-hardware`.

## Pairing as a slave

Pairing a PC running Windows as a slave, in order: the beat's tests, the
door, the key.

### Step 1: the beat's tests, on this PC

Each file by itself: `.venv\Scripts\python.exe -m unittest tests.test_beat`,
and the same for `tests.test_beatlink`, `tests.test_private` and
`tests.test_pair`. Write down this Python's version and the OpenSSL it comes
with, and, if a test fails over it, what a line agreed on: its `ssl` must
have both callbacks for a key agreed beforehand. Every test that seals a
line, and the one that reads what was agreed off the wire, passes on Windows
(seen with Python 3.14 and OpenSSL 3.5).

Two tests in test_beatlink fail on Windows. Both are about a key FILE, and
in both the file is refused, as it should be; it is the reason given that
differs on Windows:

- `test_a_file_that_holds_no_key_is_refused_without_saying_what_it_holds`
  (once for each size it tries: 0, 1, 32, 63, 65, 67, 69 and 264). The test
  makes its file with `os.open(..., 0o600)`. On Windows that mode means
  nothing and the file takes its folder's permissions, so `read_key` stops
  one check earlier, at "others may read ..., or it is not yours", and never
  gets to "does not hold a key". `read_key` is right; the test's file is
  made Linux's way. A mend that would hold on both: make the file with
  `private.write_private` where `beatlink.WINDOWS` is true.
- `test_a_carried_key_is_kept_as_a_key_file_and_never_said`, at its last
  lines only: `take_key` handed a folder. Linux opens a folder and then
  finds it is not a plain file; Windows will not open one at all, so the
  words are "the carried key ... cannot be opened: Permission denied" and
  not "not a plain file". Everything before that in the test passes.

Neither is on the way of the pairing: a key made by a pairing is written
through `write_key`, which goes through `private.py` here, and test_pair
passes.

Skipped here, each for a reason Windows has:

- test_beatlink: `test_a_key_file_is_its_owners_alone_whatever_the_umask`
  ("a file mode is POSIX"),
  `test_a_key_file_others_may_read_or_change_is_refused` ("Windows keeps no
  such modes"), `test_a_pipe_is_refused_at_once` ("no pipes made by name
  here").
- test_pair: `test_the_master_finds_the_slave_on_its_network_by_itself`
  ("other loopback addresses to listen on") and
  `test_with_the_master_named_no_other_caller_gets_a_try` ("other loopback
  addresses to call from"). **The second is the very thing step 3 uses**
  (`--master-address`), so on Windows it is read from `pair.join`, not seen
  in a test: a caller from any other address is closed before a byte is
  read.
- test_private: Linux's own, mode 600 under an open umask.

### Step 2: the door

The owner gives the master's address (it is written nowhere in the
repository) and is shown the rule before it is made:
`allow-beat.ps1 -Leader <the master's address> -Show`. It asks for no
permission and makes nothing. It says, word for word but for the address,
the profile and the network's name:

```
Would make the rule 'rgb-hardware beat' (and make nothing now):
  in, allow, TCP, this PC's port 27610
  from <the master's address> and from no other address
  on wired networks, profile <the profile> (the profile of '<the network>')
  for %LOCALAPPDATA%\Programs\Python\Python314\python.exe
  for %LOCALAPPDATA%\Programs\Python\Python314\pythonw.exe
```

Read just before, changing nothing:

| What | Asked with |
| --- | --- |
| How this PC is set up ("This PC is used on its own." before it is paired) | `python -m ledlab.role show` |
| Is there a key yet | `Get-ChildItem` of `%LOCALAPPDATA%\rgb-hardware` |
| Does anything listen on 27610 | `Get-NetTCPConnection` |
| The address `pair.py` would listen on: one, and the wired network's own | `pair.wired_networks()` beside `Get-NetIPAddress` |
| Is the master on the same network | the two addresses side by side |
| Is there a firewall rule already that names a Python, this port or "rgb-hardware" | the rules as Windows keeps them, under `HKLM\SYSTEM\CurrentControlSet\Services\SharedAccess\Parameters\FirewallPolicy\FirewallRules`: that list can be read without administrator rights |

The last line matters for one reason: a rule that blocks Python would win
over the one that lets the master in, and Windows makes such a rule when
its own "allow this app?" box is closed with Cancel.

Then the owner runs the script without `-Show` and clicks Windows' box.
That the rule is there is seen two ways:

- `Get-NetFirewallRule -Group 'rgb-hardware beat'` lists two rules,
  "rgb-hardware beat (python.exe)" and "rgb-hardware beat (pythonw.exe)",
  each enabled, inbound, allow, on the wired network's profile.
- The rules as Windows keeps them (the same place in the registry as
  above) hold those two and no other that names a Python, the port or
  "rgb-hardware". Each reads, but for the address and the user's folder,
  as it was seen on a wired network with the Public profile:
  `Action=Allow|Active=TRUE|Dir=In|Protocol=6|Profile=Public|LPort=27610|RA4=<the master's address>|IFType=Lan|App=%LOCALAPPDATA%\Programs\Python\Python314\python.exe`
  (and `pythonw.exe`). That is what `-Show` had said: TCP, one port, one
  address, wired, the profile, the one Python.

The rule opens nothing by itself: nothing listens on 27610 because of it.

### Step 3: the key, by the master's PIN, typed by the owner and by nobody else

**The PIN is never given to an agent.** No agent is handed it, puts it on a
command line or runs the `--pin` command: the owner types it into the
program themself.

- `python -m ledlab.role` asks its questions and the PIN is typed into the
  program itself. The owner runs it, in a PowerShell window of their own.
  **Not in the terminal inside the Claude app**: the agent has a tool that
  reads what is on that one. `--master-address` goes with the questions, so
  no other caller is heard.
- **The PIN is kept nowhere on a slave** (read in `pair.py` and `role.py`:
  `set_pin` is called by `be_master` alone; `join` keeps the key and the
  master's address). Once the program has ended and its window is closed,
  the digits are not on this PC.
- Why not `--pin`, whoever types it: a command line stays in PowerShell's
  own history file, which the agent could open. An answer typed at the
  program's question does not go there.
- The agent learns that this PC waits, and that it is paired, without the
  window: by asking Windows whether port 27610 is listened on, by
  `role show`, and by `private.is_private` on the key file, which asks who
  may read it and does not open it.

What a pairing leaves, all of it asked of Windows and of `role show`; the
window, what is typed in it and the PIN are never seen:

| What | Asked with |
| --- | --- |
| While the slave waits, one listener on port 27610, on the wired address and no other, held by `python`; gone once it is paired | `Get-NetTCPConnection -LocalPort 27610 -State Listen` |
| Three new files in `%LOCALAPPDATA%\rgb-hardware`: `beat.key` (65 bytes: by its size 64 digits and a line end; **not opened**), `beat.key.peer`, `role.json` | `Get-ChildItem` |
| "This PC is a slave of the master at ...", and the address is the one the owner gave | `python -m ledlab.role show` |
| The key file is its owner's alone: `is_private` says yes, and Windows' own `icacls` lists one user for it, this one with full access and nothing from the folder | `private.is_private`, `icacls` |
| The firewall still has the two rules of step 2 and no other that names a Python; none blocks | the registry, as in step 2 |
| Nothing listens on 27610 afterwards. One closed connection from the master's address may stay on Windows' list as "TimeWait" for a minute, owned by no program: what is left of the call the pairing was done on | `Get-NetTCPConnection -LocalPort 27610` |

`beat.key.peer`, which holds the master's address and nothing else (read in
`pair.keep`), has its folder's permissions: the system, the administrators
and this user. It is in this machine's own folder, not in the repository.

- The questions read the PIN with `input()`, so the digits stand on the
  screen as they are typed. Python's `getpass` would keep them off it.
- **What cannot be had as things are:** the agent on each PC runs as its
  owner's own user, so Windows (and Linux) would let it open any file that
  user can: the key file here, and on the master the file the PIN is kept
  in. That it never does is a rule it keeps, not a lock. A lock would want
  the beat's files to belong to another user than the one the agent runs
  as. Not built.

## The devices, as the hubs name them

The first step of the map: what there is, so that someone can say where each
thing sits. **No place is in the list**: a place is written only by whoever
saw the lights, with `python -m ledlab.machine set`, never by an agent from
a guess.

The case is said first (`python -m ledlab.machine case <its kind>`;
`python -m ledlab.machine cases` lists the kinds). The map is
`%LOCALAPPDATA%\rgb-hardware\devices.json`, outside the repository.

**The list** comes from `tools\windows\devices.py --markdown`. It touches no
hub: it reads what the keeper wrote down when it last took the hubs
(`found.json` in the same folder) and the map. A device's name is four
letters of its hub's serial and its channel. The hubs do not say a fan's
size.

- **A cooler comes out as `titan`**: the hub's number for a TITAN 360 is 17
  (model 2, "iCUE LINK TITAN 360"), and the hub counts its 20 lights with
  its screen cap's 24 on the cooler's channel. The cap is a device of its own
  on the next channel (the hub's number 6) that the hub gives no lights of
  its own. `kinds.apart` turns that (the cooler 44, the cap after it 0) into
  the two, `titan` with 20 and `cap` with 24, the cooler's lights first and
  then the cap's, so each is lit, placed and turned by itself. A power
  supply on a hub is "other", with no lights.
- **How to read the colour column**, each device's colour in the "all"
  picture: a device's first light is white, its second a dim white, and the
  rest are its own colour at two fifths of the numbers given. The colours go
  once round the wheel over the lit devices, so two that follow each other in
  the list are close: the word is a help for the eye and no more. On a
  photograph neighbours may be hard to tell; the first light's white and the
  count of lights tell a QX from an LX from an RX.
- "its rings not seen yet": for an RX and for the cooler nobody has seen
  which light is first and which way they run (`kinds.py` says so).
