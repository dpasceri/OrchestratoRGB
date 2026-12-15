# The deck

The Stream Deck built into the keyboard: twelve keys, two dials and a screen.
This page has what holds for whoever changes its pages, its dials or what a
key may do. What each key and page is, with its files: [PARTS.md](PARTS.md),
"The deck's pages". The theme page and the list of themes it offers: "The
deck's theme page" below; what a new theme brings to be on it:
[ADDING.md](ADDING.md), "A theme". The Time Warp page: [TIMEWARP.md](TIMEWARP.md), "The
deck's page". What the deck drawn on the 3D page may show and press:
[VIEWER.md](VIEWER.md), "The drawn deck's pictures". The monitor's sleep
key and the screen saver's key (keys 2 and 7): [SCREENSAVER.md](SCREENSAVER.md),
"What holds for whoever changes it"; the wallpaper page the deck wears while
the screen saver shows is here. If the code disagrees with a line here,
the line is wrong.

## Tests that press a key

- A test that sends deck key 3, 4 or 5 through a real `Controls` must mock its
  `shortcuts`, or every test run opens a real app. Key 2 needs its `monitor`
  mocked (a real press blacks out the monitor) and key 7 its `screensaver`
  (where that says a press started one, the wallpaper page opens and has
  every key: "The deck's wallpaper page" below).
  Key 8 opens the Time Warp page, which then has every key, so a test that
  presses keys after it mocks all three just the same
  (`tests/test_warp_page.py` checks the page lets none through). Key 6 opens
  the theme page, which has every key too (`tests/test_theme_page.py`). Key 0 opens
  the number pad page, which has every key too and types: a `Controls` has no
  typist until it is handed one, so a test cannot type. Never hand a test a
  real `numpad.Typer` ("The deck's number pad" below). Key 1 starts a
  dictation where a `Controls` has a line to a dictation service, and it has
  none until it is handed one, so a test cannot turn a microphone on. Never
  hand a test a `dictation.Line` to a PC's real service: a test's service is
  a thread on a socket of its own (`tests/test_dictation.py`).

## The deck's theme page

Read `orchestratorgb/devices/deck/theme_menu.py`'s header before touching it.

- **What it is.** The left key of the main page's third row shows the
  theme the lights are on, its own picture playing, and opens the theme
  page. The page has all twelve keys until Back: Back top middle; under it
  nine themes at a time, a sheet of them, left to right and top to bottom in
  the order of `theme_menu.THEMES`; and, where there are more than nine, an
  arrow top right that turns to the next sheet and one top left that turns
  to the one before. An arrow that leads nowhere is a dark key that does
  nothing, and so is a place no theme stands in. The page opens on the sheet
  the lights' theme is on.
- **The main page's bottom row is empty**: its three keys have no picture
  and a press does nothing. So that the empty tiles match the theme, each
  shows the colour the scene painted for the key above it
  (`controls.EMPTY_KEYS`, `paint_empty_keys`). A scene colours six keys of
  its own (`anims.DECK_KEYS`, the row under the screen and the third row),
  and every key of the third row wears a picture, so that row's colours are
  seen on the bottom row and nowhere else. They are the scene's own colours,
  changed when the scene changes them and faded with it on a change of
  theme, so the empty keys ask the deck for no more key writes than a scene
  may. A look for the bottom row of its own would be the themes' to paint:
  nothing here is one.
- **A theme's key chooses it at once, and the page stays.** Only Back leaves
  it, and nothing closes it by itself; both knobs do what they always do,
  and Tornado Mode is not armed from the page. The key of the theme the
  lights are on plays at full colour and the others sleep; a newly chosen
  one wakes up (`deck_icons.ThemeKeys` plays them, and the theme key too).
