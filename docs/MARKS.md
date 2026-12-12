# The makers' names and marks the project draws

This page lists every place the project draws or shows somebody else's logo,
word mark, product name or mascot, with the file and line, what exactly is
drawn, and whose it is. It was made by reading every file that draws. **This
page judges nothing.**

The signature on the fun facts page's stamp is drawn by `tools/funfacts_art.py`
alone; the page shows when a person runs `python3 tools/funfacts.py`
themselves, nothing of the app starts it and no step of the setup asks for it.

A new drawing adds its rows here in the same change ([ADDING.md](ADDING.md),
"A drawing of a part"): every name, logo or mark it draws, by file and line, in
the words below, with where it came from; or, where it draws none, a line under
"Looked at and found to carry nobody's mark". Whose pictures it was traced from
goes under "What the models were traced from", where that list lacks them. A
mark is drawn as the files here draw one, and no picture of anybody's comes into
the repository with it. Lines move as files change: read the file before
trusting a line number here.

## How to read it

What is drawn is one of these, told by what the code does:

- **traced**: the mark's own outline is in the code as points or curves,
  taken off a picture or out of a logo file. The closest thing here to a
  copy;
- **built**: a simple shape the code makes so that it is recognised as the
  mark (four squares for Windows' panes), with nobody's outline in it;
- **stroke letters**: a word written in letter shapes the file makes for
  itself, a few lines and arcs a letter. Not a font and not the maker's
  outline, but fitted to where and how wide the maker prints it;
- **plain letters**: a word drawn in the viewer's own font (the page's
  `printMarkings`, `orchestratorgb/page/case-view.js` line 808, with canvas `fillText`),
  in the place the maker prints it;
- **likeness**: a drawing of the project's own that is meant to be known as
  somebody's figure;
- **words**: a name or a line of somebody's, as text.

What there is none of: **no copied picture.** No file in the repository is a
picture of anybody's artwork, and none holds one inside it. The 1,141 JPEG
files are the project's own computed pictures (the cooler's screen films and
a test's rings); there is no PNG, no SVG and no font file. The fonts are the
viewing device's own, or Ubuntu Sans and DejaVu from the system.

The thanks page says of all the makers: "their names and marks are their
own" ([THANKS.md](../THANKS.md), "Not a product of the companies named").
That line names the makers whose hardware the project drives or draws:
Corsair, Elgato, Gigabyte, MSI, G.Skill, LG, AMD, ASUS, PowerColor and Nabu
Casa. Marks of others are drawn too, as
this page shows, and that line does not speak of them: Microsoft, Anthropic,
OpenAI, ESS and the bodies whose signs stand on a power supply's label.

## To look at first

Thirteen things, the ones closest to a copy or furthest from plain naming.

