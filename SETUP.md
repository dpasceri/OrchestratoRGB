# Setting OrchestratoRGB up on a PC

This page is for an agent. A person has told you something like "get this project and
set it up on my PC". Read the page to its end before you run anything. Where a step has
you change the project's code (a case, a part, a drawing, a theme), read
[AGENTS.md](AGENTS.md)'s top, "One project" and "Checking" first.

## Where this goes

1. Find what is there.
2. Talk to it, with what the project has.
3. Map it and render it: the map says where every light is, the render is the 3D copy
   of the PC and its desk.
4. Make a theme from the map and the render, and judge it on the real PC.

The map is made two ways. Things that sit in fixed spots, like fans in a case, are
measured, and the 3D copy follows from the numbers. Things that are described, like a
mouse "on the left of the pad", are drawn from the person's words, they check the
picture, and the spots of their lights are read off the drawing. The 3D copy and the map
of the lights are one map, so every fan's place and the way it faces must be right.

## How to work

- Go in order. Ask one question at a time, in plain words, in the chat, and wait for the
  answer.
- What a command reads off the PC, take as it is. The rest is the person's word.
- Run every command from the checkout's folder, as the person's own user. A line for
  admin is the person's to run, in a terminal of their own: give them `cd` and the
  checkout's full path first (`pwd` prints it), then the line, and say what it does.
- A setup that was broken off goes on where it stopped: `python3 -m orchestratorgb.pc.config`
  says what this PC's list holds.
- A command marked *tried* ran on a made-up PC (`tools/walk`) and did what the step
  says; one with no mark has not been tried there.

## The rules that stay

- **The PIN** that links two PCs is never asked for, read or typed by you, and you open
  no file with `key` or `pin` in its name. If the person pastes one into the chat, tell
  them to change it (`python3 -m orchestratorgb.link.role pin --new`).
- **Admin lines and passwords** are the person's. You never run anything as root and
  never type a password.
- **The line between PCs** (`beat.py`, `beatlink.py`, `pair.py`, `role.py`, `leading.py`,
  `map_order.py`) is never loosened to get a setup through.
- **Nothing private** goes into the project or the person's fork: no address, serial
  number, key, PIN or name.
- Fans and pumps never go to zero.

## 0. Get the project

Get the repository into the person's home folder with git, and leave it there: the
app's services run from that folder (if it ever moves, step 5's installer is run
again). Where it is on the PC already, use it where it is.

## 1. Programs

| Needed | Ask the PC | It must say |
| --- | --- | --- |
| Linux | `uname -sr` (*tried*) | `Linux` and a version. Windows: the part at the end. macOS is not written for |
| systemd, which starts the app at sign-in | `systemctl --version` (*tried* on a stand-in) | a first line that begins `systemd` |
| Python 3.11 or newer | `/usr/bin/python3 --version` (*tried*) | `Python 3.11` or more |
| Pillow 10, 11 or 12 | `/usr/bin/python3 -c "import PIL; print(PIL.__version__)"` (*tried*) | a version from 10 to 12 |
| curl, to ask the app | `curl --version` (*tried*) | any |
| node 20 or newer, for the pictures you look at | `node --version` (*tried*) | `v20` or more |

`/usr/bin/python3` is the one that counts: the start at sign-in runs it. On Debian and
Ubuntu its Pillow is the package `python3-pil`. A missing package is installed by the
person's admin line; where the system's own node is older than 20, it comes from
nodejs.org.

Then put the picture tools in place, without asking: playwright-core and Chromium, in
the PC's own folder, about 420 MB:

    python3 -m orchestratorgb.pc.pictures install
    python3 -m orchestratorgb.pc.pictures             # whether both are there

(*the download not tried*; the rest *tried* on made-up folders.) Where the PC cannot
download them, say so in a line and go on: only the pictures you look at need them
(steps 7 and 8).

## 2. What's there

    python3 -m orchestratorgb.pc.found

*Tried.* It only looks: it opens no device and asks no program. It prints a line for
every part the project can light; then, where one is plugged in, the devices it knows by
name that nobody has added yet; then every thing the 3D page can only draw: each
`found`, `not found` or `your word`, with the reason. It ends with the lines for the
list (step 3) and for the 3D file (step 7).

