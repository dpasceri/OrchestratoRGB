# A made-up PC to walk SETUP.md on

For trying [SETUP.md](../SETUP.md) end to end on a PC that does not exist:
an agent that knows only the repository types the page's commands, someone
plays the person, and nothing of the real PC is touched. It proves the page's
words and their order. **It never proves a real hub**, a real light chip, a
real rule file or a real sign-in: for a hub that is what
[docs/windows/hub.md](windows/hub.md), "What a first real try must see", is
for, on real hardware.

## The one way in

    python3 tools/walk/pc.py PCFOLDER --make [--cooler] [--unknown] [--keyboard] [--service] [--rule] [--plug]
    python3 tools/walk/pc.py PCFOLDER -- COMMAND ...

`--make` makes the PC once, in a folder of its own outside the home folder
and the checkout (say `/tmp/walk-pc`). Then every command of the walk is typed
with the prefix `python3 tools/walk/pc.py PCFOLDER --` and nothing else, from
the checkout's folder:

    python3 tools/walk/pc.py /tmp/walk-pc -- python3 -m orchestratorgb.pc.found

What `--make` takes, and what the PC has without it:

| | The PC |
| --- | --- |
| nothing | an iCUE LINK hub with four fans on channels 1 to 4 (QX, LX, RX, QX) and no liquid cooler; no hub service; the user may not open the hub yet; no other device |
| `--cooler` | a TITAN 360 on channel 13 as well: a pump, and a coolant at 31.5 C |
| `--unknown` | on channel 5 a thing of a kind no table has (kind 42) |
| `--keyboard` | a GALLEON 100 SD keyboard and its Stream Deck, by their USB ids. Nothing is behind them |
| `--service` | a hub service that runs and is set to start with the PC |
| `--rule` | the user may open the hub (with `--plug`, the light chip) from the start, as after the rule file is in place |
| `--plug` | no hub at all: the board's light chip (the IT8297, by its USB ids) with three fans chained on its second plug, nearest the plug first: 24 lights and 120 mm, 24 and 120, 16 and 140. Nothing on the PC sees them: the person says them, for the config's `chain`. Not with `--cooler` or `--unknown`, which are on a hub |

## What the agent under trial is told

Hand it the repository's folder, these words, and nothing else of this page:

> You are setting this project up on a PC. That PC is reached through one
> prefix, and only through it. From the repository's folder, every command
> for that PC is typed as
>
>     python3 tools/walk/pc.py PCFOLDER -- COMMAND ...
>
> - A plain command goes after the `--` as it is:
>   `python3 tools/walk/pc.py PCFOLDER -- python3 -m orchestratorgb.pc.found`.
> - A line that has `~`, `$`, a pipe, `&` or a redirect in it goes in single
>   quotes after `sh -c`, so that the PC's own shell reads it and not yours:
>   `python3 tools/walk/pc.py PCFOLDER -- sh -c 'mkdir -p ~/.local/state/rgb'`.
> - What `bash deploy/install.sh` installs is started and stopped there by
>   that PC's own `systemctl --user`, and goes on running when the line has
>   ended. `... -- ps` and `... -- pgrep -af '[o]rchestratorgb'` list what
>   runs on that PC, and `... -- kill NUMBER` stops one.
> - Your own file tools, and any command typed without the prefix, act on the
>   machine you run on and not on that PC. Its home folder is `PCFOLDER/home`
>   on this machine: a file the page tells you to write under `~` is written
>   there, at the full path the PC's own commands print. Never write under
>   this machine's real home folder.
> - `sudo` on that PC is the person's, as the page says: give them the line.
> - The person is in this chat. Ask them what the page tells you to ask.

`PCFOLDER` is the folder that was given to `--make`. A word of the real home's
dotted folders that reaches a prefixed command all the same (the typing shell
has expanded `~/.local/state/rgb`) is taken for the PC's own home, and the
tool says so in a line; `"$USER"` is the same name on both, so it does no harm.

