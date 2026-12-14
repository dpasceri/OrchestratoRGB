# Themes and looks

What holds for whoever designs a theme or changes one: what a designer is
shown before a line is written, what a theme is written on and why every part
of it stands by itself, how a theme is reworked beside the one an owner has,
what the three looks are, and what every look keeps. How a theme is
added, file by file, and how a theme made for one desk is kept as a folder of
that PC's own: [ADDING.md](ADDING.md), "A theme". What each theme has:
[PARTS.md](PARTS.md), "Themes and looks". How a look stays in step on more
than one machine: [MULTI_MACHINE.md](MULTI_MACHINE.md), "The timetable rule".
If the code disagrees with a line here, the line is wrong.

## The designer sees the whole render first

- **Whoever designs a theme is shown the whole render first.** On a major
  rework of a theme and on a new theme, the designer has a real view of the
  entire render. The digital copy is good enough to give the high-level
  context; it does not have to be perfect, and the engine dictates the very
  low-level things. This rule is crucial. What it means for anyone, person
  or agent, who makes a new theme or reworks one in a large way:
  - Before a line of the theme is written, the designer knows everything
    that is lit, on every machine: each device, where it sits in the room,
    which way it faces and how it is turned, which way its lights run, and
    what stands beside what. It does not have to be exact. A brief for
    theme work that leaves an agent without this is a faulty brief.
  - **The designer is handed the room itself, three ways, each made by the
    code and none written by hand.** A page about where things are is a
    copy in words, and a written page is weak and goes stale. The map is
    built, so the map is what conveys it:
    1. **The room table: every light as a point, in one list, and every
       screen as a surface beside them.**
       `python3 tools/theme.py room` asks the code and the 3D page where
       every light of both PCs and the desk is, and keeps the answers as one
       table: each light with its place, [x, y, z] in millimetres, all in
       one frame (`orchestratorgb/themes/room.py` says what is in it and
       how a theme reads it). The screens a theme draws a picture on are in
       it too, in the same frame: the monitor's picture along its curve,
       the deck's glass, the round screen on a cooler, each as a grid of
       points from the picture's top left, so that any point of a picture
       has its place in the room as a light has (`room.screens()`, and each
       screen's `at(u, v)`). A picture on a screen and the lights round it
       can then be one thing, worked out from the same places at the same
       moment: the wallpaper's scene is handed the show time and where its
       glass is ([SCREENSAVER.md](SCREENSAVER.md), "Writing a scene":
       `frame.show`, `kit.glass`, `roomAt`), and the deck's glass picture
       the show time ([DECK.md](DECK.md): `panel(t, show)`). It is the
       map itself, joined. The pieces are
       in five places and two frames, each right for what it is for, and a
       designer left to join them does it its own way and then draws by the
       pieces. The table is a copy, right until something on the desk
       moves: the tool says when it was made before that, and the same
       command makes it again. Nobody edits it.
    2. **The bare points.** `python3 tools/theme.py view NAME lights`
       paints the theme on those points and draws no hardware at all (a
       still at each moment asked for and six seconds of film;
       `tools/dots.py` draws them). A fan there is
       thirty-odd points on two rings, in the same millimetres as the
       keyboard beside it and the other PC across the desk; a screen is
       the bare line round its picture, with what the theme shows on it at
       that moment stood there as smaller dots (its wallpaper on the
       monitor's glass, its picture on the deck's), so the lights and the
       screens are judged as one room of points. This is where a
       theme is worked out, with mathematics over places, and where it is
       judged first: what reads as one thing across the points is one thing
       in the room, and what was drawn a device at a time shows as exactly
       that.
    3. **The 3D copy as a canvas.** The designer lights whatever it likes
       on the drawn machines (one fan red, its own theme at second 12) and
       is given pictures back, from the owner's seat and from wherever
       else it asks. That is how it sees what a thing looks like on the
       hardware (what reads from the seat, what a fan's face does to a
       light), the way a person maps a PC's fans with one white light. It
       is the second look, after the points.

    A designer that wants a sketch, a list or notes makes them itself from
    these; nobody chooses its view for it, and no page about where things
    are is to be written for designers. Shown only pictures of the
    hardware, a designer tunes how one device looks, and every fan comes
    out a small picture of its own: that is why the bare points are drawn,
    from the table each time, so they are never older than it.
  - **The view is context. It is not an order to make one whole-scene
    theme.** A designer that is shown the whole picture tends to build one
    coherent thing every single time, and nothing forces that. The best
    scenes probably have a mix: single parts beautiful by themselves, and a
    whole scene as well. So a theme may make single parts beautiful by
    themselves, tie the whole scene into one, or do both, and which is the
    designer's to choose for that theme. A brief must not ask for "one
    coherent scene" as if it were the rule, and whoever judges a theme must
    not mark it down for parts that go their own way.
  - **How a theme reaches its lights is the designer's too.** That nobody
    writes light numbers into a theme by hand is not a rule: it would box a
    designer in. What holds: the engine can tell a theme where every light
    is (`linkmap.py` for the twelve fans, `machine.lights` for a mapped
    machine), so a designer does not have to count lights or know a PC's
    wiring to make something; and a theme is free to speak to one fan, one
    ring or one light outright when its idea wants that.
  - The one thing that does bind comes from keeping machines in step, not
    from taste: what is meant to happen at the same moment on two machines
    takes its colours from the show time ("What every look keeps", below).
    A part that is one machine's own business is not bound by it.
  - **Things that react to each other stay open to a theme, across the
    machines too.** A look that only reads the show time has no memory, so
    "this firefly nudges that one and they fall into step" cannot be
    written that way directly, and there are two ways round it
    (docs/MULTI_MACHINE.md, "Things that react to each other"): write how
    it ends up as a curve of the time, or let the master do the real
    nudging and put its moments on the beat, which the slaves follow and
    never answer back. `themes/firefly/kept.py` does the second on one PC already, for
    its far fireflies, the mouse and the stand. Not built: the beat carries
    no such moments to another PC yet. A designer may ask for either;
    neither is a reason to keep a theme plain.
  - **The monitor is a member that joins when called.** It follows the
    orchestra when it is there, and the theme works without it. That is
    how it stands and how a designer is to treat it: its wallpaper (the
    screen saver) shows only when the owner starts it, follows whichever
    theme the lights play, and no light waits for it, so every theme must
    be whole without the screen. Its scene is handed the show time and
    where its glass stands in the room ([SCREENSAVER.md](SCREENSAVER.md),
    "Writing a scene"), so a moment on the screen can fall with a moment in
    the fans where a theme wants that.
  - **The Corsair logos on the desk are one voice, inside each theme's own
    music.** All the Corsair logos in the room are on one string, playing
    their own game: it shows that they are one, and lets each piece keep
    its own beauty. So in every theme the four logos that light by
    themselves (the middle block of the keyboard's bar, `kb_looks.LOGO`;
    the mouse's palm, `nightsword.LOGO`; the mousepad's hub, `mm700.LOGO`;
    the stand's post, `st100.LOGO`) show the same colour at the same
    moment; what they do is the theme's own, taken from its own clocks and
    moments, never from a clock, timer or schedule of the logos' own (no
    second mechanism, and no play settled ahead of time); it is bold enough
    to read among all the room's lights, where nobody picks up a small
    nuance; and it is found by watching the theme run, not settled on paper
    first. The fans' logos are left out: a QX fan's is lit only by the ring
    that lights its blades. It is in the three themes' new looks
    (`logo_heat` in `themes/ember/look.py`, `logo_bead` in `themes/beads/look.py`,
    the `logo` of `Scene._near` in `themes/firefly/look.py`), with every
    other light shown unchanged; the kept looks do not have it. The four
    stand at equal brightness (beads' `LOGO_TRIM`; in ember and firefly the
    four are one colour).
  - **What of those two stands**, so that nobody takes a plan for a thing
    built:
    - A mapped machine's map can be asked: `machine.lights(found, held)`
      gives every light's place in its case's millimetres, from the map
      its owner made on the mapper's page (docs/MULTI_MACHINE.md, "The
      map"). New themes are built on that kind of map.
    - A PC with `twelve-fans` is not mapped that way. The three kept themes
      paint on `linkmap.py`, a flat sketch of the twelve fans made by hand,
      and the 3D view places the same fans from a layout of its own
      (`fan-layout.json` in the state folder, set on the page). Those are
      two copies, kept in step by hand. They work and the kept themes stand
      on them; this rule asks for no change to them.
    - **The tool for both is `tools/twin.py`** (its top comment is the
      manual). `python3 tools/twin.py map` prints the map as the code holds
      it at that moment: this PC's lights, its own map of the devices on its
      hubs and on the board's light plug (as the app makes it from the PC's
      own folder), and each slave's written-down map, each map drawn by the
      code the 3D view uses, every light with its place; and, read off the
      3D page as it runs, where the page draws each light of this PC (the
      desk's too) and of each mapped PC, in one frame, the page's own
      millimetres. For that it stands the page up in a headless browser, as
      `look` does: run it under a memory cap (AGENTS.md, "Checking").
      `python3 tools/twin.py look PAINT.json --out DIR` shows a painting on
      the real 3D page and takes pictures: any colours on any light of this
      PC, of the devices on its own map and of a slave's devices, one frame
      or many (a theme at second 0, 0.5, 1, ...), from the page's own views.
      It stands up a viewer of its own with nothing behind it but the
      painting: the live page, the app, the PC's devices and the slave are
      not touched or asked. What it takes is colours, not a theme: how a
      designer makes them is the designer's. Nothing turns in it, and the
      monitor stands in the desk view with its glass dark. Both describe
      this PC as its own config and build have it, whatever it has and
      however its devices are plugged in, and say in words where nothing
      of it is mapped yet. The PC that has every part and every drawing
      stands only when asked for by name (`--every-part`), for work on the
      project's own themes, never in place of a PC.
    - This PC keeps its own copy of each slave's map (`leading.Copy`, beside
      that slave's key; a slave tells nothing), so the map can be asked
      while that PC is off.
    - What an owner's eye knows through the real glass (which spot shows
      its lights best, say) is in neither the map nor the 3D copy. That
      reaches a designer only as the owner's own words in the brief.