- **Which themes the page offers is one list**, `theme_menu.THEMES`: a
  theme's name and its key's colour, in the order the page shows them. The
  deck's key pictures (`key_icons.THEMES`) and the names a press on the
  drawn deck may use (`deck_press.THEMES`) are read from it, so a theme is
  added to the page in one place. A theme added at the end moves no other
  key. [ADDING.md](ADDING.md), "A theme", says what a name on that list
  needs. A PC's own themes stand on the list after the project's
  (`theme_menu.OURS`), each in the place its own folder gives it: the list
  takes them from the PC's own folder as it is loaded
  (`orchestratorgb/themes/own.py`), so the page, the key pictures and the
  names a press may use all have them. One of a PC's own may stand in the
  place of one of the project's (`instead_of` in its `theme.toml`,
  `own.on_page`): the page then offers it there and not the project's one,
  whose files and scene stay as they are. A theme in the PC's folder that is
  not live yet keeps its place as a dark key that does nothing (None in the
  list), so the rows stand where the places put them while it is being made;
  none is kept after the last live one.
- **The page never keeps which theme is chosen.** That is the lights' scene,
  the app's own setting (`state.py`): the page reads it to show it and sets
  it as the API does, so a theme chosen through the API or from a home
  automation system shows on the page and on the theme key just the same.
  `theme_page.Picker` holds only what the page itself is: open or not, which
  sheet, its own presses for their squeeze. It is in memory only: after a
  restart the main page shows.
- **Every key of the page has a picture.** A theme's is its own
  (`orchestratorgb/themes/<theme>/deck_key.py`); a theme whose picture is
  not in the bank (it brings none, it failed, or it is not drawn yet) shows
  its name under a light of its key's colour (`theme_keys.plain`) and is
  chosen the same way; Back is an arrow that turns back on itself over the
  word BACK (`theme_keys.back`), and not the plain arrow the other pages
  leave by, which between the two that turn the sheet read as a third of
  them; those two are arrowheads with no shaft. A
  theme listed before the engine has a scene of its name chooses nothing,
  and the journal says so.