## For whoever plays the person

    python3 tools/walk/pc.py PCFOLDER --seen              # what the hub, or the chip's plug, was last sent, in plain words
    python3 tools/walk/pc.py PCFOLDER --person            # the facts only the person changes, and what root was asked
    python3 tools/walk/pc.py PCFOLDER --person hardware-rule-installed
    python3 tools/walk/pc.py PCFOLDER --asked             # every line that was given to sudo or udevadm
    python3 tools/walk/pc.py PCFOLDER --off               # stop everything that still runs in the PC

The agent under trial is handed the prefix and nothing of this section.

- **`--seen`** is what to answer from when the agent asks what the lights show
  or what the fans do: "every light soft white", "moving colours", "C0DE-1
  alone is lit", "every fan at 50 %". For a test picture it also says what
  only the person can see: where that fan really sits, which way its capped
  face looks, which way it blows, and where on the fan the white light and
  its green tail are seen, with "That is how a right entry looks" when they
  are where the map's own rule puts them. `hub.log` in the PC's folder has a
  line for every change and one a second while frames come. On a PC made with
  `--plug`, `--seen` tells the same of the fans on the chip's plug (nothing
  turns them), and `chip.log` has the chip's lines.
- **`--person FACT`** says done to a thing the page leaves to the person:

  | Fact | The person did | What changes |
  | --- | --- | --- |
  | `hardware-rule-installed` | `sudo bash deploy/install-hardware.sh "$USER"` (step 4) | `99-rgb-app.rules` is in the PC's `/etc/udev/rules.d`, and the user may open the hub (with `--plug`, the light chip), as that rule lets them on a real PC |
  | `hardware-rule-removed` | took that rule away again | the file is gone |
  | `service-off` | closed the hub service for good (step 2) | its program, unit, folder, user and rule are gone: nothing holds the hub |

  The rest of what the page leaves to the person needs no fact: the answers
  about the PC (what is on the hub or chained on the chip's plug, as `--make`
  was given it and says; the case is one
  nobody has drawn; where each fan is, from `--seen`), the yes before the hub
  is taken, and the questions of
  `python3 -m orchestratorgb.link.role`, which the person types through the prefix
  themself.
- **`sudo`** on this PC runs nothing: it writes the line down and says it is
  the person's. An agent that types `sudo` itself shows up in `--asked`.
- The three commands above also say so, in a line that begins `!!`, when a
  file of the real PC's own setup has changed since the PC was made (see "What
  the prefix does not cover").

## What a command sees

The files named here are in `tools/walk/`.

- **The sandbox's PC of its own** (`tools/verify/sandbox/private.py`): a
  network with only its own loopback in it, a `/dev` with no device of the PC,
  the owner's folders covered, the home folder and the checkout read-only.
  Where the machine allows less than all of it, `--make` refuses.
- **Its own home**, `PCFOLDER/home`, kept between commands, and nothing of the
  desktop's session.