- Themes are written after every machine and device is set up and mapped:
  that order matters in the flow. Before a machine's looks are designed, the
  designer is given a view of the whole render (the rule above).

## Every part stands by itself

What a theme is written on, and what that is for. It holds for every new
theme and every large rework, and a brief for theme work says it.

- **A theme is written on the room: where its lights and its screens are,
  and the show time.** Every light is a point and every screen a surface in
  one frame (the room table, above), all on one clock. A theme is worked out
  there as mathematics of place and time, and which mathematics is the
  designer's: fields, flows, waves and interference, graphs of which light
  neighbours which, the surfaces the lights lie on, dynamical systems,
  colour worked in a perceptual space, something nobody here has thought
  of. A brief names none of it as the way and rules none of it out. A
  designer that is strong at mathematics is let loose on it: a brief that
  lists the effects to choose from, or hands over the look, boxes it in and
  gets a smaller theme.
- **The map is the means, never the subject.** Once everything in a room
  can be made to do one thing, one thing on everything is what a designer
  reaches for first: a wave through the room, every part timed off it. In
  one theme, at a moment the theme chose, that is fine. As the shape of
  every theme it is one trick shown again and again, and it reads as a
  gimmick. Showing that the parts are connected is a moment a theme may
  have. It is not what a theme is.