- **One key pressed twice is one press** (`theme_menu.GUARD_S`, a third of
  a second, the number pad's own). Two keys have something else under them
  as the page turns: for that long after the page opens, the theme standing
  where the theme key is, is not chosen, and for that long after Back, the
  main page's key where Back was (the dictation key, where a PC has one)
  does nothing. Each press held back starts the wait again, so a key
  pressed three times is still one press. No other key waits: every other
  theme is chosen at once, and every other key of the main page acts at
  once after Back. Do not widen either into a quiet second like the number
  pad's: this page is for a quick tap in and out. What it does not cover:
  the main page's keys do not wait for the deck to have drawn the main page
  again, as they do after the number pad page, so on a deck that hangs with
  the theme page still on its glass they are under the finger (the Time
  Warp page is the same).
- **A flip rolls in.** The page opening, a turn to another sheet and the
  main page coming back each change all twelve keys, so the deck is sent
  three pictures a pass (`engine.Deck._roll`), never a whole page at once.
  Every key has its first picture before any key has a second: a key that
  plays has a new picture every pass, and it must not keep the keys after it
  waiting. The page is in once each key has had one, and that is when the
  main page's keys act again after a page that makes them wait.
- **The drawn deck.** The page is drawn there (`page: "themes"`), and every
  key of it that does something has a name: the theme key `themes:open`,
  Back `themes:back`, an arrow that leads somewhere `themes:prev` or
  `themes:next`, a theme `theme:<its name>` ([VIEWER_API.md](VIEWER_API.md),
  "Pressing the drawn deck"). A theme's name works with the page open or
  not; Back and the arrows only while it is open; the theme key opens it
  only from the main page. A theme's name is therefore two to twelve small
  letters (`theme_menu.NAME`), which is what every hop of a press takes.
- `tests/test_theme_page.py` holds all of this, the sheets and arrows on
  made-up lists of up to forty themes: the project's own list is one sheet.

## The deck's number pad

Read `orchestratorgb/devices/deck/numpad.py`'s header and docs/HARDWARE.md ("The number pad and
typing") before touching it. It is the one place the app has anything to do
with typing.

- The deck's top-left key opens a number pad page. The page is a number
  pad's three columns, 7 8 9, 4 5 6, 1 2 3, then Back, 0 and the full stop:
  Back stands in the left half of a real pad's wide 0, and there is no
  Enter. The keys match the theme, and the page types nothing for a third
  of a second after it opens (a second press of the key that opened it
  would type the 7 now under it). The pictures are one family a theme
  (`orchestratorgb/themes/<theme>/pad_keys.py`; a theme of a PC's own has
  the family its folder brings, and where it brings none the plain one
  made from its two colours, `pad_keys.tinted`, so its pad never wears
  another theme's colours: [ADDING.md](ADDING.md), "A theme"), and the digits are one size across the families: each
  keeps its own attributes, and none is scaled smaller or squeezed beside
  another. The sizes are in `orchestratorgb/devices/deck/pad_keys.py` (`DIGIT_H` for the page,
  `DOOR_H`, `DOOR_W` and `DOOR_Y` for the 123 key); each family draws to
  them in its own way, and `tests/test_numpad.py` measures every family's
  `sign()` against them, so a new or reworked family draws to the same
  sizes.
- The app cannot type, and must stay unable to. It hands a key to the typist
  (`deploy/numpad/rgb_numpad.py`, installed by the owner with
  `deploy/install-numpad.sh`), which can type 0 to 9 and the full stop and
  nothing else. Never add a key to its `CODES` without the owner's word (not
  Enter either: it confirms things). Never give the app's user `/dev/uinput`,
  never add it to the `input` group (that group reads every keyboard), never
  run the typist from the checkout, never let the hub service or another program
  type for the app instead.
- Only a press on the real deck types. `Controls._pad_key` is the one place
  that calls the typist, and only `on_event`'s key branch calls it. A press
  from the case viewer's drawn deck never can: no name stands for the page's
  key or for a key on it, in `deck_press.KEYS`, in `controls.REMOTE_KEYS` or
  in the Home Assistant integration's list, and none may be added. The drawn
  deck shows the page (its pictures and `page: "number-pad"`, every `names`
  entry null) and a tap on it does nothing.
- The app says, keeps and sends nothing of what is typed. Never print, count,
  keep, show or send a pressed digit or anything worked out from one: not in
  the journal, the API, the stream, the state file, the deck's screen or a
  light. The page's pictures stand still (a key's `steady` tag is its sign and
  the theme), so a press changes nothing the case viewer gets; the only trace
  is the time a key went down, kept while its squeeze shows on the real deck
  (a fifth of a second): the deck's output thread lets it go at its first pass
  after that (`Controls.pad_settled`), whether another key comes or not. The
  page's pictures are kept in the order they were first made and never moved
  for being used (`numpad._Still`), so their order says nothing of the keys
  pressed either. An error text must not name a key either: a failed
  write to the deck says "a page of a key's picture", never which key
  (`deck._what`), because that text reaches the journal, the API and the
  stream. `tests/test_numpad.py` holds all of this; keep it passing unchanged.
  What it cannot do is hide the digits from a program already running as the
  owner, which can read the deck's own USB node as the app does
  (docs/HARDWARE.md says so plainly; do not claim more).
- A key types only once the deck has drawn the page (`Controls.pad_shown`, set
  by `engine.Deck.send` when all twelve pictures are on the keys, cleared when
  the page opens and when the deck closes), so a slow or hung deck that still
  shows the main page types nothing; Back works either way. After Back the
  main page's keys do nothing until the deck has had no press for a second
  (`numpad.QUIET_S`), and every press in that time starts the second again:
  Back stands in the left half of the wide 0, so a slip onto it while typing
  must not turn the digits that follow into the main page's app launchers,
  the monitor's sleep, the screen saver or the theme page (a third of a
  second there lets those digits through). Back's own place on the main page
  is an empty key.
- Key 0 stays one of `anims.DECK_KEYS`, like keys 2 and 6 to 8: the themes
  still paint it, its picture covers their colour. Key 1 still shows the
  themes' colours on a PC whose config names no dictation service ("The
  deck's dictation page", below).
- Without the typist the page opens with its typing keys asleep (dim and
  grey) and Back awake, and types nothing.

## The deck's dictation page

Read `orchestratorgb/devices/deck/dictation.py`'s header before touching it. It
is the one place the app has anything to do with a microphone.

- **What it is.** A dictation service is a program of a PC's own, outside the
  app, that listens to the microphone and types what it hears. Where a PC's
  config names one (`dictation`, `orchestratorgb/pc/config.py`), the key right
  of the number pad's starts a dictation, and the deck's whole glass, the
  screen and the keys as one picture, then moves to the voice, band by band,
  until the page's Back key or until the dictation ends by itself. The page
  is what says that the microphone is on: it has the whole deck so that it
  is not overlooked, and it is never dimmer than `dictation.LEAST`, however
  low the lights are turned. On a PC whose config names no service the key
  is a colour key and the app has no way to a service at all.