| What | Where | Whose |
| --- | --- | --- |
| Corsair's logo, its sails and its seven letters, **converted from a logo file**: "Corsair 2020 logo.svg" on Wikimedia Commons | `orchestratorgb/page/case-fans.js` lines 153 to 157 (`SAILS`) and 624 to 628 (`WORDMARK`); the same sails again in `orchestratorgb/page/case-7000d.js` line 806 | Corsair |
| LG's logo, the round face with L and G, **from LG's own logo file** ("lg.com's lg_logo.svg") | `orchestratorgb/page/case-monitor.js` line 291 (`LG_LOGO`; the source is said at line 68) | LG |
| Corsair's sails shown **cracking and falling apart under a red "PWNED" stamp**, with "CORSAIR" under them, on the fun facts page | `tools/funfacts_art.py` lines 74 to 109 (`SAILS`, "traced from its outline at this size"), 201, 320; the file's first line: "Corsair's sails getting pwned" | Corsair |
| The same page sets Corsair's list prices ("THE CORSAIR WAY") and iCUE's size beside the project's own | `tools/funfacts.py` lines 65, 94 to 128, 587 to 697 | Corsair, and Elgato, Gigabyte and MSI by their programs' names |
| The Claude Code mascot, redrawn from its welcome art with shaded terracotta blocks and highlights in its eyes | `orchestratorgb/devices/deck/key_icons/claude.py` lines 1 to 8, 21 to 25, 30 to 33, 102 to 107, 137 to 148 | Anthropic |
| OpenAI's logo ("OpenAI's blossom"), rebuilt by code from thirteen measurements "in logo units", in "ChatGPT green" | `orchestratorgb/devices/deck/key_icons/chatgpt.py` lines 1, 30 to 48 | OpenAI |
| Lines and a look from films on the terminal key: "neo", "nice try, neo.", "there is no spoon", "hack the planet!", and green code falling behind the text | `orchestratorgb/devices/deck/key_icons/terminal.py` lines 72, 77, 80, 189 to 227. The code names no film | The Matrix films and the film Hackers, by this page's reading |
| AMD's word mark with its arrow, and RADEON, traced off shop and press photographs | `orchestratorgb/page/case-gpu-powercolor.js` lines 137 to 158 (reused on the processor, `orchestratorgb/page/case-cpu.js` line 85), `orchestratorgb/page/case-gpu-turbo.js` line 67, `orchestratorgb/page/case-gpu-aorus9070xt.js` lines 147 and 148 | AMD |
| RYZEN traced letter by letter off a photograph, with AMD's part number | `orchestratorgb/page/case-cpu.js` lines 39, 112, 113 | AMD |
| The ASUS word mark, traced | `orchestratorgb/page/case-gpu-turbo.js` line 66 (drawn three times: lines 314, 370, 440) | ASUS |
| The AORUS word mark and the AORUS eagle, traced | `orchestratorgb/page/case-gpu-aorus9070xt.js` lines 149 to 151 | Gigabyte |
| The UltraGear "UG" mark and word mark, traced | `orchestratorgb/page/case-monitor.js` lines 252 and 263 | LG |
| Microsoft's Copilot logo, traced "off Corsair's picture of the key", and Windows' four panes, built | `orchestratorgb/page/case-keyboard.js` lines 356 to 359, 387, 389, and the padlock with panes at 440 | Microsoft |

## Every mark, by where it is drawn

### The fans (`orchestratorgb/page/case-fans.js`)

| Line | What is drawn | Whose | Where it came from, as the file says | Where it shows |
| --- | --- | --- | --- | --- |
| 157 (`SAILS`), used at 264 | traced: the sails, 4 paths | Corsair | "Corsair 2020 logo.svg" on Wikimedia Commons | the hub cap of the X cover, the side QX row only |
| 157, used at 1185 and 1377 | the same sails, 11 to 15 mm | Corsair | the same; size and place from Corsair's gallery pictures | the motor cap and the rotor's hub of every traced kind of fan (QX120, RX120, LX120, LX120-R, LX140), in either PC's drawing |
| 628 (`WORDMARK`), used at 911 | traced: C O R S A I R, 7 paths | Corsair | the same logo file | both side plates of an RX120 |

### The FRAME 5000D case and the HX1500i SHIFT power supply (`orchestratorgb/page/case-model.js`)

| Line | What is drawn | Whose | Where it shows |
| --- | --- | --- | --- |
| 433 | plain letters: `//5000` | Corsair | the roof's front band |
| 454, 567 | plain letters: `CORSAIR` | Corsair | the front under the Y panel; the handle at the back |
| 637 to 673 | built: the sails, from four sail shapes and a hull, twice | Corsair | the HX1500i SHIFT's back and its label side |
| 671, 674 to 676, 680, 681 | plain letters: `// HX1500i`, `CORSAIR`, `HX1500i`, `SHIFT`, and `CORSAIR`, `HX1500i` again | Corsair | the power supply's back, its label side and its sticker |

The power supply is "traced from HWBusters' review photographs" (line 612).

### The 7000D case (`orchestratorgb/page/case-7000d.js`)