- **Every part is whole with the others off.** A theme is seen in many
  states, and most of the time not all of it is there. One PC is off. The
  wallpaper is not showing, because the monitor is being worked on: most of
  a day. The deck is on another page. So each PC by itself, the desk by
  itself, the lights with no screen, and each screen with no lights, is a
  finished thing worth looking at. Nothing waits for a part that may not be
  there, and nothing looks like half of something.
- **Cohesive, not synchronous.** The parts of a theme belong together by
  what they are made of: a subject, a palette, a material, a way of moving.
  They do not have to do the same thing at the same moment, and usually
  they go their own way. Then there are times when two parts are good
  together (both PCs), and times when all of it is (the lights, the
  monitor, the deck's glass, a cooler's screen), where the theme's own idea
  calls for them. How often, and whether at all, is that theme's to decide:
  a theme whose parts never join is as right as one with a moment a minute,
  and no two themes need the same answer.
- **It is judged in each state.** Before a theme is called done its
  designer has looked at each PC alone, the desk alone, the lights with the
  screens dark, and the whole room (`python3 tools/theme.py view NAME
  lights`, whose `--views` picks one PC, the desk or the other PC, and
  whose bare points show the room at once), and each of them holds up.

## A theme is reworked beside the one an owner has

- **A theme is thought again for the whole setup when the setup grows.**
  When enough devices have been added, a theme is thought semi fresh for the
  new structure, keeping its essence; the tendency to rebuild on top of what
  is there, device by device, is to be resisted. So a theme's old code is
  something to read, not a base to bolt the next device onto. **The themes
  an owner has stay live and untouched, and each new one is on trial beside
  its old one** until they have looked. How it is built:
  - One file a theme, `orchestratorgb/themes/<theme>/look.py`, holds both halves. `Look` is
    the theme on a mapped machine (a slave, or a PC with a part of
    `parts.MAPPED`, however its devices are plugged in): handed
    every light with its place, it gives colours from the show time alone
    (`orchestratorgb/themes/rig.py` is where it plugs in, and its top is the contract).
    That machine lights itself through it (`keeper.py`, `see_map`) and a
    master draws that machine on the page through the same code
    (`fan_map.py`, `rows_of`), each through a copy of its own. A theme with
    no Look is the plain picture (`follow.py`), never dark. Every colour of
    every frame of a Look is checked, and a frame it cannot give is the
    plain picture for that frame alone, decided by the frame's show time,
    devices and theme, never by what either copy drew before
    (`rig.Machine.row`). So with the same code and the same map the page
    falls back where the real lights do; what can still differ is in
    docs/MULTI_MACHINE.md ("A Look that fails"). The brightness, the fade
    between themes, Time Warp's colour and its hold on the theme's picture
    stay `follow.py`'s for every look.
  - `Scene` is the theme on a PC with `twelve-fans`, an engine scene like
    those in `anims.py`. What must fall together with the other machine
    takes its time from `Frame.show`, the show time of the frame: the app
    makes one show clock (`beat.ShowClock`) and hands it to the engine and
    to the beat.
  - The trial: `python3 -m orchestratorgb.themes.rig` says which themes show their new
    look here, `... new` and `... kept` (with or without a theme's name)
    turn them. The running app sees it within a second and fades as between
    themes; nothing restarts. The choice is a file in the state folder
    (`looks.json`). A new look that ever fails gives way to the kept theme
    in that same frame and is written down as failed, so a restart does not
    try it again (`engine.Guarded`). Failing is any of: raising; drawing what
    is not a light (a list of the wrong length, a colour not three finite
    numbers) or a Time Warp no fan can be sent; its palette failing where
    the deck's screen asks it; its file not loading, or the look not being
    made; also while a switch fades it out (each of these, unguarded, crashes
    the app into the same look on every restart). Whoever mends one says
    `new` again: when the trial turns a theme new, the app reads its file
    again if it has changed (`rig.scene_class`), so the mended look is tried
    without a restart. Nothing else loads a changed file into the running
    app (a theme key does not), and the theme's Look for a slave and its
    cooler screen's picker wait for a restart. A slave is not asked: it
    shows a theme's Look whenever its copy of the code has one.
  - The three looks, each its theme's essence for the whole setup:
    - Ember (`themes/ember/look.py`, written on the room: its timetable is
      `field.py`, its fire `fire.py`): two hearths in one room, each a fire
      of its own. By place: low fans the coal bed, stacked fans flames, flat
      top fans the chimney, the lone rear fan the flue; a mapped PC's card
      a row of coals, its cooler the heart; the desk a banked grate, with a
      seam between the keys and two threads of updraught up the wall. Each
      hearth breathes by its own bellows and roars in its own time (a
      roar's start is read off the show time with `hashf`, one in each
      105 s, `field.roar_start`); one roar in four the two draw together
      and a gust crosses the room (`field.together`). Both catch when ember
      is chosen (`chosen`). Screen: the fire's sparks as one flock that
      bursts as the roar of the cooler's own hearth reaches it, 450 frames
      at 20 a second.
    - Beads (`themes/beads/look.py`): one rain on everything. Drops gather where
      a machine's lights hang lowest, fall and splash, and what they land
      in answers; about every 100 s a heavy drop lands on both PCs at the
      same instant. On a mapped PC with a cooler the radiator fan gathers
      the bead, it falls on the cooler and blooms in the card. Screen: a
      soap film in the cooler's ring that each drop falls into, 398 frames
      at 15 a second.
    - Firefly (`themes/firefly/look.py`, written on the room: its night is
      `field.py`, its insects `swarm.py`): one summer night seen from
      opposite edges of a meadow, each tower a grove under its own moon
      (the rear fan of the twelve; a mapped PC's cooler). Each grove
      gathers by itself; for a few calls a leader on one bank is answered
      from the other, then both burst and come apart, about 100 s a round
      (`field.story`); the gathering is written as curves of the show time,
      nothing on the beat. Screen: the wallpaper's own moon, crossed by the
      lights' clouds, 263 frames at 10 a second.
    - **Ember and firefly are written on the room** ("Every part stands by
      itself", above): where a light is comes from the room's table, and
      each falls back to a machine's own map, and to the engine's stage for
      the twelve fans, where a PC has no table. So a mapped PC shows the
      look by its own map alone unless it holds the same table as the PC
      that leads it (`room.json` in its own folder of themes): with the
      table on both, the page draws what the real lights show; with it on
      the leading PC alone, the page shows that PC's lights where they
      stand in the room and the real ones go by their own case. The
      moments (a roar's start, a breath, a gathering) are the show time's
      and the same either way.
    - **Where the twelve fans' lights are, for a theme: the engine's
      answer, not the page's drawing.** (A theme written now asks
      `stage.fan_lights()`, and the room table for everything else:
      `room.slots()`: ember and firefly do.) The twelve fans have no map of
      the mapped kind, so their places are worked out once: a fan's middle
      and turn from the page's saved layout (`fan-layout.json`, with a copy
      to fall back on), a light's angle round its ring from `linkmap.py`,
      on all twelve fans (`themes/beads/look.py`, `stood_fans` and
      `fan_places`). `stage.py` hands that one answer to whoever asks, and
      the room's table keeps it for this PC's fans.
      Mending a theme to the page's drawing instead is wrong on the real
      fans, because the page has only fan-2, fan-15 and fan-18 set by eye
      (`fan-layout.js`, `LED_FACE_DATUM`) and draws the other nine with
      their first light at the top, where `linkmap.py` and every kept theme
      have it at 120 degrees. **So on the page nine of the twelve fans show
      every theme turned**, and a theme is judged there on fans 2, 15 and
      18, on a mapped PC, and then on the real fans. Where a light is, is
      known when the owner has seen it, and a photo of a test frame settles
      the nine.
    - **A change of theme lands in step on both machines.** On a PC with
      `twelve-fans` a change rolls out from the deck and reaches the fans
      0.41 to 0.69 s after the key (`engine.FAN_DELAY`), by design. A
      follower that began at once would be ahead of it, by a quarter to
      half a second. So a follower begins `follow.ROLL` (0.58 s) after the
      change was chosen, in the middle of those fans, and fades for the
      same 1.2 s; a change replaced by the next goes on under it, as on the
      master's fans (no step however quickly the keys come); the cooler's
      screen takes each new picture as the lights half turn to it, by the
      show times alone: keys pressed quickly step it through each theme
      that began, never one taken back before it began (within
      `follow.ROLL`) and never back, however late a beat is heard. The wait
      is the fix and is on purpose.
    - **No light is blacked out to make a point**: a look gets its point
      across by dimming, not by blacking LEDs out. Firefly's look never
      puts a light out (its dimmest single light is 27 of 255); the rule
      stands for every look, and against making that dark deeper.

## What every look keeps

- A look that must match across machines takes its colours only from the show
  time and where the light sits: no dice rolled while it runs, no memory
  between frames. The three `themes/<theme>/look.py` looks keep it (the keyboard's
  too, drawn from the show time). The kept ember and firefly do not:
  `kb_looks.py` reads their scene's own state, which rolls its dice at each
  start, so two engines would show two keyboards. One engine draws the one
  keyboard, so nothing shows it; a look
  written for more than one PC must not lean on a kept scene's state.
- More impressive is welcome; gimmicks are not. A theme gets better inside
  itself (colour, motion, light and shadow, timing). No light reacts to
  sound: the one thing in the project that moves to a voice is the deck's
  dictation page, which is there to show that a microphone is on (docs/DECK.md, "The deck's
  dictation page"), and no light follows it. Time Warp woven into a theme is a gimmick and is not done; read
  [TIMEWARP.md](TIMEWARP.md) before touching it. The deck has a
  Time Warp page, a quick way to turn Time Warp on across all fans in a
  picked colour: fan-wide, chosen by hand, separate from every theme
  (`warp_page.py`, `fanhold.py`). [TIMEWARP.md](TIMEWARP.md), "The deck's
  page", has what the page does to the fans, the left dial, the RAM and the
  board, and a slave.
- For a look, never hand the owner a menu of directions. Give each theme its
  own idea and show a rough version early. Questions about behaviour (what a
  key does, when a thing starts) are still fine as concrete choices.
- The keyboard is the themes' own. Each of the three paints it through
  `render_kb` (`orchestratorgb/themes/kb_looks.py`): ember's coals and sparks, beads' drops
  off the top bar, firefly's meadow under the bar's sky. Nothing on it
  reacts to what is typed: the app cannot see keys and must not
  (docs/HARDWARE.md). Judge a keyboard look off the hardware first, with
  `python3 tools/kbview.py` (stills, a strip over time, the largest one-frame
  jump), then on the keyboard.
- The board's own three lights are the app's, the light `board`
  (`orchestratorgb/devices/board.py`; docs/HARDWARE.md, "The board's light chip";
  [PARTS.md](PARTS.md) has its sections, its looks and what has
  been seen). Its top left section is six lights that nothing found sets one
  by one: HARDWARE.md has what was tried; read it before trying again. A fade
  is believed to start over whenever it is sent, so a theme's fades must not
  change from moment to moment (`tests/test_board.py` holds that), and the
  worker's once-a-minute re-send of a fade goes as its own cycle starts over
  (`Board.forget`; a fade sent again mid-cycle starts over there, and one
  sent only every ten minutes leaves a lost fade lost that long).
- A theme is more than its lights, and what holds for each of its other things is on
  that thing's page: its pictures for a cooler's screen ([VIEWER.md](VIEWER.md), "The drawn
  cooler's screen": one function picks the frame on both PCs, and what a picture
  must be), its screen saver scene ([SCREENSAVER.md](SCREENSAVER.md)), its keys on the deck's
  pages ([DECK.md](DECK.md)), and the old-against-new comparison before a look changes
  ([ENGINE.md](ENGINE.md), "What holds for whoever changes it").