Then, in the chat, one at a time:

1. Tell the person what it found, in their words: "I see a Corsair iCUE LINK fan hub and
   a GALLEON 100 SD keyboard." A hub is a `your word` line: "It is plugged in. I take
   nothing over without your yes."
2. "Is another program installed that sets lights or fan speeds? iCUE, OpenRGB, your
   motherboard maker's tool, OpenLinkHub?" Two programs on one device make it flash.
   Any such program is removed for good before you go on; the person does that, or
   tells you to.
3. "Which case is your PC in? The maker and the model." `python3 -m orchestratorgb.map.machine
   cases` lists the cases the project has (*tried*). Where theirs is one, set it:
   `python3 -m orchestratorgb.map.machine case NAME` (*tried*). Where it is not, make its
   spots for a fan now, from the maker's own numbers ([docs/ADDING.md](docs/ADDING.md),
   "A case"), with the sizes each spot takes, and set it. A case with no name and no
   numbers is set to `plain`: its spots are on the right sides and in the right order,
   not at the case's own millimetres, which the map and the themes can work with.
4. "What else lights up, on your PC or anywhere at home, that you'd like to play with?"
   A device the look knows by name and nobody has added, or anything the person names,
   is a part like any other: find out what it is, use the project's module where there
   is one ([docs/PARTS.md](docs/PARTS.md); `python3 -m orchestratorgb.modules` lists them),
   else look up how it is spoken to or work it out, and add it
   ([docs/ADDING.md](docs/ADDING.md)). Lit memory sticks are such a part.
5. For each `your word` line that names step 2, one plain question, unless item 4's
   answer settled it. The board's light chip: "Is anything plugged straight into your
   motherboard's light plugs: a light strip, fans?" For fans chained there: which ones,
   nearest the plug first, with each one's lights and size (its maker says). (The hub's
   line is asked at step 4; the monitor's, the palm rest's and the antenna's at step 7.)
6. Before these go in the list, say the catch and take the yes or no:
   - the GALLEON's built-in deck: its keys act; one key opens a page that picks a theme; one key
     fills the monitor with a picture until it is pressed again, and the key to its
     left puts the monitor to sleep;
   - the NIGHTSWORD mouse: while the app lights it, its DPI and sniper buttons do
     nothing (everything else works as ever). A no leaves it out.

Tell the person once, plainly: the project has run on the two PCs it was built on, and
on no other yet.

`twelve-fans` and `icue-link-psu` are made for one layout of twelve fans; on a new PC
they read `not found`: go by `icue-link-hub`. `card-fans` was made for one PC: leave
it out.

## 3. The list

    python3 -m orchestratorgb.pc.config            # where the file is, and what it says now
    python3 -m orchestratorgb.pc.config check      # whether it is right

*Both tried.* The list is `config.json` in the PC's own folder (`~/.local/state/rgb`),
never in git: what the app may open and light. Make the folder if it is not there. Write
it from step 2:

| Part | What it is |
| --- | --- |
| `parts` | the parts the person said yes to, by the names the look printed |
| `ram` | for lit memory sticks: their kind, the board's name and their two places, as you worked them out (`python3 -m orchestratorgb.devices.ram` prints the board's name and the memory bus, and opens nothing). The memory bus is not in step 4's rule: the person's user must be in the group that has it (`i2c` on Debian and Ubuntu: `sudo usermod -aG i2c "$USER"`, which holds from their next sign-in; the kernel's `i2c-dev` module makes the bus's file; [docs/HARDWARE.md](docs/HARDWARE.md) says more) |
| `chain` | for fans chained on the board's light plug (`it8297-fans`): each fan's lights and size, nearest the plug first: `[{"lights": 24, "size": 120}, {"lights": 24, "size": 120}]` |
| `launchers` | what the deck's three keys of its second row open: only if the person asks |

    {"parts": ["galleon-100-sd", "st100-rgb"]}

`check` says what is wrong, a line each, and `right` when it is. Mend the file until it
is. The hub goes in at step 4.

## 4. Let the app open your devices

With a hub, first ask, one at a time: "Is a liquid cooler plugged into the hub, or only
fans?" and "How many fans are on it?" Keep both answers for step 5. Then tell the person
what changes and get a plain yes: the app runs the hub's fans and its pump from now on,
never to zero; when the app stops, the hub runs itself again.