| Line | What is drawn | Whose | Where it shows |
| --- | --- | --- | --- |
| 806 (`SAIL_PATHS`) | traced: the sails, the same four paths as the fans' | Corsair | the front panel, low in the middle |
| 857, 1393 | plain letters: `CORSAIR` | Corsair | the top panel's release tab; the cable cover (when it is fitted) |
| 1406 | plain letters: `//7000D` | Corsair | the power supply's shroud |

### The HX1200i SHIFT power supply (`orchestratorgb/page/case-psu-hx1200i.js`)

All of it is measured or traced on Hardware Busters' photographs of the
unit (the file's lines 30 to 58).

| Line | What is drawn | Whose | Where it shows |
| --- | --- | --- | --- |
| 200 (`LOGO`), drawn at 838, 935 | traced "as outlines (marching squares on a smoothed copy, to 0.05 mm)": the sails and CORSAIR | Corsair | the label side; the label's head |
| 200, drawn at 856, 924, 1013 | parts of the same: the letters alone; the sails alone, twice | Corsair | the fan face; the back; the LiNK badge |
| 202 (`MODEL`), drawn at 839, 936 | traced: HX1200i and the boxed SHIFT | Corsair | the label side; the label's head |
| 238, drawn at 925 | stroke letters: `// HX1200i` | Corsair | the back |
| 249 to 250, drawn at 1015, 1016 | stroke letters: `LiNK`, `–USB–TACH–` | Corsair | the end with the ports |
| 182 (`WARNING`) | stroke letters: `DESIGNED FOR USE WITH GENUINE CORSAIR TYPE 5 CABLE SETS ONLY` | Corsair | the side with the sockets |
| 173 (`BOX_WORDS`) | stroke letters: `12V-2x6`, `PCIe`, `MOTHERBOARD`, `CPU`, `SATA / PATA` | Corsair's print, plain words | round the sockets |
| 260 (`LABEL_TEXT`) | stroke letters: the label's 40 lines, such as `PART NUMBER: CP-9020267 / 75-005790`, `CORSAIR MEMORY, INC. · MADE IN CHINA ·` | Corsair | the label |
| 347 (`LABEL_SHAPES`) | "drawn plainly": the signs of TÜV, FCC, RCM, RoHS, KC, BIS and CE, the crossed bin, a barcode's pattern | those bodies | the label |
| 255 (`DANGER`) | stroke letters: `HIGH`, `VOLTAGE`, `DANGER`, and a bolt | a plain warning | by the label |

### The desk (`orchestratorgb/page/case-stand.js`, `case-towers.js`, `case-mousepad.js`, `case-mouse.js`, `case-palm-rest.js`, `case-keyboard.js`)

| File and line | What is drawn | Whose | Where it came from | Where it shows |
| --- | --- | --- | --- | --- |
| `case-stand.js` 187 (`SAILS`) | traced: the sails, 4 outlines | Corsair | "traced from the lit logo in the front photo" (Corsair's) | the stand's post |
| `case-towers.js` 114 (`SAILS`) | the stand's four sails scaled to the LT100 | Corsair | size and place from Corsair's LT100 photo 08 | front of each tower's foot |
| `case-mousepad.js` 286, 313 | the stand's sails again, 31 mm and 14 mm | Corsair | size and place from Corsair's photos | the pad's corner; its hub box |
| `case-mouse.js` 250 (`SAILS`) | traced: the sails, 4 outlines | Corsair | Corsair's top view | the mouse's palm |
| `case-palm-rest.js` 103, 112 | stroke letters: C O R S A I R | Corsair | Corsair's and Elgato's top views | the rest's middle plate |
| `case-keyboard.js` 235 to 464 | stroke letters and signs: the legends of all 87 keys | Corsair's lettering | "read off Corsair's own top view", its manual and two reviews | the key tops |
| `case-keyboard.js` 387 | built: Windows' four panes | Microsoft | Corsair's top view | the Windows key |
| `case-keyboard.js` 357 to 359, 389 | traced: the Copilot logo, a 20-point outline and three cuts | Microsoft | "traced off Corsair's picture of the key" | the key right of the menu key |
| `case-keyboard.js` 428 | built: sixteen small signs on key fronts, one a padlock with the four panes (440) | Corsair's print; the panes Microsoft's | the manual's picture and review photos | the fronts of F1 to F11 and six more keys |
| `case-keyboard.js` 678 (`BAR_PRINT`) | traced: 72 outlines, rows of Corsair's Y marks, a triangle and a dot | Corsair | "traced off Corsair's top view" | the light bar |
| `case-keyboard.js` 754 (`WORDMARK`) | stroke letters: C O R S A I R | Corsair | each letter "where the picture has it" | the middle of the light bar |

Corsair's Y-shaped hole pattern is drawn on the case's meshes, the power
supplies and a cooler's knurl (`case-model.js` lines 117 to 155 and others).
The cooler, the antenna and the fan file for a PC's own map draw no name and
no logo (`case-titan.js`, `case-antenna.js`, `case-second-fans.js`).

### The boards (`orchestratorgb/page/case-board.js`, `orchestratorgb/page/case-board-b550tomahawk.js`)

| File and line | What is drawn | Whose | Where it shows |
| --- | --- | --- | --- |
| `case-board.js` 164 | plain letters: `T E A M   U P .   F I G H T   O N .` | Gigabyte (the AORUS line) | the I/O shroud |
| `case-board.js` 220 | plain letters: `ESS SABRE HIFI` | ESS | the audio armor |
| `case-board.js` 223, 319 | plain letters: `AORUS` | Gigabyte | the chipset armor; the I/O shield |
| `case-board-b550tomahawk.js` 142 (`GLYPHS`) | a set of 30 letter outlines made for the file: "MSI's square type, drawn as outlines", read off MSI's renders and KitGuru's photographs (lines 65 to 68) | MSI | used by every row below |
| the same, 738, 810 | those letters: `MAG` | MSI | the I/O shield; the VRM cover |
| 780, 1107 | `msi` | MSI | the I/O cover; the board |
| 1048 | `TOMAHAWK` | MSI | the chipset cover |
| 1108 | `MAG B550 TOMAHAWK MAX WIFI` | MSI | the board |
| 1018, 1019, 1023, 1110, 1111 | `01.`, `LIGHTNING GEN4 M.2`, `02.`, `CORE BOOST`, `DDR4 BOOST` | MSI | the M.2 covers; the board |
| 830, 852, 962 | `SOCKET AM4`, `CPU1`, `CR2032` | plain names | the socket, the board, the coin cell |
| 1112 | plain letters: `EZ Debug LED` | MSI | the board |
| 1115 to 1123 | plain letters: `Flash BIOS Button`, `DisplayPort`, `HDMI`, `2.5G`, `Wi-Fi 6E`, `TypeC` and the audio plugs' names | MSI's shield print; DisplayPort, HDMI and Wi-Fi are their bodies' names | the I/O shield |

### The processor and the graphics cards

| File and line | What is drawn | Whose | Where it came from | Where it shows |
| --- | --- | --- | --- | --- |
| `case-cpu.js` 85 to 92 | traced: A, M, D and AMD's arrow (the PowerColor card's trace) | AMD | Newegg's photographs of that card | the processor's lid |
| `case-cpu.js` 39, 96 | traced: R, Y, Z, E, N | AMD | ComputerBase's photograph of a Ryzen 9 5900X | the lid |
| `case-cpu.js` 112, 113 | plain letters: `AMD Ryzen 9 5900XT`, `100-000001581` | AMD | "AMD's 100-000001581" | the lid |
| `case-gpu-turbo.js` 66 | traced: the ASUS word mark, 5 outlines | ASUS | ASUS's gallery, the top-edge render | the card's top edge, its board, its fan's hub |
| `case-gpu-turbo.js` 67 | traced: RADEON | AMD | the same render | the top edge |
| `case-gpu-turbo.js` 465 | plain letters: `Stainless Steel 304` | a material's mark | not said | the bracket |
| `case-gpu-powercolor.js` 139 to 155 | traced: AMD with its arrow, and RADEON | AMD | "Traced on the top-edge photograph" (Newegg's) | the top edge |
| `case-gpu-powercolor.js` 161 (`BADGE`) | traced: PowerColor's "PC" badge, one outline | PowerColor | "traced on the fan-side photograph" | the fan's hub |
| `case-gpu-powercolor.js` 485 | plain letters: `PowerColor` | PowerColor | not said | the fan's hub |
| `case-gpu-aorus9070xt.js` 147, 148 | traced: AMD RADEON with the arrow; RADEON | AMD | Gigabyte's gallery renders | the backplate; the top rail |
| `case-gpu-aorus9070xt.js` 149 | traced: the AORUS word mark, drawn in four places | Gigabyte | Vortez's photograph | the two lit logos; two fans' hubs |
| `case-gpu-aorus9070xt.js` 150, 151 | traced: the AORUS eagle, small and large | Gigabyte | Vortez's photograph; Gigabyte's backplate render | the middle fan's hub; the backplate |
| `case-gpu-aorus9070xt.js` 580 to 584 | plain letters: `AORUS DESIGNLAB`, `DP`, `HDMI`, `« PERFORMANCE`, `» SILENT` | Gigabyte | not said | the card's face, bracket and backplate |

### The memory and the monitor

| File and line | What is drawn | Whose | Where it shows |
| --- | --- | --- | --- |
| `case-ram.js` 161 to 165 | plain letters: `TRIDENT Z`, `RGB`, `G.SKILL` twice | G.Skill | the lit sticks |
| `case-ram.js` 183 to 187 | plain letters: `G.SKILL` twice, `RIPJAWS V`, `DDR4` | G.Skill | the unlit sticks, in either PC's drawing |
| `case-monitor.js` 252 (`UG_MARK`) | traced: the "UG" mark | LG | the monitor's back |
| `case-monitor.js` 263 (`ULTRAGEAR`) | traced: the UltraGear word mark, as dots and as flat shapes | LG | the stand's column; the foot |
| `case-monitor.js` 291 (`LG_LOGO`) | traced from LG's logo file | LG | the top of the stand's column |

### The deck's keys and screen

Which picture a launcher key wears is each PC's own
(`orchestratorgb/pc/config.py`); the three pictures a key can wear are in
`orchestratorgb/devices/deck/key_icons`.

| File and line | What is drawn | Whose | Where it shows |
| --- | --- | --- | --- |
| `orchestratorgb/devices/deck/key_icons/claude.py` 6 to 8, 30 to 33, 102 to 107, 137 to 148 | likeness, close to traced. The shaded blocks follow the Claude Code mascot's welcome art, shown as block characters in the comment | Anthropic | a launcher key, and its still on the drawn deck |
| `orchestratorgb/devices/deck/key_icons/chatgpt.py` 30 to 54, 211 | likeness: OpenAI's logo, computed | OpenAI | a launcher key |
| `orchestratorgb/devices/deck/key_icons/terminal.py` 71 to 80, 189 to 227 | words and a likeness: the film lines and the falling code; the screen and the rest are the project's own | the films', by this page's reading | a launcher key |
| `orchestratorgb/devices/deck/shortcuts.py` 20 | two brands' colours as a key's plain colour until its picture is ready | Anthropic, OpenAI | the launcher keys |
| `orchestratorgb/devices/deck/gauges.py` 1062 | plain letters: `TIME WARP` | Corsair's name for the fans' frozen-blade look | the deck's screen |
| `orchestratorgb/devices/deck/warp_keys.py` 49, 119 to 295 | likeness of a part: a fan face on, seven blades ("a QX fan's"), with no name on it | Corsair | the Time Warp key and page |

### The fun facts page (`tools/funfacts.py`, `tools/funfacts_art.py`)

A page for a terminal (`python3 tools/funfacts.py`).

| File and line | What is drawn | Whose |
| --- | --- | --- |
| `funfacts_art.py` 76 to 109 (`SAILS`) | traced, as 32 rows of characters: the sails, then broken by the animation | Corsair |
| `funfacts_art.py` 201 | the word `CORSAIR` in the page's own small letters | Corsair |
| `funfacts_art.py` 320 | the stamp `PWNED` over them | the project's own word, on Corsair's logo |
| `funfacts_art.py` 120 to 143 (`SIGN`) | a signature on the stamp, "By Pac" | the project author's own; here because it is a person's name on a page of the project |
| `funfacts.py` 94 to 128 | words: Corsair's product names with their list prices, kept by product | Corsair |
| `funfacts.py` 609 to 617 | words: `iCUE`, `CORSAIR Web Hub`, `Elgato Stream Deck`, `GIGABYTE Control Center`, `MSI Center`, as the programs the project stands in for | Corsair, Elgato, Gigabyte, MSI |
| `funfacts.py` 632, 644, 673, 683, 684, 974 | words: "of Corsair's code", `THE CORSAIR WAY`, `iCUE does not exist`, and iCUE's size beside the project's | Corsair |
| `funfacts.py` 207 | words: `Claude` and `ChatGPT`, the names of the deck keys' pictures, shown where this PC's deck has those keys | Anthropic, OpenAI |

`tools/kbview.py` line 347 writes `CORSAIR` in plain letters where the
keyboard's logo is, in the pictures that tool makes for whoever works on
the keyboard's looks.

### Names in words on the pages

The 3D page names parts in its cards, its title and its labels, as plain
text: the models and makers of the case, the board's lights, the cards, the
processor, the monitor, the keyboard ("an Elgato Stream Deck"), the stand,
the pad, the LT100 towers (`case-towers.js` line 84) and the antenna
(`orchestratorgb/page/case-view.js` lines 1159 to 1170,
`DEVICES`, and the `*_INFO` constants it reads, and its title at line 370, from
the build's `names`; the 3D view's own label, `deskWords` in
`orchestratorgb/page/case-desk.js`, lines 111 to 124;
`orchestratorgb/map/lighting_layout.py` lines 100 to 128; `orchestratorgb/engine/telemetry.py` lines
200 to 223).

## Looked at and found to carry nobody's mark

- **The pictures in the repository.** `orchestratorgb/themes/<theme>/cooler_pictures/` and
  `cooler_still.jpg` beside it (the three
  themes' films for the cooler's screen: sparks over a glow, a disc of
  coloured bands, a crescent moon) and `tools/windows/screen-proof` (a ring
  in each theme's colours with the theme's own name). All computed by the
  project's tools; no letters but the themes' names, no logo.
- **The moon** of the firefly wallpaper and screen. It is computed, and
  "Nothing here is a picture of the moon"
  (`orchestratorgb/themes/firefly/screensaver/moon_relief.frag`, lines 1 to 8): the
  seas and 62 named craters are placed by latitude, longitude and size. The
  file does not say where those numbers were read.
- **The wallpapers, the deck's backdrops, the theme keys, the number pad,
  Tornado Mode's screens**: the project's own drawings and words.
- **The cooler and the antenna in the 3D view**: no name, no logo.

## What the models were traced from

Not marks: each model's shape was traced from pictures, and each file's top
comment names them. Most are the makers' own
(Corsair's, Gigabyte's, MSI's, ASUS's, PowerColor's, LG's, G.Skill's, Nabu
Casa's product pictures, renders, manuals and guides). Some are other
people's photographs, used to measure and trace from, none of them copied
into the repository: Hardware Busters (both power supplies, the LX140),
KitGuru, Tom's Hardware, TechRadar, TechPowerUp, APH Networks, Legit
Reviews, Tech4Gamers, OC3D, TweakTown, Hexus, Igor's Lab, Vortez, Pokde,
ComputerBase, TFTCentral, PC Gamer, RTINGS, CGMagazine, overclocking.com,
HWCooling, WePC, LatestinTech, and shop pictures on Newegg and LDLC. Two
drawings come from Wikimedia Commons: Corsair's logo (above) and
"DisplayPort Connector.svg" (`orchestratorgb/page/case-monitor.js`, lines 65 to 67).
[THANKS.md](../THANKS.md) names none of these.