- **The app never opens a microphone and never has a word.** The service
  sends loudness numbers (frames of 26 bytes: the whole voice and 24 bands of
  it) and the app says one word to it, `session`. Never add a second word,
  never have the app take audio, text or anything else from a service, and
  never have the app start, stop or install one. docs/HARDWARE.md,
  "Dictation and the microphone", says what a service does to be driven from
  the deck.
- **One connection is one dictation.** The service listens while the
  connection is open. Back closes it, and so does the app stopping, crashing
  or being restarted, so no microphone is left on that no page shows. A
  dictation that ends by itself closes the connection, and the page goes with
  it (`Controls.tick`). A service that sends what is no frame, or nothing for
  two seconds, has its connection closed. A page of which no picture has
  reached a deck for `dictation.GONE_S` (the deck unplugged, or dropped and
  not back, or its picture not coming) shows nothing, so its dictation is
  stopped too (`engine.run`, `Controls.unseen`); a deck that drops and is
  back sooner has its page again. And the lights stopping shuts the line:
  no dictation begins as they stop. Keep it so that a dictation can
  never go on with the page gone.
- **Only a press on the real deck starts or stops one.** `Controls._open_talk`
  and `Controls._talk_key` are the only places, and only `on_event`'s key
  branch calls them, for a real press. No name stands for the key or for
  Back in `deck_press.KEYS`, in `controls.REMOTE_KEYS` or in the Home
  Assistant integration's list, and none may be added; there is no API switch
  for it, and none is added without the owner's word.
- **Nothing outside the deck's glass knows of it.** The numbers are as good
  as the voice: speech can be put together again from 24 bands sixty times a
  second. So they go from the line to the picture and nowhere else: never
  printed, counted or kept, never in the API, on the stream, in the state
  file or in a light. The journal says that a dictation went on or off, and
  why it ended in fixed words of the app's own (`dictation.ENDED`), never in a
  service's. The case viewer's drawn deck is told what it would be told if
  the page did not exist: `engine.Deck.send` goes on working out the page
  under it (its pictures, its names, `page`), the screen's still is the
  screen under it, drawn for that alone each time one was asked for
  (`DeckView.asked`), and a press from
  there does what it would do without the page, on the page under it (the
  Time Warp page can be opened and used from there while the real deck shows
  the dictation). The key's own still is the same whether the service is
  there or not. `tests/test_dictation.py` holds all of this; keep it passing
  unchanged.
- **The pictures are one file's, and only pictures are in it**:
  `orchestratorgb/devices/deck/dictation_art.py`, three functions whose top
  says what each is handed and what it hands back. It imports `math`, Pillow's
  parts that draw and the glass's boxes and nothing else, reads no clock and
  opens nothing; a picture that fails or is not the size asked is replaced by
  the plain page (`dictation.Art`), said once by the kind of failure and its
  line, never in the failure's own words (a drawing is handed the loudness).
  A theme the file has no look of is handed to it as two colours in the
  name's place, the bars' foot and their top: a theme of a PC's own is, with
  its `key` and `accent` (`dictation.OWN`), so its key and its bars wear its
  own colours; any other scene that is no theme shows beads'.
  The fence is a list of what may be used, not of what may not: a module of
  Pillow's carries the system's own modules inside it, so each is held to the
  names that draw and is only ever used as `module.name`
  (`tests/art_fence.py`, `faults`). A name a drawing needs that the
  list has not is added there by whoever keeps the fence, never worked round. Whoever redraws the page changes that file
  and no other, and `tests/test_dictation_art.py` holds it to its top: Back
  plain to see at every height of the bars, the same numbers the same pixels,
  a picture drawn in time for 30 a second. `python3 tools/talkview.py DIR`
  draws the page off the hardware from a made-up voice and says how many
  pictures a second a deck would get of a look: judge a change there before
  the deck.