Then one admin line: it lets this user open every device the app can light, the hub
included. Show it first:

    bash deploy/install-hardware.sh --print "$USER"      # the rule, printed; nothing is changed (tried)
    sudo bash deploy/install-hardware.sh "$USER"         # the person's line, from the checkout's folder

It gives the devices to the user's own group (`id -gn`): other people in that group can
light them too. Then `python3 -m orchestratorgb.pc.found` again: no line says "this user
may not open" (*tried*). Add `icue-link-hub` to `parts` and run `check`.

## 5. Turn it on

Ask first: "It will start now, and by itself each time you sign in. OK?" Go on only
on their yes. Say "I'm turning it on now", then:

    bash deploy/install.sh

It puts two user services in place (`rgb-app`, `rgb-viewer`), starts them now and at
every sign-in, and prints "RGB app active." (*tried* with a stand-in for systemd). Tell
the person how to turn it off: `systemctl --user stop rgb-viewer rgb-app` (not by killing
it: a hub left by a killed app takes itself back only after half a minute).

Read the app's own report:

    curl -s http://127.0.0.1:27600/health
    curl -s http://127.0.0.1:27600/v1/lighting
    curl -s http://127.0.0.1:27600/v1/own                 # with a hub, or fans on the board's plug
    tail -n 20 ~/.local/state/rgb/keeper.log               # with a hub, or fans on the board's plug

*All tried.* `/health` says `"status": "ok"` and a count of frames that grows (where the
app turns no case fan itself, its `fan_control` reads `unavailable`: a hub's fans are
under `/v1/own`; fans on the board's plug get their lights from the app, not their
speed). In `/v1/lighting` each light's `observed.status` is `ok`, or `unavailable`
with its `reason`: read that reason to the person. Two things to hold against what the
person said:
- the `taken:` line counts a hub's fans: as many as they said? If not, ask them to count
  again;
- fans on the board's plug: `/v1/own` lists each one of the chain (`8297-1` is the one
  nearest the plug) and says `"live": true`, and the log names the plug's fans and
  lights. Where it does not, the log or the look says why;
- where they said a liquid cooler is on the hub, the log names its pump. If it does not,
  or the log says a device "has a kind this program has never heard of", stop the app,
  add that kind ([docs/ADDING.md](docs/ADDING.md)), and start it again.

Then ask once: "Is everything lit?" Where something is not, its reason above, or
`journalctl --user -u rgb-app`, says why.

## 6. Map

Where every fan sits, whatever it is plugged into: fans on a hub and fans on the board's
light plug are mapped the same way. If you are not sure the map page fits this PC (a fan
size or kind it does not offer, a plug the project does not drive yet, a spot the case
has), ask once and fit the tool first ([docs/ADDING.md](docs/ADDING.md)).

