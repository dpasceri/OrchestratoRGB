# The pages of OrchestratoRGB

Every page of the project, grouped by what a reader comes for, with a line on what each one holds.

## Start here

- [README.md](../README.md): the front page. What the project is, how an agent puts it on a PC, the tools it is made of, and the API in short.
- [SETUP.md](../SETUP.md): for an agent setting the project up on a PC for the first time. Every step in order, and what to ask the person. It is written for Linux, with a short part on Windows at its end.
- [AGENTS.md](../AGENTS.md): for whoever changes the project. What holds for every change, and which page to read before which work.
- [CLAUDE.md](../CLAUDE.md): where Claude Code starts. It sends a setup to SETUP.md and a change to AGENTS.md.

## The parts, and adding one

- [PARTS.md](PARTS.md): every module the project has (device drivers, kinds of fan and case, drawings, themes, the deck's pages, the screen saver's scenes, the cooler screen's pictures), its file, and how sure each one is. The place to see whether a PC's parts are covered.
- [ADDING.md](ADDING.md): for a PC with a part the project does not know yet. How a device, a case, a theme's look or a drawing is added, and where each goes.
- [HARDWARE.md](HARDWARE.md): which program may write to each device and when, what each device can and cannot take, and the rule file that lets the app open its devices from boot.
- [windows/hub.md](windows/hub.md): how the project's own hub file finds, speaks to and hands back an iCUE LINK hub, on Windows and on Linux, and what a first try on a real hub must see.
- [windows/limits.md](windows/limits.md): what an iCUE LINK System Hub's ports may carry, what a frame costs it, and how it hangs on USB.
- [psu-telemetry/README.md](psu-telemetry/README.md): how the HX1500i SHIFT power supply's readings are checked, and the dropout of its own sensors.

## How the app works

- [ENGINE.md](ENGINE.md): the engine's modules, each with what it does.
- [MULTI_MACHINE.md](MULTI_MACHINE.md): how more than one PC keeps one show: master and slave, the beat, what may cross the network, the map of the lights and the mapper.
- [ANYONES_PC.md](ANYONES_PC.md): how the project is laid out to run on anyone's PC (a PC's own config and build, the shelf of parts, the keeper), the one app with no second program beside it, and what is swept before a repository goes public.
- [THEMES.md](THEMES.md): for whoever designs a theme or changes one. What a designer is shown first, how a theme is reworked beside the one an owner has, the three looks, and what every look keeps.
- [DECK.md](DECK.md): the deck's number pad, its dictation page, its wallpaper page, its fans' dial and Tornado Mode, and what holds for whoever changes one.
- [TIMEWARP.md](TIMEWARP.md): what the fans' Time Warp can and cannot do, how a scene asks for it, and the deck's Time Warp page.
- [SCREENSAVER.md](SCREENSAVER.md): the screen saver. What holds for whoever changes it, how it reaches the screen, how it holds the keyboard, and how a scene is written, measured and reworked.

## The API and the 3D page

- [API.md](API.md): the app's local JSON API. Every route with examples, and how commands and connections behave.
- [VIEWER.md](VIEWER.md): the viewer's three pages (the fan layout editor, the 3D page and the mapper) and how each is used, then what holds for whoever changes the 3D page: what Home Assistant shows, what the page draws, its tabs and its look.
- [VIEWER_API.md](VIEWER_API.md): the viewer's API. Its routes, the lighting stream and what other programs may rely on in it, what the page draws, pressing the drawn deck, the mapper, and the page inside Home Assistant.
- [psu-telemetry/INTEGRATION.md](psu-telemetry/INTEGRATION.md): for a program that reads the power supply's watts. The file and the route, their fields, and how to read them.

## On a PC running Windows

- [WINDOWS.md](WINDOWS.md): for an agent working on a PC running Windows. The rules there, and the steps from measuring iCUE to taking it off and running the keeper in its place.
- [windows/setup.md](windows/setup.md): what Windows needs installed, how the tests run there, and how the PC is made ready and paired as a slave.
- [windows/baseline.md](windows/baseline.md): how iCUE's numbers are taken while it still runs, and what is known of iCUE from doing it.
- [windows/removal.md](windows/removal.md): how iCUE is taken off, how to see that nothing of it is left, and how it comes back.
- [windows/ours.md](windows/ours.md): the project's own hub file and keeper measured beside that baseline: the frames' pace, the beat over the wire, and how late the lights are.
- [windows/keeper.md](windows/keeper.md): the keeper, the small program that holds the hubs where the app does not run. Its fans and pump, how it follows a master, and how it starts, stops and is taken out.
- [windows/board.md](windows/board.md): an MSI board's own light on Windows. How it is spoken to and how the keeper lights it.
- [windows/card.md](windows/card.md): an AMD graphics card on Windows, without administrator rights. What can be read of it, its lights, and its fans kept turning at rest.
- [windows/screen.md](windows/screen.md): the cooler's round screen on Windows. What it is, what holds it, and the project's own pictures on it.

## How a change is checked

- [.claude/skills/verify/SKILL.md](../.claude/skills/verify/SKILL.md): how a change is checked before it is committed, cheapest first: every test in a sandbox, old against new, the whole app on fake devices, the 3D page, the live services, and what only a person's eye settles.
- [REVIEW.md](REVIEW.md): for whoever reviews a change. What to look for, most serious first, how to review, and the rules learned from misses.
- [REVIEW_EVAL.md](REVIEW_EVAL.md): past changes of this project, with and without a bug, for trying a reviewer. How the bundles are made and a replay is scored.
- [WALK.md](WALK.md): a made-up PC to walk SETUP.md on from end to end, with nothing of a real PC touched.

## Thanks and makers' marks

- [THANKS.md](../THANKS.md): the other people's work the project is built on and what each gave, the published methods it uses, and its licence.
- [MARKS.md](MARKS.md): every place the project draws or shows another maker's name, logo or mark: the file, what is drawn and whose it is.