- **The glass is sent as changed parts**
  (`orchestratorgb/devices/deck/panel.py`). The deck takes about a megabyte
  of JPEG a second over all its pictures, and a whole panel is some 80
  kilobytes, so the page's worker (the screen's, at `dictation.HZ`) sends
  what differs from the last picture, in parts cut on a JPEG's 16 px grid,
  none across the screen's edge. While the page has the glass the keys'
  worker sends nothing, no colour and no picture, and when the page closes
  the screen's worker paints the glass under the screen black before the
  keys' worker has it back (`engine.Deck.glass_up`). Keep that order: without
  it a key's picture lands on the page, or the page's on a key.
- **The keys of the page.** Back is where the number pad's is, and no other
  key does anything. Both knobs do what they always do, and Tornado Mode is
  not armed from the page. After Back no key of the page under it acts until
  the deck has been quiet for a second (`Controls.talk_left`), whichever page
  that is, and the main page's only once the deck has drawn it again too, as
  after the number pad page: Back is where a colour of the Time Warp page
  is, and where a theme of the theme page can be.
- Where each key's window is on the glass (`panel.key_box`) is worked out
  from the sizes, and is not yet seen on a deck.

## The deck's wallpaper page

Read `orchestratorgb/devices/deck/wallpaper.py`'s header before touching it.

- **What it is.** While the screen saver shows on the monitor, the deck's
  whole glass, the screen and the keys as one picture, is a wallpaper of the
  theme too: the screen saver's key opens the page as it starts one. The
  picture is the theme's own. It is there to go with that theme's lights and
  its screen saver, not to copy either.
- **The keys of the page.** Back, where the number pad's and the dictation
  page's is, stops the screen saver and leaves (`Switch.end`: not held back
  by the wait after a start, which is for a second press of the key that
  started it). The place the screen saver's key has under the picture does
  what that key always does, so a press there ends both too. No other key
  does anything; the knobs are the next point. However the page closed, the glass shows its picture
  a moment longer (for as long as a slow or hung deck takes), so the main
  page's keys act only once the deck has drawn that page again
  (`Controls.main_shown`), and a number pad page under it types only once
  the deck has drawn it again (`Controls.pad_shown`). After Back the keys of
  the page under it also wait until the deck has been quiet for a second
  (`Controls.wall_left`): Back is where a colour of the Time Warp page is,
  and where a theme of the theme page can be. After the screen saver's own key there is no
  quiet second: it is the press it always was.
- **The knobs change the theme, and set no fan.** On the page the real
  deck's knobs are its own (`Controls._step_theme`): a press of the right
  knob puts the lights on the next theme of the theme page's list
  (`theme_menu.THEMES`, in the page's order) and a press of the left on the
  one before; after the last comes the first and before the first the last,
  so every theme on the page is reached, however many there are. The list is
  read at each press. A place kept for a theme not live yet and a theme the
  engine has no scene for are passed over; from a scene the page does not
  offer, the right knob goes to the first theme and the left to the last.
  Each press is one step, at once. The change is the theme page's own
  (`Controls._theme`): the lights, the page's picture and the screen saver
  follow it as they follow any. No fan is set from the page: the fans' knob
  does not turn them, a press does not set them to 50, a double tap does not
  step the fans' dial ("The fans' dial", below), and a hold of both knobs
  neither arms Tornado Mode nor ends it (it ends from the page under it).
  The left knob turns as ever: the brightness, which dims the picture too,
  or Time Warp's blades. A press of the drawn deck's knob goes to the page
  under it, as its keys do; with a dictation page over the wallpaper the
  knobs are that page's, as they always are. `tests/test_deck_wallpaper.py`
  (`KnobTests`) holds it.
- **The page goes with the screen saver** (`Controls._wall_tick`). It closes
  when the screen saver that was seen showing shows no longer, however it
  ended, and when none has shown `wallpaper.START_S` after the key. In the
  app itself (`Controls.follows`, which `app.py` alone turns on, through
  `engine.run`) it also opens for a screen saver that shows without it: when
  the app is restarted under one, and for a `show` started by hand. A page
  a key closed is not opened again by itself on that screen saver
  (`Controls.wall_held`). A test or a tool with a `Controls` has no
  `follows`: the screen saver of the PC it runs on never opens its page.
- **With the screen saver up, the deck is where the way out is**: the
  keyboard is held and the pointer pinned ([SCREENSAVER.md](SCREENSAVER.md),
  "What holds for whoever changes it"). So
  Back is always on the page and always plain to see: each theme's test
  measures its sign against the rest of its key at many moments, the plain
  page that stands in for a picture that fails has it too, and Back's own
  key is never dimmer than `wallpaper.BACK_LEAST`, however low the lights
  are turned. Keep it so.
- **The pictures are the themes' own files, and only pictures are in them**:
  `orchestratorgb/themes/<theme>/deck_wallpaper.py`, two functions whose top
  says what each is handed and hands back (`panel(t)`, `back_sign()`). A file
  that is to be one thing with the lights round the deck names the show time
  too, `panel(t, show)`, and is handed the lights' own clock as each picture
  is made (`wallpaper.drawn`; `t` where nothing says one); where the glass is
  in the room is the room table's (`room.screens()['deck']`,
  `orchestratorgb/themes/room.py`). The
  fence is the dictation page's (`tests/art_fence.py`); each theme's file has
  a test of its own (`tests/test_deck_wallpaper_ember.py` and the two beside
  it, by `tests/wallpaper_art.py`); and a picture that fails, a file that
  does not load or a picture of the wrong size is the plain page for that
  theme (`wallpaper.Art`; the app has one, `wallpaper.shared`, whose pictures
  are made ready once, as the app starts, with the interpreter's turns kept
  short while that goes on so the lights' loop is not held up:
  `wallpaper.WARM_TURN_S`), said once. Whoever redraws a theme's wallpaper
  changes that one file and no other. `python3 tools/wallview.py DIR` draws
  the page off the hardware and says what a look costs: judge a change
  there before the deck.