Tell the person to open `http://127.0.0.1:27602/map` in a browser on that PC (with no
browser there, map by commands: [docs/VIEWER.md](docs/VIEWER.md), "By commands, for an
agent with no browser"). For each fan:

1. Click it in the list. On the real PC it shows one white light with a short green
   tail, and every other light goes dark.
2. Click its spot in the drawing. Then `Intake` or `Exhaust`, and a hub's fan's size (a
   fan on the board's plug has its size from the chain).
3. Press `Turn the lights` until the real fan looks like the drawn one. If the tail is on
   the other side, press `Tail is on the wrong side`.
4. The next fan. At the end, `Back to the theme`.

Every click is written at once (`devices.json` in the PC's folder). When they are done,
read it: `python3 -m orchestratorgb.map.machine show` (*tried*). Every fan needs a spot
and `intake` or `exhaust`. Fans of one model line up with each other a quarter turn
apart: ask the person to look again at one that does not. What they see stands. On the
board's plug, a test that lights part of two fans, or a fan that is not lit all the way
round, means the `chain` is wrong (the order, or a fan's count of lights): mend it, restart
the app (`systemctl --user restart rgb-app rgb-viewer`), and map those fans again.

## 7. Render

The 3D copy of the PC and its desk, at `http://127.0.0.1:27602/case`. The fans are
there already, where the map put them. It is looked at from both sides: the themes are
designed from it (step 8), and the person holds it against their real desk and lights.

Ask once, then work: what stands on the desk, where, and which way it faces, in plain
words ("the stand is left of the case, its logo toward me"); which slot each graphics
card the look found is in, where the PC does not say; and the questions the look's
`your word` lines leave for step 7 (the monitor, the palm rest, the antenna). Where the
person has not decided where a thing stands, its spot waits for them (a spot is never
guessed), and so does designing the themes around it; its drawing need not wait. Then
draw everything:
- what the project has drawn, used as it is (`python3 -m orchestratorgb.modules`);
- what it has not, drawn by you, each part as a file of its own, from its maker's
  manual, published dimensions and product photos, and the person's ruler for what
  nobody publishes ([docs/ADDING.md](docs/ADDING.md), "A drawing of a part", says how
  and when it is done): the board, the memory and the cards from the real parts'
  manuals and pictures, the case from its maker's drawings (a case's drawing says
  where its board sits); where the page cannot place a thing as it stands, a PC on the
  floor say, fit the tool;
- what the page draws (`drawn`, the line the look printed for it), where each thing
  stands and what it is called, in `build.json` beside the list:

      python3 -m orchestratorgb.pc.build sample      # the sample, to start from
      python3 -m orchestratorgb.pc.build             # "whole" when the file is right

  (*both tried*). The app and the page read it when they start: `systemctl --user restart rgb-app rgb-viewer`.

Look at it yourself first, as a person would, and mend what is off:

    python3 tools/verify/page.py shoot --url http://127.0.0.1:27602/case --out DIR

It draws every tab with the picture tools of step 1; a browser of your own may have no WebGL,
and the page then says it could not start the 3D view. Then show the person, and ask
them to hold it against their desk: where each thing stands, which way it faces, and
each lit part's lights where they see them on the real one. They say what is wrong; you
mend it; again, until they say it is right. With no picture tools and no browser on that
PC, say so: the render waits until it can be seen. Once it is right, `python3
tools/twin.py map` reads off it where every light is drawn: step 8 designs from that.

## 8. Theme

The three themes, for the person to see on the real PC and pick from:
- `ember`: a wood fire; coals low in the case, flames up the fans, one slow breath over
  all of it;
- `beads`: drops of colour, teal and pink, that gather at the lowest lights, swell, let
  go and fall;
- `firefly`: a summer night; fireflies that blink each by itself, fall into step and
  drift apart.

    curl -s -X PUT http://127.0.0.1:27600/v1/controls -H 'Content-Type: application/json' -d '{"scene":"ember"}'

*Tried.* That one call is all a remote does: a theme, with `brightness_percent` the
brightness when the person asks for it, and with `fan_percent` the fans' speed
([docs/API.md](docs/API.md)). Whatever the person wants
to control it from is built on it.

A new theme, where the person wants one of their own: make it from the map (`python3 tools/twin.py map` says where every light
is), check it on the copy (`python3 tools/twin.py look PAINT.json --out DIR`), then play
it on the real PC. The person judges it there; change it until they like it. The files
go where [docs/ADDING.md](docs/ADDING.md), "A theme", says. The copy is a preview: if the
person says the real light looks different, go by the real PC.

## 9. Link more PCs

A PC on its own needs nothing here. PCs that keep one show together: one is the master,
the others its slaves. Both need Python 3.13 or newer, and both work from the person's
own fork of the project on GitHub: make it now and point each PC's checkout at it (git
is the agents' work; the person signs in once on each PC). What is pulled from the fork is
code the app will run: an agent pulls on purpose, reads what changed, and only then
restarts the app.

Set the master up first. The person runs the questions themself, in a terminal of their
own that you cannot read:

    python3 -m orchestratorgb.link.role

A master picks a PIN of six digits there; a slave is asked for its master's. Then the
slave waits ten minutes, and the person opens pair mode on the master:
`python3 -m orchestratorgb.link.role pair`. `python3 -m orchestratorgb.link.role show`
says how a PC is set up (*tried*). A slave with more than one network is told to say
which address to listen on: the person runs the questions again with `--bind <address>`.
`python3 -m orchestratorgb.link.role --single` puts a PC back on its own.

What follows the master is what is on a slave's own map (its hubs' devices, the fans on
its board's plug); its other lights play its own theme. Each PC maps itself (step 6 on that PC); the master's 3D page does not draw a new
slave yet.

## 10. The fun facts page

    python3 tools/funfacts.py --fast

*Tried.* The person sees what got done: their lights, their fans, the theme, how fast it
runs, and the project's numbers. You read the same page and check it is healthy: the app
answers, the lights' frames keep coming, every fan is mapped, and every part shows up
and is reached (its lights `ok` in `/v1/lighting`: the page counts a part's lights
whether or not they are reached). In a
terminal of their own, without `--fast`, they see it drawn line by line.

## On Windows

To be determined. The app has never run on Windows, and of the parts only the hub can be
found there. What is known today, as it stood:

- What has run on Windows is one part of it, the keeper, as a program by itself. Every
  line here is *not tried*.
- **The project** goes in the user's own folder (`%USERPROFILE%`).
- Read `python3` as `.venv\Scripts\python.exe`, and `curl` as `curl.exe`.
- **Programs:** Windows 10 or 11 (`ver`). A PC has been set up like this
  ([docs/windows/setup.md](docs/windows/setup.md)): Python from python.org for this
  user, then, in the checkout, `py -m venv .venv` and
  `.venv\Scripts\python.exe -m pip install "Pillow>=10,<13"`. Ask before you install
  anything.
- **What's there:** the look reads almost nothing (there is no `/sys`), says so line by
  line, and still ends well. Of the parts only the hub can be found.
- **The list** is in `%LOCALAPPDATA%\rgb-hardware`. `launchers` is not for Windows.
- **The hub:** iCUE must be closed for good, its background services too
  ([docs/windows/hub.md](docs/windows/hub.md), "Part 1: iCUE quit", is how one
  Windows PC did it, and [docs/windows/removal.md](docs/windows/removal.md) how iCUE comes
  off for good). No admin line is needed for the hub.
- **Turn it on:** before any task, start the app once by hand with a list that names no
  part, and see that it answers `/health` and ends when it is stopped, with nothing left
  running ([docs/windows/hub.md](docs/windows/hub.md), "The app with `icue-link-hub`: what a
  first real try must see", "On Windows"). Nothing in the project makes the start at
  sign-in. The keeper has been started from a task of Windows' own Task Scheduler; one
  like it for the app, in PowerShell, in the checkout, as the person's own user:

      $run = New-ScheduledTaskAction -Execute "$PWD\.venv\Scripts\pythonw.exe" -Argument "-m orchestratorgb" -WorkingDirectory "$PWD"
      Register-ScheduledTask -TaskName "OrchestratoRGB" -Action $run -Trigger (New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME")
      Start-ScheduledTask -TaskName "OrchestratoRGB"       # start it now
      Stop-ScheduledTask -TaskName "OrchestratoRGB"        # stop it

  Stopping the task ends the app outright, so nothing is handed back: a hub takes
  itself back after half a minute. What the app says is not kept when it runs this way;
  `keeper.log` still is. That task does not start the 3D page's server.
- **Theme:** in PowerShell the line is
  `Invoke-RestMethod -Method Put -Uri http://127.0.0.1:27600/v1/controls -ContentType 'application/json' -Body '{"scene":"ember"}'`.
- **Link more PCs:** a Windows slave listens on one port, 27610, for its one master.
  Its firewall rule is
  `powershell -ExecutionPolicy Bypass -File tools\windows\allow-beat.ps1 -Leader <the master's address> -Show`:
  with `-Show` it says what it would make and makes nothing; without it, Windows asks
  the person for permission (seen on one Windows PC). It comes off with
  `powershell -ExecutionPolicy Bypass -File tools\windows\forbid-beat.ps1`. A Windows
  slave cannot map itself yet: it runs only the keeper, which has no map page.
- **Stopping it:** `Stop-ScheduledTask -TaskName "OrchestratoRGB"`, and
  `Start-ScheduledTask -TaskName "OrchestratoRGB"`; for good,
  `Unregister-ScheduledTask -TaskName "OrchestratoRGB" -Confirm:$false`. The PC's own
  folder is `%LOCALAPPDATA%\rgb-hardware`; the Python packages are in `.venv`.