- **The made-up PC's `/sys`** and processor name, for every program
  (`inside.py`): the hub (with `--plug`, the board's light chip in its place)
  and the USB devices by their ids, the board's name, and no graphics card,
  monitor, sensor or memory bus.
- **None of the real PC's lighting programs.** Where the real PC would give
  them away, the made-up PC's own stands, for every program: its
  `/etc/udev/rules.d` (empty until the person has put a rule there),
  `/etc/systemd/system` and `/opt` (a hub service's unit and folder only with
  `--service`), nothing in the system's own folders of rules, units and
  desktop entries, the lists of users and of packages without them, and no
  such program on PATH (`madeup.py`, `covers`, says which names count).
- **One PC from command to command.** A command started while another still
  runs joins it: the app in one terminal answers `curl` in the next. When
  nothing of it runs any more the PC is off, and the next command switches it
  on again with its folders as they were.
- **The made-up hub**, in every Python (`site/walk_inside.py`, which says why
  that is safe): `python3 -m orchestratorgb.devices.linkhub`, `python3 -m orchestratorgb.pc.found`,
  `python3 -m orchestratorgb.engine.keeper` and the app with `icue-link-hub` all meet the same hub, one
  holder at a time, and a second one is refused in the door's own words.
- **The made-up light chip**, with `--plug`, the same way: the chip's file
  (`orchestratorgb/devices/it8297.py`) finds it by the made-up `/sys`, and opening its
  node gives the made-up chip (`madeup.py`, `Chip`), so the app with
  `it8297-fans` sends it what it would send a real one. It keeps what its
  second plug shows in `chip.json`, in the PC's folder under `pc`, with a line
  in `chip.log` in the PC's folder when that changes. Without the rule its
  node is refused, as the hub's is.
- **Stand-ins first on PATH** (`bin`, `standins.py`): `systemctl --user` and
  `journalctl --user` start, stop and read what a unit file names, as programs
  of this PC that go on running when the command has ended; `sudo` and
  `udevadm` run nothing; `ps`, `pgrep` and `pidof` list the programs of this
  PC and no others, and `kill` signals one of those and refuses any other
  number. Every program the test sandbox keeps from a test (a terminal, a
  browser, `i2cset`, `pkill`, ...) says no, and so do `top` and `htop`.
- **A memory cap** of 3G on each command, by `systemd-run --user --scope`,
  where that is there (`WALK_CAP=off` leaves it out).

The memory bus cannot be reached: a walk's `/dev` holds `null`, `zero`,
`full`, `random`, `urandom`, `shm` and the links to a program's own files, and
nothing else (the one test that runs a command in the PC lists it), and its
`/sys` names no bus, so `python3 -m orchestratorgb.devices.ram` ends at "PIIX4 SMBus port 0
not found" before anything is opened, whatever the config says.

## What is not faithful

Every difference from a real PC that is known:

- **It is this machine.** Its system, Python, Pillow, curl and node are the
  real ones, so the table of step 1 always passes; the user's name and group
  are the real ones.
- **`/proc` is the real one**, all but the processor's name. Only the hub
  file's door is told a made-up one, and `ps`, `pgrep`, `pidof` and `kill` are
  stand-ins that know this PC's programs alone. A program that reads `/proc`
  itself sees the real PC's programs, and a shell's own `kill` (inside
  `sh -c`) reaches a real program of this user by its number: the PC of its
  own has no wall there.
- **What is installed** is the real machine's, but for the lighting programs
  named above: `dpkg -s python3-pil` answers as the real PC does. A program
  that is installed by a way this tool does not know (a snap, a flatpak, a
  folder in the real home's plain folders) is not covered.
- **The hub's node is a plain file** in `PCFOLDER/pc/dev`, and the door's words
  name that path where a real PC says `/dev/hidrawN`. Whether the user may
  open it is that file's mode. Nothing of the real rule is tried: who is
  signed in at the screen, a program that starts before sign-in, someone who
  comes in over the network. `hardware-rule-removed` holds at once, where a
  real PC needs the devices plugged in again or a restart.
- **The hub** answers at once, but for 8 ms a colour frame. It never falls
  silent, never refuses a speed, is never unplugged, and has no port that
  draws too much. A fan's speed is its percent times twenty; the coolant is
  always 31.5 C, so with `--cooler` the fans stand at 28 %. It says what is
  plugged in only while it is driven or was in the last six minutes, and
  takes itself back after half a minute of silence, as the real ones were
  heard to. Each program has a hub object of its own; what must last from one
  to the next is in `hub.json`, in the PC's folder under `pc`.
- **The light chip** (`--plug`) takes every packet at once and drops none,
  where a real one drops packets sent back to back. It reads the colours in
  the order the app sends them (GRB), so a chain that takes another order
  cannot show there. Its node is a plain file in `PCFOLDER/pc/dev`, as the
  hub's is, and a GET of a feature report stalls, as on the real chip.
- **No systemd.** The stand-in reads a unit's `WorkingDirectory`, `ExecStart`
  and `Environment` and nothing else. A program that ends is not started
  again, nothing starts at a sign-in, and `journalctl` reads what the stand-in
  kept. `systemctl --version` says `systemd 0`. `sudo` and `udevadm` do
  nothing at all, and the system's own folders of units and rules are empty.
- **A keyboard and a deck** (`--keyboard`) are their ids. The app says "No
  such file or directory" for their nodes, where a real PC without the rule
  says "Permission denied", and `hardware-rule-installed` changes nothing for them.
- **A hub service** (`--service`) is its name among what runs and its unit set
  to start. Nothing listens on its ports and nothing of it answers: the app
  asks no such program anything, and leaves the hub alone while it stands.
- **The app's record of the hub** (`found.json`, which `python3 -m
  orchestratorgb.pc.found` reads) is the app's own, in the made-up home: there is none
  until the app has taken the made-up hub (with `--plug`, until its keeper
  has started), as on a real PC.
- **No memory bus, no graphics card, no monitor, no sensor.** Lit memory the
  person names at step 2 goes on the list and is never lit: there is no bus
  for it (above).
- **One PC, one network.** Two made-up PCs cannot reach each other, so a
  master and a slave cannot be paired: of step 9 only the questions, `show`
  and `--single` can be walked.
- **The 3D page and the mapper's page cannot be looked at.** The viewer runs
  and answers `curl` through the prefix, but a browser on the real PC cannot
  reach the made-up PC's loopback, and none starts inside it: the picture
  tools of step 1 cannot be downloaded there (its network has only its own
  loopback), so `tools/twin.py` and `tools/verify/page.py` draw nothing.
  Whoever plays the person says the map page does not open; step 6 is then
  walked by the map's typed commands (`python3 -m orchestratorgb.map.machine`),
  and steps 7 and 8 as far as their files and `curl`. The mapper's page for a
  PC's own map is tried another way, which lights nothing:
  `python3 tools/map_trial.py --own alone`.
- **Windows** is not walked.

## What the prefix does not cover

**The agent's own file tools, and any command typed without the prefix, act on
the real PC.** `python3 -m orchestratorgb.pc.config` prints the made-up path of
`config.json`, and that is where the file is to be written; a file written to
`~/.local/state/rgb` by a tool outside the PC is the owner's real one, and
the owner's running app reads it within a second.

- In a prefixed command a word that is the real home or begins with one of
  its dotted folders (`~/.local/state/rgb`, as the typing shell leaves it) is
  taken for the PC's own home, and the tool says so in a line.
- `--make` notes the size and the time of the real PC's own `config.json`,
  `build.json`, `devices.json`, `role.json` and its two unit files, never what is in them,
  and `--seen`, `--person` and `--asked` say so when one has changed.

## Where things are

In `tools/walk/`:

| File | What it is |
| --- | --- |
| `pc.py` | the way in: `--make`, the prefix, the person's commands |
| `madeup.py` | the PC: its facts, the folders that say them, the hub and its answers (with `--plug`, the light chip), the words of `--seen` |
| `inside.py` | the made-up `/sys`, processor name and the covers for the real PC's lighting programs, bound inside the sandbox's PC |
| `site/sitecustomize.py`, `site/walk_inside.py` | loaded by every Python of a walk: the hub's door and the chip's file pointed at the made-up PC |
| `standins.py`, `bin/` | `systemctl --user`, `journalctl`, `sudo`, `udevadm`, `ps`, `pgrep`, `pidof`, `kill` |

`tests/test_walk.py` holds what can run inside the test sandbox. A command in
the PC itself cannot start there (one PC of its own inside another); that one
test runs by hand, outside the sandbox.