- **A PC may have a picture of its own, and that one is never in the
  repository.** The pictures here are plain ones that work for anyone. A
  picture drawn for one desk, to its owner's taste, is that PC's own
  (AGENTS.md, "What goes in the repository, and what stays on the PC"): it
  is the file `themes/<theme>/deck_wallpaper.py` in the PC's own folder,
  with the same two functions under the same contract, and where it is
  there the app shows it in place of the project's (`wallpaper.own_art`;
  the engine names the folder beside the PC's settings, `wallpaper.OWN`).
  One that does not load is said once and the project's shows; one that
  fails as it draws is the plain page, as any. It is held to everything
  the project's are by a test of the PC's own, one file a theme
  (`tests/wallpaper_art.py`, `Held.OWN`), and `python3 tools/wallview.py DIR
  --own` draws it. Whoever is asked for a wallpaper for someone's own desk
  writes that file, and leaves the repository's alone.
- **What a picture may cost.** The glass is sent as changed parts, as the
  dictation page's is (`orchestratorgb/devices/deck/panel.py`), 30 times a
  second, for as long as the screen saver shows, which is hours. A theme's
  picture may fill the deck's line and no more: it is held to
  `wallpaper.MOST_KB_S`, 1,000 KB sent a second, which is about all a deck
  takes (its usual screen costs it 250 to 780), and what changes more than
  that reaches the deck as fewer pictures a second. It is also held to 16 ms
  of work a picture, and to keeping nothing but what it makes once, in 5 s of
  work and 96 MB of pictures at most.
  A picture is as bright as the main brightness, but for Back's key,
  whatever is set for `deck-keys` and `deck-lcd`: the page is one picture
  over both. A change of theme under the page fades from a still of what
  the glass showed to the new theme's picture (`wallpaper.FADE_S`).
