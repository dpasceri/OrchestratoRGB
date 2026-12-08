# An MSI motherboard's own light, on Windows

The board's own light follows the show in the keeper. It is **not in the
machine's map** ("In the keeper" says what that leaves).

Every line says how it is known: seen (a person's eye), measured, read (from
the device or from a source), built, or guessed.

## What it is

| | | How known |
| --- | --- | --- |
| The board | MSI MAG B550 TOMAHAWK MAX WIFI (MS-7C91) | read, `Win32_BaseBoard` |
| Its light controller | a USB device on the board itself, `1462:7c91`, one HID interface (usage page 0x0001, usage 0x0000) | read |
| Its reports | 64 in, 64 out, feature reports up to 725 bytes | read |
| Its page of settings | feature report 0x52, **185 bytes** | read from the board |
| The board's own lights | one colour for all of them from the keeper; they show as one light | built, seen |
| Where it is | to the right of the top PCIe slot, under a black plastic piece | seen |

That piece is most likely the cover over the board's chipset, lit from under
its edge. That is a guess.

## How it is spoken to

Learned from OpenRGB's source (`MSIMotherboard185Controller`, `THANKS.md`);
this project does not run OpenRGB. Our own code is
[ledlab/boardlight.py](../../ledlab/boardlight.py).

- The controller holds one page of 185 bytes: its number (0x52), then ten or
  eleven bytes for each thing it can light, then one last byte. The things are
  the board's plugs for strips and fans, and the board's own lights (one that
  leads at byte 74, and six behind it, to byte 143).
- The ten bytes of one thing: the way of lighting (1 is still), a colour, speed
  and brightness (0x28 is full), a second colour, flags (0x80: the colour sent,
  not the board's own rainbow), one more.
- The page is read whole and written whole. **We change only the board's own
  lights' seventy bytes; every other byte goes back as it was read.**
- **The last byte is the word that saves the page into the board. It is always
  sent as 0**, and the Windows way refuses to send a page where it is not. What
  the board keeps in its own memory stays the owner's; what we set is gone
  with the board's power.
- **A page that is not 185 bytes is refused before anything is sent.** Boards
  of this maker with pages of 112, 162 and 761 bytes exist, and OpenRGB's
  source warns that such a controller was once harmed by a page of the wrong
  shape ("had a bricking risk in the past"). This board is in OpenRGB's list
  of 185-byte boards that were tried (read).
- Windows wants a feature report handed over in a buffer as long as the
  controller's longest (725 bytes here); the page is the first 185 of it and
  the rest is noughts. OpenRGB's Windows way does the same (read).

Not used: the controller also has a way to set its lights one by one (report
0x53, 725 bytes). It changes how the board's plugs are driven too, and for one
light there is nothing to gain by it.

## What was on the board before

A page as one board gave it before anything was sent to it is `READ` in
`tests/test_boardlight.py`:

- The board's own lights: way 0x1A (26, which OpenRGB names "rainbow wave"),
  full brightness, flags 0x87: the board's own moving rainbow (read).
- Every plug: still, red, full.
- The saving byte: 0.

One byte outside the board's own lights can read differently afterwards:
byte 62, among the bytes of the plug the maker names for another firm's fans,
was 0x50 and reads 0x54 after a page was sent with 0x50 in it. We do not
change it; the controller does (measured, why is not known).

Not known: what the board shows at a real power-on before the keeper
follows. A page read before anything was sent suggests its own rainbow.

## Tried

| What | Result | How known |
| --- | --- | --- |
| Still red, sent once and left standing | the board's light shows red | seen |
| The page read back after that | the board's own lights still, red, full; saving byte 0 | read |
| 801 pages in 4 seconds, a colour wheel | **200 pages a second**, one page 4.5 to 5.5 ms, 5.0 in the middle; none refused | measured |
| In the keeper, following the master | its colour follows the theme and changes smoothly with the fans | seen |

## In the keeper

In `ledlab/keeper.py` (`the_board`, `board_feed`, `BOARD_EVERY`), as the
graphics card's lights are ([card.md](card.md), "In the keeper"), with these
differences:

- A thread of its own while the master is followed. About thirty times a
  second it asks `following.frame(show, 1, follow.plain)`, the call a hub's
  row is lit from, for one light, and hands the board the colour when it
  changed. So it takes the theme's colours, fades, dims and takes Time Warp's
  colour with the fans.
- **It is lit by the plain picture, not by a theme's own look, and it is not
  in what the keeper found nor in the master's map.** A test picture does not
  show on it. `boardlight.MAP_ROW` is `('7c91-1', 'tomahawk', 1)`: the row it
  would be, named as the card's is. The master's page, `kinds.py`, `rig.py`
  and the themes' looks know no such kind, so the board shows the plain
  picture's colour for one light while the fans show a look.
- Never opened while no master is followed. When following ends it keeps the
  colour it last had, as the card does; it is not handed back to the board's
  rainbow. (`boardlight.Light.close()` can put back what was read; the keeper
  does not call it.)
- A board that is not there, a page of another length, a page refused: said
  once in the log ("the motherboard's own light is left alone: ..."), its door
  closed, looked for again every 5 seconds. None of it reaches a hub's thread.
- The minute line has one more part when the keeper was given the board: "the
  board's light changed colour N times a second".

Tests: `tests/test_boardlight.py` (11) and five more in `tests/test_keeper.py`,
all with a made-up door; no test opens the real board.