- **The case viewer's drawn deck shows the page's picture over the main
  page**: while the main page is under it, each drawn key is the piece of the
  picture in that key's window and the drawn screen the picture's top, made
  anew each second (`wallpaper.Seen`, `engine.Deck.send`, `_under`), as bright
  as the lights are set (the real Back's floor, `BACK_LEAST`, is not drawn). Its `page` and `names` stay the main page's, and a press
  from there goes to that page; once such a press opens another page there,
  the drawn deck shows that page as it would without the wallpaper. Every
  theme's own `deck_wallpaper.py` is all this needs: no theme brings anything
  for the 3D page's deck. No name stands for the page's Back or for the screen
  saver's key in `deck_press.KEYS` or `controls.REMOTE_KEYS`.
- A test that sends key 7 through a real `Controls` still mocks its
  `screensaver` ("Tests that press a key", above). The page opens only
  where that says a press started one (`'start'`), which a plain `Mock`
  never says.

## The fans' dial

The deck's right knob reaches a slave's fans too.
docs/MULTI_MACHINE.md, "The fans' dial", has how it crosses the line. What
holds for anyone touching it:

- **Three ways**: PC 1, PC 2, SYNC (`state.py`: `fan_dial`, kept in
  `fan-dial.json` beside the settings so that the settings file keeps its
  shape). PC 1 is the PC the deck is on, the master; PC 2 is its slave. PC 1
  and PC 2 each keep a number of their own. **SYNC keeps none**: the dial
  coming into it puts both PCs at 50, every time, and the dial leaving it
  leaves both PCs' own numbers at what it stood at. (A sync number that
  stays from one time to the next is the wrong reading of it.) `fan_percent`
  is still what this PC's fans turn at, for every reader and writer there
  ever was: the number of the way that stands for them (the sync number in
  SYNC, PC 1's otherwise).
- **The knob** (`controls.py`): a double tap is two presses within
  `DOUBLE_TAP_S`, 0.4 s, the desktop's own double-click time. It is the
  normal timing for a double tap, on purpose: do not tune it. A single press
  therefore waits that long before it sets 50. The fans go by a new way
  `SETTLE_S` after the last double tap; stepping past a way must never touch
  a fan (`tests/test_fan_dial.py` holds it). On the wallpaper page the knob
  sets no fan at all: a press there changes the theme ("The deck's wallpaper
  page", above).
- **With no slave's fans on the dial, nothing may differ from a PC on its
  own**: the knob to the letter (a press sets 50 at once), and the screen
  byte for byte (`GaugeTests` holds that too). The dial is then one single
  thing.
- **Nothing comes back for any of it** (a slave says nothing: AGENTS.md, "What holds for every change").
  The slave keeps its floors, its pump, a rule of its own for a hot coolant
  and its own curves when the dial goes quiet (`keeper.py`); the master
  assumes its number landed. The speed the gauge shows for PC 2 is worked
  out on the master (`fan_speeds.py`) and is a plain number: it is not
  marked as an estimate. A kind or size of fan nobody measured is left out
  of it, never guessed.
- **The picture** (`gauges.WayRow`). At rest the way's word stands where
  FANS stood, drawn exactly as FANS is. For 1.6 s after a step of the knob
  the three names stand in a row, the chosen one bright with a short line in
  the theme's accent under it; on a further step the line slides to the next
  name; then the row closes back into the one word. `python3
  tools/gaugeview.py DIR` draws every frame of it off the hardware, on the
  three themes, and says the most anything moved in one frame: judge a
  change there before the deck. One thing to know when drawing there:
  `ImageDraw.bitmap` on the screen's RGB picture takes its fill's colour and
  not its alpha, so the alphas written in this file's fills do nothing
  (FANS, IN and OUT have always been full white); a fade goes through the
  mask (`_dimmed`).
- Not built: a slave's own percent or way through the API or Home
  Assistant (the drawn deck's knob works, since it is the real knob's
  code); turning a slave's drawn fans on the 3D page from the percent told.

## Tornado Mode

The deck's one easter egg, and the one gimmick the project has on purpose.
Read `orchestratorgb/devices/deck/tornado.py`'s header before touching it.

- **What it is.** Both knobs are pressed and held at the same time; an
  animation starts, and the hold is kept up to confirm. Then comes a launch
  code on the deck's keys: every key is black, one lights up green at
  random and has to be pressed, then the next one lights, and after ten of
  them the launch goes. It takes every fan the app turns and pushes it to 100 %:
  every one, the fans the ordinary fan control leaves alone too (the
  graphics cards'). Fans on the board's light plug get their lights from the
  app, not their speed. A press and hold of both knobs ends it, anywhere but
  on the wallpaper page, whose knobs set no fan. The hold that
  arms it is four seconds (two proved too short). The other times: six
  seconds for each key, three of countdown, a second and a half to end.
- **It changes nothing that is kept.** `state.State.blast` is in memory
  only: while it is set the hub is sent 100 % for every fan
  (`fans_wanted`), a slave is told 100 (`second_percent`) and that
  Tornado Mode blows (`beat.tornado`), and the graphics cards' helper is
  asked to blow. Cleared, every fan is where it stood; a restart of the app
  ends it. `tests/test_tornado.py` holds that.
- **Only the real deck's own knobs and keys** begin it, enter the code or
  end it. A press from the case viewer's drawn deck does none of these and,
  while the show has the deck, does nothing at all. Do not add an API
  switch for it without the owner's word: it is loud, and it is a thing
  done by hand at the deck.
- **The two presses of the hold are no presses of their own**: what either
  did as a press by itself (the lights to 100 %, the fans to 50 %) is
  taken back as the second knob goes down (`Controls._take_back`). The
  left knob's press still acts at once, as it always did, so with the
  lights dimmed they flash up for the instant between the two knobs. That
  keeps the knob's ordinary press exactly as it was.
- **The graphics cards' fans** (`orchestratorgb/devices/cardfans.py`,
  `deploy/cardfans/`): the cards let only root set anything, and only the
  slowest their fans may turn. The app is not root. It asks a helper the
  owner installs once (`sudo bash deploy/install-cardfans.sh "$USER"`),
  built like the number pad's typist: systemd hands it each card's one
  file and a socket only the app's user may write to, it runs as a user of
  its own, and a message carries no number, only blow or rest. It can make
  the cards loud and nothing else; a card refuses less than its own least.
  The blow must be kept up once a second or the cards let go by themselves
  after five. Without the helper Tornado Mode is every other fan, and the
  screen's count leaves the cards out. docs/HARDWARE.md, "GPUs", has the
  figures. The cards wind down slowly by themselves afterwards, about four
  minutes, and that is left to them: they come down on their own curve.
  Nothing is to be added that brings the cards' fans down sooner.
- **The power supplies' own fans are left out**, on every PC: reaching them
  may be possible, and there is no benefit in going that far.
- **A slave**: its hubs' fans follow the dial's 100. On Windows its
  graphics card's fans go through AMD's own library (`orchestratorgb/devices/amdfans.py`,
  handed to the keeper's `blow_card`; docs/windows/keeper.md, "The master's
  Tornado Mode: a slave's graphics card's fans"): every point of the card's fan curve to 100 %, and what
  stood before put back after, also by the next keeper when one was killed
  in the middle. **Giving the card back resets all of its tuning in AMD's
  program**, the only way AMD's library has back to the card's own fan
  curve. Where the owner of that PC has set an overclock, an undervolt or a
  power limit there, that has to change first (`amdfans.Fans(reset=False)`).
  The message is one flag of the master's and is not answered (AGENTS.md, "What holds
  for every change").
- **The show** (`orchestratorgb/devices/deck/tornado_show.py`) only draws: the keys as twelve
  solid colours, the two rings, the screen. It decides nothing, and a show
  that fails gives the gauges back and takes nothing down. The show is a
  storm that gathers under the hands and touches down, grey until it does
  and in the theme's colours after, turning with the fans' measured speed;
  the code as ten cells; the total of every driven fan's speed as the big
  number. The gauges and the show cross over 0.3 s
  (`controls.SHOW_FADE_S`), so neither pops. `python3 tools/tornadoview.py
  DIR` plays whole launches off the hardware and writes every picture;
  judge a change there before the deck. The big number is every driven
  fan's speed added up: this PC's case fans and graphics cards as read that
  moment; a slave's fans worked out from what it is told, by speeds
  measured on such fans up to 100 % (`fan_speeds.MEASURED`), and its
  graphics card's three fans at the speed read for them at their most
  (`fan_speeds.CARD_MOST`) while that PC is told of Tornado Mode. Nothing of
  a slave's is read: it says nothing.
- **The show's keys are paced** (`engine.STORM_KEYS_HZ`, 15 a second, each
  colour 3 ms after the one before). A key's colour is a feature write, and
  the deck drops those sent back to back, which the rings' worker has
  always allowed for: with all twelve keys repainted at the fans' 95 frames
  a second the deck hung for five seconds at touchdown and had to be
  reopened. Anything new that repaints many keys quickly needs the same
  care.
