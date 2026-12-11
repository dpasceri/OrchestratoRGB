/**
 * MSI's MAG B550 TOMAHAWK MAX WIFI (MS-7C91, ATX), standing alone with its
 * fitted I/O shield. Windows reads the board as "MSI MAG B550 TOMAHAWK MAX
 * WIFI" (Win32_BaseBoard, docs/windows/board.md).
 * The plain MAG B550 TOMAHAWK has the same board but other covers and print
 * (light grey stripes), two network jacks and no Wi-Fi; wherever the two
 * differ, the MAX WIFI's own pictures are followed. Black and grey, as it is.
 *
 * Units: millimetres. The board's own frame, as case-board.js places its
 * board: u from the rear edge toward the front edge, v down from
 * the top edge, h up from the component face. `datum` puts it in a case: its
 * rear edge, top edge and component face ({rear, top, face}, the fields of
 * ATX_DATUM_7000D); the default datum is the board alone, x = u, y = -v,
 * z = h, so +X is toward the front edge, +Y up and +Z out of the parts' side.
 * `brackets: false` leaves out AM4's two retention brackets and their screws,
 * which come off when a cooler with a bracket of its own is fitted.
 *
 * Sources.
 * - ATX specification 2.2, Figures 3 and 4: the board 12 × 9.6 in (304.8 ×
 *   243.84 mm); the nine holes A, C, F, G, H, J, K, L, M (Ø 0.156 in) from the
 *   datum hole A, 0.400 in from the rear edge and 0.650 in from the bottom
 *   edge (the figure's tenth hole, 3.1 in above A, is not on this board); the
 *   I/O aperture, 6.250 × 1.750 in, from 5.196 in above the datum, its foot
 *   0.150 in below the board's top; the slots 0.8 in apart.
 * - MSI's user guide for this board (MAG B550 TOMAHAWK MAX WIFI, 2024). Its
 *   layout (page 14) is a vector drawing whose board outline measures 0.8506
 *   pt/mm across and 0.8495 down; read from it point for point: the outline,
 *   its 5 mm corners and the notch the SATA ports stand in (7.05 mm deep, from
 *   v 166.6 to 274.6), the DIMM slots (9.15 mm apart), the M.2 sockets, the
 *   24-pin, the 8-pin, the retention brackets' outline and every header along
 *   the edges. It is not exact everywhere: its PCI_E1 stands 1.1 mm too high
 *   for ATX's pitch and its bracket screws 1.4 mm too close together, so
 *   those come from MSI's pictures. Page 15: 53.8 mm from the processor's
 *   centre to the nearest DIMM slot. Pages 3 to 10: the connector list and the
 *   rear panel's ports. Page 57: MS-7C91.
 * - MSI's renders of the MAX WIFI from its product page: two straight-down
 *   views (1035 and 1000 px), four angled views, the rear I/O square on, and
 *   its feature pictures (two 2560 px close views of the upper half, six crops).
 *   The six board views were each fitted with a pinhole camera to the nine
 *   holes (every hole within 0.9 px; the straight-down views' distance, which
 *   holes in one plane cannot give, held at the 1.07 m the four angled views
 *   come out at). Every outline is read on the straight-down views laid flat
 *   at that part's own height, so a tall part stands where it is and not where
 *   it seems; the two straight-down views agree to about 0.2 mm. Heights come
 *   from points found in four to six views and triangulated (each to about
 *   1 mm): the I/O cover's brushed top at 42; the msi plate below its fold
 *   falling to 39.9 at the msi mark's foot and 39.5 at its lower corner; the
 *   four retention screws' heads at 9.5 to 10, on AM4's 54 × 90 mm about
 *   (126.15, 91.4). The fins beside the I/O cover: their front edges on the
 *   straight-down views, their heights where the front angled view's bright
 *   lines put those edges (to about 1.5 mm). The slots: PCI_E1's armour
 *   measured on both views at 183.0 (its opening 181.75 to 184.0), the others
 *   ATX's 0.8 in below it.
 * - The rear I/O: MSI's square-on picture of the shield, its dark plate taken
 *   to be the ATX aperture (4.687 px/mm across, 4.657 up: the two agree to
 *   0.6 %); every opening and label on it is placed from that picture (the
 *   audio jacks' faces fitted as circles, 3.9 mm across their rim), and the
 *   model laid back over it. The shield's face sits 3 mm behind the rear edge.
 * - KitGuru's photographs of the plain MAG B550 TOMAHAWK, the same board and
 *   parts under other covers: the retention brackets' saddle seen from the
 *   side, the socket's lever, the capacitors, the DIMM latches, the SATA
 *   ports, and MSI's lettering (MAG, msi, CORE BOOST) at four times the
 *   renders' detail.
 * - The lettering is MSI's square type, drawn as outlines: TOMAHAWK, MAG B550
 *   TOMAHAWK MAX WIFI, CORE BOOST / DDR4 BOOST, LIGHTNING GEN4 M.2, 01. and
 *   02., the MAG and msi marks (the same letters slanted), each fitted to the
 *   box it fills on the straight-down views at 30 px/mm. The board's print
 *   (the grey bands, the gold line, the dots in the audio corner, every
 *   header's outline), the dimples on the covers and the small parts are
 *   measured on both straight-down views laid flat, each kept only where both
 *   show it.
 *
 * Estimates: the fins' thickness and the cores inside the covers, the top VRM
 *   cover's lower plates' heights, the brackets' saddle profile and the
 *   socket's height (to about 1 mm), the DIMM latches' and every header's
 *   height (to about 1 mm), the rear connectors' bodies behind the shield (only
 *   their openings are seen), the small parts' heights. The small parts on the
 *   board (resistors, capacitors, small chips) are traced as the light marks
 *   they make on the straight-down views, so their places are good to about
 *   half a millimetre and their shapes are boxes. The marks on a mounting
 *   hole's plated ring and vias are the hole's own and are not drawn as parts
 *   (read as parts, five of them would cap holes A, C, F, K and L). The
 *   covers' brushed streaks
 *   are a fixed pattern at the angle MSI's renders show, not a trace. Not
 *   drawn: the back of the board, the M.2 sockets' standoffs and the Wi-Fi card
 *   under the covers, the antennas (they screw on), cables, the board's fine
 *   copper traces, the small printed names of the headers, the shield's icons
 *   (USB, keyboard, mouse, speaker and microphone signs).
 *
 * Its lit parts, the light under the chipset cover and the four EZ Debug
 * LEDs, are meshes of their own and stay dark: this app does not drive that
 * board's lights.
 * Pure geometry: no DOM, network, storage or hardware access.
 */
import { mergeGeometries } from './case-model.js';

// ---- the board's size, holes and frame ---------------------------------------------
// ATX's 12 × 9.6 in (MSI: 30.5 × 24.4 cm); the PCB is 1.6 mm; it stands on
// the usual 6.35 mm (1/4 in) standoffs, as ATX_DATUM_7000D takes them.
export const B550_DIMENSIONS = Object.freeze({height: 304.8, depth: 243.84, pcb: 1.6, standoff: 6.35});
export const B550_INFO = Object.freeze({
  model: 'MSI MAG B550 TOMAHAWK MAX WIFI',
  kind: 'Motherboard · MSI',
  about: 'An ATX board for AMD Ryzen on socket AM4 with the B550 chipset: four DDR4 slots, a steel-armoured PCIe 4.0 x16 slot, '
    + 'two M.2 slots under heatsinks, six SATA ports, 2.5 Gb Ethernet and Wi-Fi 6E with its I/O shield fitted.',
});
// The nine ATX holes (u, v), Ø 3.96 mm.
export const B550_HOLES = Object.freeze({A: Object.freeze([10.16, 288.29]), C: Object.freeze([10.16, 163.83]), F: Object.freeze([33.02, 6.35]),
  G: Object.freeze([165.1, 288.29]), H: Object.freeze([165.1, 163.83]), J: Object.freeze([165.1, 6.35]),
  K: Object.freeze([237.49, 288.29]), L: Object.freeze([237.49, 163.83]), M: Object.freeze([237.49, 6.35])});
export const B550_HOLE_DIAMETER = 3.96;
// The I/O shield: its face behind the rear edge (u), its run along the board
// (v, the ATX aperture) and its height (h, from 3.81 below the component face).
export const B550_IO_SHIELD = Object.freeze({face: -3, v: Object.freeze([-2.44, 156.31]), h: Object.freeze([-3.81, 40.64])});
// The AM4 socket's centre (the processor's): MSI's 53.8 mm from it to the
// nearest DIMM slot's edge (u 179.7 on the layout) gives u 125.9; the pin
// field on the straight-down views centres on (125.5, 91.25), the layout's
// own centre mark on v 91.3, the four retention screws on (126.15, 91.4).
export const B550_SOCKET = Object.freeze({u: 125.9, v: 91.35});
// The DIMM slots by their silkscreen names (A1 nearest the processor): each
// one's centre line (u); their run from the latch at the top end to the
// fixed end at the foot (v).
export const B550_DIMM_SLOTS = Object.freeze({DIMMA1: 183.2, DIMMA2: 192.35, DIMMB1: 201.5, DIMMB2: 210.65});
export const B550_DIMM_RUN = Object.freeze([21, 163.3]);
// The PCIe slots by their silkscreen names, top to bottom, at ATX slot
// positions 2, 4, 5 and 7: each one's centre line (v), PCI_E1's measured on
// both straight-down views, the rest ATX's 20.32 mm steps below it; and
// where they start (u).
export const B550_PCIE_SLOTS = Object.freeze({PCI_E1: 183, PCI_E2: 223.64, PCI_E3: 243.96, PCI_E4: 284.6});
export const B550_PCIE_START = 42.7;
// The board's frame in a case: where (u, v, h) lands for a datum.
export const b550Point = (datum, u, v, h = 0) => [datum.rear + u, datum.top - v, datum.face + h];

// ---- MSI's lettering ------------------------------------------------------------------
// MSI's square type on a grid ten units high (x right, y up): each glyph its
// width and its parts, a part a polygon or {o: outline, h: [holes]}. The same
// letters, slanted, make the MAG and msi marks. Read off TOMAHAWK on the
// chipset cover and MAG on the top VRM cover at 30 px/mm, and KitGuru's
// photographs of the same marks.
const R = (x0, y0, x1, y1) => [[x0, y0], [x1, y0], [x1, y1], [x0, y1]];
const GLYPHS = {
  ' ': [4],
  '.': [2.2, R(0, 0, 2.2, 2.2)],
  '0': [9, {o: [[2.2, 0], [6.8, 0], [9, 2.2], [9, 7.8], [6.8, 10], [2.2, 10], [0, 7.8], [0, 2.2]], h: [R(2, 2, 7, 8)]}],
  '1': [4.6, R(2.6, 0, 4.6, 10), [[0, 7.4], [2.6, 7.4], [2.6, 10], [1.8, 10], [0, 8.6]]],
  '2': [9, [[0, 10], [6.8, 10], [9, 7.8], [9, 4], [2, 4], [2, 2], [9, 2], [9, 0], [0, 0], [0, 6], [7, 6], [7, 8], [0, 8]]],
  '3': [9, [[0, 10], [6.8, 10], [9, 7.8], [9, 6], [8, 5], [9, 4], [9, 2.2], [6.8, 0], [0, 0], [0, 2], [7, 2], [7, 4], [2.6, 4], [2.6, 6], [7, 6], [7, 8], [0, 8]]],
  '4': [9, [[0, 10], [2, 10], [2, 5.8], [5.6, 5.8], [5.6, 10], [7.6, 10], [7.6, 5.8], [9, 5.8], [9, 3.8], [7.6, 3.8], [7.6, 0], [5.6, 0], [5.6, 3.8], [0, 3.8]]],
  '5': [9, [[9, 10], [0, 10], [0, 4], [7, 4], [7, 2], [0, 2], [0, 0], [6.8, 0], [9, 2.2], [9, 3.8], [6.8, 6], [2, 6], [2, 8], [9, 8]]],
  A: [9, {o: [[0, 0], [0, 7.8], [2.2, 10], [6.8, 10], [9, 7.8], [9, 0], [7, 0], [7, 4], [2, 4], [2, 0]], h: [R(2, 6, 7, 8)]}],
  B: [9, {o: [[0, 0], [6.8, 0], [9, 2.2], [9, 3.9], [8, 5], [8.6, 5.6], [8.6, 7.9], [6.5, 10], [0, 10]], h: [R(2, 2, 7, 4), R(2, 6, 6.6, 8)]}],
  C: [9, [[2.2, 0], [9, 0], [9, 2], [2, 2], [2, 8], [9, 8], [9, 10], [2.2, 10], [0, 7.8], [0, 2.2]]],
  D: [9, {o: [[0, 0], [6.8, 0], [9, 2.2], [9, 7.8], [6.8, 10], [0, 10]], h: [R(2, 2, 7, 8)]}],
  E: [8.6, [[0, 0], [8.6, 0], [8.6, 2], [2, 2], [2, 4], [7.6, 4], [7.6, 6], [2, 6], [2, 8], [8.6, 8], [8.6, 10], [0, 10]]],
  F: [8.4, [[0, 0], [2, 0], [2, 4], [7.4, 4], [7.4, 6], [2, 6], [2, 8], [8.4, 8], [8.4, 10], [0, 10]]],
  G: [9, [[2.2, 0], [9, 0], [9, 5.6], [4.4, 5.6], [4.4, 3.6], [7, 3.6], [7, 2], [2, 2], [2, 8], [9, 8], [9, 10], [2.2, 10], [0, 7.8], [0, 2.2]]],
  H: [9, [[0, 0], [2, 0], [2, 4], [7, 4], [7, 0], [9, 0], [9, 10], [7, 10], [7, 6], [2, 6], [2, 10], [0, 10]]],
  I: [2, R(0, 0, 2, 10)],
  K: [9, R(0, 0, 2, 10), [[1.6, 4], [4.3, 4], [9, 10], [6.3, 10]], [[1.6, 6], [4.3, 6], [9, 0], [6.3, 0]]],
  L: [8.4, [[0, 0], [8.4, 0], [8.4, 2], [2, 2], [2, 10], [0, 10]]],
  M: [11, [[0, 0], [0, 7.8], [2.2, 10], [8.8, 10], [11, 7.8], [11, 0], [9, 0], [9, 8], [6.5, 8], [6.5, 0], [4.5, 0], [4.5, 8], [2, 8], [2, 0]]],
  N: [9, R(0, 0, 2, 10), R(7, 0, 9, 10), [[.4, 10], [3, 10], [8.6, 0], [6, 0]]],
  O: [9, {o: [[2.2, 0], [6.8, 0], [9, 2.2], [9, 7.8], [6.8, 10], [2.2, 10], [0, 7.8], [0, 2.2]], h: [R(2, 2, 7, 8)]}],
  P: [9, {o: [[0, 0], [0, 10], [6.8, 10], [9, 7.8], [9, 6.2], [6.8, 4], [2, 4], [2, 0]], h: [R(2, 6, 7, 8)]}],
  R: [9, {o: [[0, 0], [0, 10], [6.8, 10], [9, 7.8], [9, 6.2], [7.7, 4.9], [9.2, 0], [6.9, 0], [5.6, 4], [2, 4], [2, 0]], h: [R(2, 6, 7, 8)]}],
  S: [9, [[9, 10], [2.2, 10], [0, 7.8], [0, 4], [7, 4], [7, 2], [0, 2], [0, 0], [6.8, 0], [9, 2.2], [9, 6], [2, 6], [2, 8], [9, 8]]],
  T: [9, [[0, 10], [9, 10], [9, 8], [5.5, 8], [5.5, 0], [3.5, 0], [3.5, 8], [0, 8]]],
  U: [9, [[0, 10], [0, 2.2], [2.2, 0], [6.8, 0], [9, 2.2], [9, 10], [7, 10], [7, 2], [2, 2], [2, 10]]],
  W: [11, [[0, 10], [0, 2.2], [2.2, 0], [8.8, 0], [11, 2.2], [11, 10], [9, 10], [9, 2], [6.5, 2], [6.5, 8], [4.5, 8], [4.5, 2], [2, 2], [2, 10]]],
  X: [9, [[0, 0], [2.6, 0], [9, 10], [6.4, 10]], [[6.4, 0], [9, 0], [2.6, 10], [0, 10]]],
  Z: [9, [[0, 10], [9, 10], [9, 8], [3, 2], [9, 2], [9, 0], [0, 0], [0, 2], [6, 8], [0, 8]]],
};
// Lower-case letters of the msi mark are the same shapes.
GLYPHS.m = GLYPHS.M; GLYPHS.s = GLYPHS.S; GLYPHS.i = GLYPHS.I;
// A line's length in grid units, for a given gap between letters.
const textUnits = (str, gap) => [...str].reduce((n, ch, i) => n + GLYPHS[ch][0] + (i ? gap : 0), 0);

// ---- traced outlines (board mm) -------------------------------------------------------
// The PCB: the manual's outline, its 5 mm corners and the SATA notch.
const NOTCH = [[243.84, 166.6], [243.2, 167.9], [237.2, 172.8], [236.8, 173.6], [236.8, 267.0], [237.5, 267.7], [243.3, 273.4], [243.84, 274.6]];
// The I/O cover: a hood from the board's top edge to v 157.7, open below its
// lower and slanting edges. Its brushed top is flat at 42 mm (triangulated at
// its corners); below a fold line at 45° the matte msi plate falls away from it
// at about 3.7°, to 39.5 at its lower corner (triangulated at that corner and
// at the msi mark's foot, 39.9 at v 150, each in four views).
const IO_TOP = [[0, 0], [20, 0], [49.5, 29.5], [49.5, 130.6], [43.9, 136.8], [37.5, 139.5], [20.2, 157.7], [0, 157.7]];
const IO_H = 42, FOLD = u => 102 + u, PLATE_TILT = 3.7 * Math.PI / 180;
const plateTop = (u, v) => IO_H - Math.tan(PLATE_TILT) * Math.max(0, (v - FOLD(u)) / Math.SQRT2);
export const B550_IO_COVER = Object.freeze({top: IO_H, outline: Object.freeze(IO_TOP.map(p => Object.freeze(p)))});
const MSI_PLATE = [[0, 102], [37.5, 139.5], [20.2, 157.7], [0, 157.7]];
// The plate's inset panel, a groove 2.5 mm in from its edges with round corners.
const MSI_PANEL = [[2.1, 108.4], [33.4, 139.7], [19.3, 155.6], [2.1, 155.6]];
// The grooves on the hood's top, as centre lines (each 0.4 mm wide).
const IO_GROOVES = [
  [[10.0, 3.0], [3.2, 3.0], [2.4, 3.8], [2.4, 39.6], [10.2, 47.5]],
  [[10.2, 50.3], [3.0, 44.9], [2.4, 45.8], [2.4, 89.6], [10.2, 98.6]],
  [[11.4, 1.0], [11.4, 113.4]], [[12.2, 1.0], [12.2, 114.2]],
  [[13.5, 3.2], [17.0, 9.8], [17.0, 49.5], [16.6, 51.0], [15.0, 52.2], [14.0, 53.6], [27.4, 67.3], [28.0, 68.6], [28.0, 129.6]],
  [[14.5, 3.3], [30.6, 21.4]],
  [[38.75, 20.0], [38.75, 140.0]], [[39.75, 21.0], [39.75, 139.0]],
  [[40.4, 30.2], [43.7, 34.4], [43.7, 131.5]],
  [[49.0, 30.0], [49.0, 130.0]],
];
const IO_SCREW = [34.75, 24.0];
// The dimples: a checker of 2.75 mm, inside the field the grooves bound.
const ioDotField = (u, v) => {
  const left = v <= 50.5 ? 18.6 : v <= 67.5 ? 14.0 + (v - 53.6) * 13.4 / 13.7 + 1.6 : 29.6;
  const top = 3.3 + (u - 14.5) * 18.1 / 16.1 + 1.9;
  return u >= left && u <= 37.4 && v >= top && v <= FOLD(u) - 1.6 && Math.hypot(u - IO_SCREW[0], v - IO_SCREW[1]) > 3.2;
};
// The VRM plates beside it: plates parallel to the board with dark gaps
// between them, each lower one reaching further toward the socket, as
// KitGuru's side views and MSI's angled views show; each [h0, h1, front edge
// u], their top ends on the hood's chamfer line, their feet on a slant from
// (49.5, 130.6). The front edges are the edges the straight-down views show
// (57.3, 60.5, a stair to 68.2, the base's 73.5); the heights are where MSI's
// front angled view puts those edges (each of its bright lines one fin's front,
// to about 1.5 mm; the first plate's top is flush with the hood's). The base
// under them reaches 73.5, 4 to 22 mm up.
const VRM_PLATES = [[37.6, 41.8, 57.3], [33.4, 35, 60.5], [30.9, 32.5, 62.5], [28.4, 30, 64.5], [25.9, 27.5, 66.5], [23.4, 25, 68.2]];
const vrmFoot = u => 130.6 - .953 * (u - 49.5);
// The top VRM cover: a tall body whose top is the MAG plate (30.5 mm,
// triangulated) with a plain front face, and under it three thin plates, each
// lower one reaching further toward the socket and out at both ends, as the
// angled views show; each [h0, h1, left end u, right end u, front edge v], all
// starting at v 0.8. The body's outline is read from the straight-down views
// laid flat at its height; the plates' front edges from the steps those views
// show; the plates' heights and thickness are estimates.
const TOP_PLATES = [[5.6, 7.6, 65.5, 166.5, 20.6], [9.8, 11.8, 68.5, 165, 18.2], [14, 16, 71.5, 163, 15.8], [18.2, 30.5, 74.5, 161, 13.2]];
const TOP_BACK = 0.8, TOP_H = 30.5;
// The diagonal fins on the top plate's right part, each from the back edge
// to the front, 3.2 mm wide.
const TOP_RIBS = [117.5, 123.1, 128.7, 134.4, 140, 145.6];
// The chipset cover: its outline at the top (h 15.7), the raised cap along its
// top edge, the groove that parts the screwed part from the main plate.
const CHIP_SINK = [[139.2, 194.2], [201.7, 194.2], [221.7, 207.5], [221.7, 255.8], [165.8, 255.8], [139.2, 233.3]];
const CHIP_CAP = [[157, 186.3], [193.8, 186.3], [201.7, 194.2], [157, 194.2]];
const CHIP_TOP = 15.7, CHIP_GROOVE = 207.5;
// The first M.2 cover ("01.") over M2_1 and the second ("02.") over M2_2:
// outlines from the straight-down views laid flat at their tops (13.4 and
// 14.5, triangulated at their screws), the end plates with the numbers.
const M2_SINK_1 = {outline: [[28.3, 155.4], [58, 155.4], [63.75, 150.4], [154.4, 150.4], [155.2, 151.5], [156.6, 151.5], [156.6, 172.4], [28.3, 172.4]], top: 13.4,
  screws: [[39.2, 162.1], [151.25, 162.1]], plate: [[31.3, 157.5], [56.7, 157.5], [63.3, 169.6], [31.3, 169.6]], rib: [68, 156.7, 158.75]};
const M2_SINK_2 = {outline: [[64.6, 255.4], [159.8, 255.4], [162.6, 258.2], [162.6, 277.4], [64.6, 277.4]], top: 14.5, screws: [[75.2, 266.3], [155.6, 266.3]],
  panel: [66.8, 160.8, 259.2, 275.2], rib: [67, 158.8, 263]};
// The board's own print, measured on both straight-down views laid flat: the
// light grey bands at 45° (each between two lines u - v = k), the gold line
// round the audio part, the thin line along the left edge, and the dots in the
// audio corner, on a 45° lattice of 2.8311 mm (each dot one seen in both views).
const BANDS = [
  [[85.5, 187.5], [96.9, 187.5], [196.4, 287], [185, 287]],
  [[0, 218.3], [0, 236.5], [68.3, 304.8], [86.5, 304.8]],
  [[24.4, 238], [28.4, 238], [87.4, 297], [83.4, 297]],
];
const GOLD_LINE = [[4.9, 166], [4.9, 241.3], [11.4, 247.8], [26.3, 247.8], [26.3, 266], [33.4, 273.1], [33.4, 304.2]];
const EDGE_LINE = [[1.3, 160], [1.3, 208.5]];
const DOT_LATTICE = {p: 2.8311, a: 0.338, b: 0.839};
const DOT_CELLS = [
  '43.42 44.42 44.43 45.42 45.43 45.44 46.42 46.43 46.44 46.45 47.42 47.43 47.44 47.45 47.46 48.42 48.43 48.44',
  '48.45 48.46 48.47 49.42 49.44 49.45 49.46 49.47 49.48 50.42 50.43 50.44 50.45 50.46 50.47 50.48 50.49 51.42',
  '51.45 51.46 51.48 51.49 51.50 52.42 52.44 52.47 52.48 52.50 52.51 53.43 53.46 53.47 53.49 53.50 53.52 54.42',
  '54.44 54.45 54.47 54.48 54.49 54.50 54.51 54.52 55.42 55.43 55.46 55.47 55.48 55.49 55.50 55.51 56.42 56.43',
  '56.44 56.45 56.46 56.47 56.50 57.42 57.43 57.44 57.45 57.46 57.49 58.43 58.44 58.45 58.46 58.47 58.48 59.43',
  '59.45 59.46 59.47 60.43 60.45 61.42 61.43 61.45 62.43 62.44 63.42 63.43 64.42'].join(' ');

// The small parts on the board (resistors, capacitors, small chips and their
// pins), traced as the light marks they make on both straight-down views laid
// flat, away from everything drawn above: each part's box from (u0, v0), w by h,
// in tenths of a millimetre, and how light it shows (0 to 2), eleven base-36
// characters a part.
const SMALL_PARTS = [
  '08i0060k0821ah0070a0b21b9009090921bz006030921cq007070721n600b070621nk006040821nx006060821ol0070a0721pl0060b082',
  '1bj00f0f0820hl00u040920hr00s050521t900t0505208q0190t0v21l00180n0b11mk0100a0i20ag01q0f0p11ng01t0f0b11o701s080c1',
  '1pn01t0a0a11bt01w0a0h21jq02c050e11k102c070e11lh028090711nj025090d21o302d0m0x21ot0290c0311pb02a0k0921f502k07061',
  '1fh02j050711ft02k060611lx02h060511t802h0608209r02p0w0m21dc02u070h21dp02v070e21m002w160t21pb02p0i0920au0310b0d1',
  '1hq034120w21iz034060h21jb034070h21kj0351f0j21pb0350j07209u03h0i0n20b803f0b0500cr0380g0401f5037090f11fk038060c2',
  '1ax03z141421fa03s0e0811r203s0f0921rn03s0f0921q60430d0721ri049060721rp049080621s6045090b21v004a0g0e20bc04c07081',
  '1de04b040h21dq04c050d21rh04j0l0b21ac04n0a0511cr04r170e21g704o080e11iz04o040c21s204o1j0q21v004q0i0621l605204071',
  '1rd04z080f21rq04z080f21tm053080d21tw052090e11v004z0i0e21nx05a0d0910c105i060k10ke05m0f0600kx05v060700la05u0a081',
  '1l705x070f11op05v0h0421pq05v070421v305q0g0z20kx0670d0811l706i070a11rf06g050e21rr06g060e21s406g070e20kx06l0d090',
  '0le06p090f11l706t070611np06j060u01v106s0g0b20m006x0e0700mn06x070600pb0700h0700py06z090801g106v040h00lf07d080g0',
  '0lr0790b0p10m807a0a0n10mn07d070g00n0078090i00og079080g00os079090g00vv076050b00wd0780807010x0780v0e012i07a08070',
  '141077090401l6073080g10pu07e0f0d11g107j050e11in07j080e11np07i050811rh07i0g0g21v207h0h0a20p607n0e0e10pu07x0f0d0',
  '0t907s0a0900tk07s0c0900us07s0a0900v407s0b0901l607q080p00ly0820i0a00ml0800p0a01dg0840a0811g1085050d01in085080d0',
  '1np081080o11v20870h0b21si08k0l0611rv0940j0h11t4098060g11te099070e11tp099070f10w009n0o08111g09n0o0901rx09q060f2',
  '1s509r090610w00a10o09111g0a10n0a11s509z080511v209y0h1121rz0ab0d0620ld0al080401nt0am0j0911qb0am070511r70ai0r0d2',
  '1s50ap090l21rt0as050921nt0b00k0911qd0b80c0711v10b30g0b21qv0bf140k20kb0bj090911ql0bl050611s50bk0a0k21v20bs0h0c2',
  '1q80bw0m0a212e0c30b0301r80c80f0911v40c50b0b21q80cf0k0h21v20ci0h0c11td0d50c0620ps0dq030b01850dp050c01sx0di07052',
  '1tb0dy080h21tp0dx070i20kj0eh070610m70el0n0b10ki0et070701tz0f2050610ud0fo080d01tc0ff060f21tp0ff060f20xf0fs0g080',
  '0md0fz040810ub0g7090h00uq0g8070f00v10g8080f00vc0g31e0k10kj0gf070800kj0gs060700oy0gk0e0910ow0gy090810p60gx07091',
  '0tz0gv0a0h10uc0gv090h10ur0gw070g10v40gw080g10vg0gx080f00vs0gx080f00w50gw080g00wi0gw070g00p70h81e1020ww0hb090j1',
  '1np0hc080n21ro0h80e0b21sp0h70h0d20qr0hh090b10tz0hl090h10uc0hl090h10uq0hl0a0h10vy0hm0a0a10xm0hl0a0b11s90hi0f0b2',
  '1u10hh0a0710v80hu0a0a11rn0hs0e0b21sp0hr0f0c20ow0hz080e20wd0hz0b0a10wx0hz0a0910xb0hy0a0i11ri0i60h0910u40i70a0b1',
  '0uo0ic0a0a10v30ib0h0i20wm0ib0i0i21nx0id080d11q40ib0d0311t70ic0g0720ki0ik090m00ow0iq080c20p70ii1e0u20vn0ij0a0a1',
  '0xk0im0a0811sa0in060521u10in0o0b21rp0j00h0811np0j2030e11ny0j4060a10ow0jb080g11l60jj060e11rb0jb090h11ro0jc07081',
  '1rp0jl0h0611s10jd050621il0jq070f11nx0jr070c11g10k5080d11rl0jx090e11rz0jy070521sa0k5050610pm0k70k0601np0ka0b081',
  '1rz0k60a0811di0ko080f10mi0kx080b10ms0kx080b10n40kx080b11np0kr040f11g30l5060d11ik0l6080e10pe0lp0o0501l60m1080d1',
  '1np0lw0d0e00kz0mk080410kj0mn060500m60mo0n0c10p80mx0e0600ki0mz080600p90n90g0601cv0n80f0b11nu0nc070e10pb0nl0f050',
  '1l70np070e10rb0nw0a0501io0nr070d11np0nw0c0811o70o70j0b10ot0oj070400pq0od0a0500r70oc0l0601g60ok030e01p00oi040a1',
  '1pk0og050f01o70on0i0910s80ox070j10sg0oy050i11l70ox070e01pt0p60d0l11g10po081201l60pp040f01np0pm050o10no0pr08050',
  '1dg0pz0a0g11ik0q6080d11l60q6040a01l70qh070901np0qo040e11op0qq070d21p20qq060d20ka0r10j1u11g50ra040d11io0r5070e1',
  '1l60r6080c01np0ra0b0711og0rd060e11oh0r7090310ra0ro0o0b21de0ru0c0g11g10rq050n01ik0rp070n01np0rn0c0711o70rx0a0c1',
  '1v60rr060700rh0s00e0a11860s40h0911np0ry0c0910qq0sc171020ri0sc0c0720sd0si080911850si0k0a11g50so040d10s10sz0h091',
  '1l60st050e10qr0tk160p11in0tk050801ra0tj0d1d10ka0tp0j1u10s20tp0g0811v50tt0e0810s10u10g0811v20u50g1020qp0ud0h091',
  '1in0ud060f11l60u9080e10q50uu0g0810qq0ut0f0910pt0v40a0i10qq0v90f0811l60v7050d10qq0vi0d0911g10va080d00jy0vq030a0',
  '0q90vj0a0i116a0vr100g11r80vk070911v40vl0e0920qm0vz0g0f11v20vz0g0811v30wb0e0a10if0wi030b00qe0wn0g0810su0wv08090',
  '0tb0wv070900tq0wv0a0900u40wv0b0g10uq0wv0b0900pu0wy111k10sv0x5070600ta0x5070610tq0x5080610ur0x5070610v40wy0a0k2',
  '0vm0wz0b0k20if0xe040800pi0xg0a0b10rx0xc0a0b10st0xj090g10tk0xl090h10tw0xl090710u70xl060g10uh0xl080g10v50xq0l0a2',
  '1uu0xm090i20ry0xw090f00sc0xv0a0h10tw0xt070810uh0y11n0w20t80y6090g10to0y90a0g10tz0y9090g10py0yl0a0h10q90yl090h1',
  '0qj0yd090e10ro0yf0j0j10sd0yh080g11v10yd0b0d10su0yp0g0810yy0yo0b0a10ey0z3060601ra0z4070701sv0yy0r0c00po0zd0j0h1',
  '1sq0zp060500et0zt0606018510a070800gt114060501cv1130j0b11tl1150d0410ft11g0j0810gk11f090c10h311f080c11cv11g0k0p1',
  '0ee11u0e0600jh11s0a0i11rm11w0l1a10ft1260j0a10gu123090c10oq1230p0n10ef128070800en129040700gb12f070611cv1270k0a1',
  '0dx12m030b00fy12i080810gq12n060500jm12n0o1e10jm12o080810k912n0e0900uo12n0o0500dh12u070400ef12r070910es12r05081',
  '0ff12r080810fq12r060910gj12w0d0800j912r060510ob12v080h10oo12u0b0c10p712s0b0e10dh1330g0800j9132050510kh132090a1',
  '0u31370c0f009413b070700a613f0a0a00h713j040g00j913f050510p513k0t0k11rw13b0b1910j913s060710q113n0e0800tt13t0c0f0',
  '0uc13u0c0e00a713v0f0700h6142050600py1400i07112f1450g0a01431420a0a01c21410s1121ck144090420a71490d0700h5149060b0',
  '0me14e0f0510ph1460h1f10py14e0i0610qk14c0g0a01361480h0800cg14o050600gu14m0a0900q914p0606112s14j0c0g113b14j0d0h1',
  '14a14p0a0a11v614j0f0920af14q0g0b00mf14q0d0721v614w0f0a20ac159060500ar1580g0700fg159060b00hc1580b0f00hq156090g0',
  '0i1156100g10m71520j0c10py1500j0811c01560n0711cs1570b0521d61570d0521np14z0e0911uu152060521v61590f08207915b0f080',
  '0a315a070400e115d060700ft15c0609013315b0a0b01bz15f1r0f11np15a0d0a007x15o0707009y15s0a0600a315m0505017015j0i0f1',
  '17w15k0a0i11s015k070f117p15z050701in162090d007z164050e0088166060a008j169050c008t16a060b01l7164040e11rr169140t1',
  '07s16m070601t716e1g0w206o16x0a0d018016t0a0g118b16t090g11bv16q0a0g11ce16q080g11cu16p0h0g11im16x070e01di175080c1',
  '1g216y070c01l716y050c01c717b0g0911cs17b0i0a11dj17p070d11c917s0g0k11cu17s0h0a11g117u080801ik17s080901l717t04090',
  '1np17v06070048184090h017p184070a106t18k0705007418c0605007418j060601c518d0n0d11th18d090c11ub18d0c0a11c718s0k0c2',
  '02d1900t0v21su18y0d0b11tj1910s0v21un193080611ux18z0c0a106v1970d0901c71980k0921ak19j080621iw19i0g0701um19p0a0a2',
  '1dj19r070621jl19x0g0701m819y090601nq19y080501su19t0a0b11ux19t0c0b11901a8090a11d81a8060t21di1a20z0a21f41a6080j1',
  '1fg1a50a0k11h21a30k0911ik19z080501ky1a30h0j01q819z0a0711qb1a7060901qn19z090h11tl1a9050511u61a70b0721ds1ac090c1',
  '1h01af0o0811tg1af0c0a11ua1af0e0b10481al0a0a01h21at0k0911pq1al0s0g11qn1am0a0e11qy1al0i0f11dq1av0k0a11hv1au08071',
  '1ji1b10r0k11ka1az070e01d21b30c0g21dm1b60c0821ea1b8050511el1b7080h01hw1b6070921qy1bb0f0811rj1b90g0a11s51b906050',
  '17s1bf090a11dl1bl0m0e21ea1be090a01aw1bo1h1721ci1bp0a0721d01bp0e0711qz1bo0d0821rj1bo0g0811s31br090h11cr1c308061',
  '1d61c20a0a11dy1c50c0b11j31c2080811jg1c0070c01jr1c6080801js1bz070601k21bz080f01qw1c20i0711rj1c10h0810gb1cb05070',
  '0gi1cc0706014k1c8090501cs1ca0a0911hz1ce050911i91ch0a0e11iz1ce050611o61c70a0h01ok1ch0g0711qx1ch0e0710fr1cl0e061',
  '0gb1cm0f05012n1cl0c0d016v1cq0b0m21cj1ck0f0a11da1cm0c0b11ip1cj140e11rv1ci0c0a10fr1cu0f0a11541cv0b0p115m1cv080i1',
  '1611cs090k116f1cr0a0l11o21d00b0911oj1cv080g11os1cw090f11qz1cr0l0c206n1da090c00721d40807007e1d30a0i00fp1d909050',
  '17e1d60g0a11qw1d70h0910731dc0608010o1df0f0301ni1di0s0u21of1dj0q0s106u1dp090411701dm060721pd1dn080911q01dp050d2',
  '1qc1dn080911r01dn080911rc1dn090911rq1dn0b0b106b1dz0607006j1dx0h0g10761dx0j0l119g1dv0707219x1dv070621r01dy08051',
  '1rc1dx0906005v1e80905106k1ed030b01581ed080711mm1e90c0a01n61ea0c0a11rm1e90b0b10441ek0a0h004f1el1p0o106b1ek06061',
  '1oe1eo0k0c21r01eg0h0a106b1eq1d0j117i1ew050c21811er0g0521r01es0g0i102m1f90b0b016v1f7060921801f40706218d1f206062',
  '1ok1f60g0811821fi0707218e1fc050521ok1fh0g0i11r11fc0f08102u1fk0f0g103e1fk0e0g103v1ft0a0h01481fl0a09017s1fj08062',
  '1pv1fw060f11q51fw080e102k1g9090h00351g80d0g10bk1g4140n10db1g80e0600e11gc090d00ef1g90d0800fc1g90k0910hp1g50d070',
  '0ix1g60c0600jx1g7090600kj1g70d0910lt1g80a0501p41g4090800ge1gf090700gr1gf080700l61gf0f0b10lq1gg0g0800201gr0y172',
  '0ge1gn090900gr1gn080700ki1go0g0c11301gs070401qz1gx0g0b10bp1h20a0a00ge1gz080710gt1gz070600h11gz070601nf1h00c0i1',
  '1ny1h00c0h10gf1h7070810gu1h9050710h11h8060811og1hd0d0901pl1he0e0811q51hf0f0711qt1hc0q1620dw1hp0r0c00fr1hp0g0b0',
  '1qa1hp0j0t21nt1hs070901pp1hr0l0921pp1ik0d0710g71iv080811pr1ix090711ox1jc070700a91jp0a0a102v1jt0f0c103j1k20g0d1',
  '0431k6080f104g1k6080f104s1k5090i109x1k50f07102v1kc0f0c205o1ke0i09006b1ke0h09102x1kr0f0o103j1ku0d0810431kv080g0',
  '04g1kv080g104s1kv090g10531ku090h105i1kw080e105v1kv080g10671kv090g106k1kv080g106w1kv0a0g003i1l60e09107e1l308081',
  '0ao1lb070720301lm090f103h1lg0g09104l1lm0c0l104z1lm0b0l105f1lm0a0l205s1lm0a0l10671lm090k206k1ll080g106w1ll090g1',
  '07a1ll070f103h1lu0g0910841lz0806202l1m80a0j10311ma080g103d1ma080g103p1ma090g105j1mg0b09106j1ma090g106w1ma080g1',
  '07a1ma070g108k1mh0704108s1mh070510971mg0a0h108t1mp050810a01mp0b0e10ai1mq0c0d10271n00i09106z1n10a08103v1n60c051',
  '07g1n70b07208x1n80606109f1n60g09107r1nh0709208p1nj0506108x1ni0707109e1ng0i0v102p1ns0508208p1nt0d0610a01nr0f091',
  '0b51np0o0k10cl1np0b0j10cz1np0d0k101m1nx0j1e20a01o40h0910251oa0506202h1od040720f11ob0a0e10zc1o80c0a10251ol07042',
  '0941ol0g09109t1ol0g0910d71oh0d0810251ow070520941ox0f08102h1p20f09209y1p80g0a10211pc0e0d102p1ph0606208k1pa09071',
  '0941pb0f0710241pr0809102o1pt0707208l1pn080610941pm0f08109n1pn080h10a71pj0e0i10b91pk080b10j11pj0g08002h1pv05061',
  '08e1pv0f0910941pv0e0910j21pw0e09002g1q40508102o1q40707108e1q80f0710941q80f09109z1q80a0e10ah1q80c0e10xh1q5090d2',
  '1221q30g0a202g1qj0d05208f1qi0d0a11211qg0b0g208e1qw0d0t20sb1qn080h10xq1qt090b20901qz0x1e20a11r6090h107g1rf0g0b2',
  '08s1r8070a20fz1rc090300g91rc090300hp1rc090300iz1ra0i0a10x51rf0a09112d1r7070920331ri090820xn1rl0f08107t1rv04072',
  '08f1rv0c13208s1rs070a20e21rv0a0h00sx1s11e0k10un1s0150m10xv1rz0f0620yd1rw1a0g20kb1s3090910qp1s80g0c10rn1s40y0g1',
  '0sn1sa080710vv1s9070c00w61s20a0j10wu1s20e0i20xe1s90d0g20501sj0c0k206q1si050b206y1si0a0b20k71se0x0l10l71sd090g0',
  '0ph1sk070f00po1sb0a0h10q31sl0b0900wm1se060700xy1sb0b0d20941ss0l0c20k71t20j0820ne1sv060a00po1t4070800qh1t308050',
  '0rt1sw0k1010sg1sz0e0810xp1sy0b0e10yh1t2090a10z51t4080g10zj1t5070e20951t60b0810i91tc060a10jk1t8050m00k81te0i082',
  '0l11tc0j0c20qh1ta070700sg1tb0e09106d1tm060e208e1tk0n0l20931ti0f07109r1tm0a0910i01ti060510mp1tl0a0m00pd1ti0d0a1',
  '0sg1to0e0810yq1ti0a0a10951tv0d0710bc1tv0g1010i91tv070510l71tv060510lm1tu070e10lv1ts0a0h10n51tv090900q01tq0g0c1',
  '06d1u1060810951u80605109c1u70607109r1u70a0a10c01u2090a20pd1u00d0a10rx1u00908106n1ub0i0g208f1ua0l0g20de1um08040',
  '0dw1ul0a0500fi1um0g0410go1ul0b0510h91ul0a0510ix1ul0a0520ji1um080410k11ul090510lo1ul0b0510mt1ul080510nd1um09040',
  '0nw1ul0b0510oi1um090400p11ul0a0510q51ul0a0510yx1un0d04012z1wm0g0500ck1x10b0i10d01x10b0h11481wu0a0b100l1x4040g1',
  '0bz1xa060810eg1x80a0i10x51x2040g00zb1x20e0410321xh0a0k203h1xi080k20ca1xh0a0700di1xc0t0c10f11xh0e0810fl1xc0v0b1',
  '0q11xc0o0b00r61xc1h0b01091xi0408003v1xs080b20pl1xt0d0d10ql1xs0c0c10rm1xs0c0d10x41xp060700nr1y50g0s10oy1xx0k090',
  '0q01xx0i0800r01xx0k0800rz1xx0j0800331yb0k09213o1y90d0c114w1y80i0l102d1yh090710f91yn180q10pd1yj090800pw1yj09080',
  '0qd1yh080a00qw1yi090900rd1yh090900rx1yh080a00sc1yi090900su1yh0b0b015c1yf0q0e202d1ys0f0510311yy0808202d1z10f081',
  '02d1zb080610371za0d0620381zl0b0710fe1zm080800fq1zm080f10g31zk080i11av1zl1d0k202c1zw0m0810321zx0h09203w202070t2',
  '0fe1zv070601kn2011l0c00fh20a060710fp20a080801bw2070c0y21cb2040b0i11fj205070801go2090f0c21h520d0d0h202o20f0g0c2',
  '06m20i0a0e200w20q0d07103c20o0e0511gk20w1h1921i320w0u0d200u215030b001k2120f0920382140e0710622130t0h2020217080d1',
  '02p21f0e0d203821e0f0810622170706201l21i0d09204r21o0708205h21o060j205u21o080j206b21n0a04207p21n0b0a21i821q111a2',
  '1n921k0x0g21od21k1409100l21v040e100w21r0e0d202421s0b0a202o2200g0c21oz21w0b04101k22206092020227080g103d2290b061',
  '07x223070621ht2240g0q21je2240f0c11ow2280l1521ro2270g0q001j22l0g0c202w22k080b104r22b0f0a105e22e050711h722g06051',
  '1nb22b1k0i202222t0e0c21h422r0c0h11hk22t080e101k2340e0a202p22y0e0g11ro2300f0b007g238070b219i23d0f0e11s423b080c0',
  '02q23l0d0a207f23p080521ro23n0h0c000w23t0e0b202223u0e0c208w23x0505119i23v0f0g11iw23x0o0r21kr23y0e0g11l723v100a2',
  '1nv23r080g21o823s060f21ol23t090e21p523r0c10201k2440f0a21g82480e0e11gw2410g0911me2400i0w21rp2420f09002024a080f1',
  '06p24e0508219n24f070801gx24e0c0611l824b0k0921rp24d0g0c100y24m0d03101l24m0d0c202p24l0e0c207a24m0e0411l724q0l092',
  '00w24v0e0c202324v0d0b205424y050711br24v0k0c201z25c090f102q2550d0b201j25m0g0c202q25m0d0v20x725m070c00xj25m080c1',
  '0xx25m060c00yb25m070501gf25e070711l925l0f0h202225w0e0b20hd25q100800yw25r090701cd25v070621gx25v090921hd25v0c0g2',
  '1hs25v0d0f21ic25v0c0g11ir25u0c0h21j825s0e0k11m325v0c0h11tn25r050621u425t0b0c21un25v080c21ve25n0408201j2650g0c2',
  '0tv25y0f0810x82650d0800xy2650j0910yp2640g0701ms2640a0h11t125z0h0920sr2670h0800tg2680g0700yp26h0g07011e26e0b051',
  '14u26d0608015126d0907015d2680t0k11bs2690g0a11ca2680r0i200l26k050f10st26l080900t326m060800tf26m060800tm26m08070',
  '0xu26q0f08012b26n0907214u26q060901bs26n0f0911is26l0p0w11ls26l0d0c11mb26l0d0c10ts26z080600u226y050700x526r0e071',
  '0yn26t0a09115126r0806015c26y0u0g11u326v0408104y2740c0f205i2750b0c205y2750b0d106h2740b0e106y2740b0f107h2740b0e1',
  '07x2750c0e108g2740c0e20so2760d0c10xl273090810y12720g0801br2730i0911ki2731a1321nz2720g0k21p527a0r0c21rl27809080',
  '1rz278090801uq2760a0b105t27l050a00rk27l080600s927k090700tc27g0g0b10tz27b060800tz27k070600uf27k080600us27c080e0',
  '0v227k090600v427c060700vi27d070d10vv27e070c10wa27c0h0e00wx27c060e00x527b0a0f010x27l0b09115327g080711bs27h09071',
  '1d527k090811na27j060711og27d0b0921pw27i0a0421rl27h080801rz27h0709002c27p0v0r204827t0903005827t0b0r106727t0c0d2',
  '07627s0d0f108727t0b0a10rl27s070800rw27m090e10sb27s060900sp27p0d0c11r527u0g0c11ti27m0t0u20ty27z070f00uf27z080f0',
  '0v727y090g00vh27y090g010f2820905014927z0p0h018o284090611es27w090d21f527w080721f627x0k0e21fv285070521rt2820f0e1',
  '1v227y0a0c10am28e090810b028c050a10kq28a060610r4287090910rj2860e0b10sp2870d0a10y228d0h0820zj28d0i08110f288090a0',
  '127288111e1176288100k11cg28e0b0321lv28c060711r528d0f0c11ss2860904004o28n0706104x28n0606105x28h0e0c207128h0d0c2',
  '08328l0c0300ao28o050510b028o070510bj28o0g0910kq28l0f0810rj28p0e0b10s728g0f0b10sp28p0d0a10tc28f0g0d10xb28k08080',
  '0y228p0h0820zj28p0i08114928o0q0l114j28l0a05115e28j0d0o215v28g0f07216a28p0d0x21bw28h0b0s21cc28p0f0a21cv28l090s2',
  '1dq28k090c11e128k060d11ea28k080d11er28l070c21f228l050c11fn28m060a21kp28k0f0c21oe28i0d0411os28k080b11p228i0f051',
  '1pj28n060701pz28i0805004o28w0808104x28w0608105928r0d0c206c28s0e0b207p28x030d10ar28x0k0f20cl28r080710dd28s0b0a1',
  '0dx28s090a10ec28s0a0a00ev28t070900kq28x0i0920pr28x0r0t10qj28x0n0s10xb28x080810zz28x080k115u28t0d0a217528w110p1',
  '19228t080911fu28u0c0k21k228t0e0c21l728y060811lj28y070811t328t0c0911u328u040711uu28q060c104o2980705104x29806061',
  '062291090b1070292050920bn295080n10cf292090i10cq2960h0710r8294080d00rw295090910wm2970a0910y12930h0720zj2920j0c1',
  '15f2980605215r2990d0721cc2950b0421gb293100811hh2910o0n11kr2940e0h21lw28z080611p6299070501p7291060501u329404090',
  '00o29e0f1w207e29c0a0310dg29d0p0y10le29f080e10ym29e0a09110i29g090g011829b0d07016t29a090711sl29a0g09102829r030a0',
  '04b29l070f104n29l0708105a29l0408105i29m050c105u29l0409106229n0708107729m060b107h29l0508107s29l050910aj29j0s0s2',
  '0bv29q0n0b20d629t040b10lq29n060610r929s060500s429p090g10tq29o0a0h20vg29r0b0a10xd29j0d0711mc29t0k0821oq29m07041',
  '1oq29t070611p629l070611p629s070711ph29l080611r929l0b0721so29o0c06107c2a10a0500q529u080c10rk2a00a0c10se2a20h0g1',
  '02n2ad0a0300ct2a40d0310ei2a40c0611jz2a80q0621kt2ac0a0511ll2aa050611mb2a50n0721n32a5080611n32ac0506101o2ak0g0g2',
  '0c72al070710cu2ag0m0611622af090b00432aw0b0410ah2aw060c00cb2aw060a10gh2av090b11mp2ao0j0a20fu2az0309010n2b005060',
  '1it2b10804200k2bb050d109z2b8070j10an2ba0a0a10cn2bg060700my2bb080810nm2bb090910sp2bc060911622b8070a01ih2bc080n1',
  '1mv2bd0804108c2bm050910cx2bk0v0700dz2bk090710eo2bk080610fb2bk090710602bz130820sw2bz0p0d110j2by1t0d112u2bw160g2',
  '17q2bw170d21op2bx1a0d202z2c2030c10542c8060a20am2c50i0e10ba2c6090d10bo2c7060610e02c6050510e22c60j0e10eq2c706071',
  '0h52c7050a10hh2c7050d10o92c80j0c10q92c8060c10ql2c7070d10qy2c70a0d10rq2c70a0d10s12c80b0c20sg2c8070c10tq2c8090c1',
  '0u22c5070f10ue2c7070d10xi2c7090d10xw2c8060b10y82c9090b10yx2ca070910zb2c8080b10zn2c80b0c11012c8080c21kc2c6070c1',
  '1ks2c6060c21l52c6070911s72c6090b11sx2c5070f11ta2c5090811tp2c5060810dc2cf060511cd2cf060511df2cc060711du2cc05081',
  '1k12cf070521l32cf060521r62cf07052'].join('');

// The AM4 retention brackets: their four screws, 54 × 90 mm about a centre
// (AM4's spacing), found on all six of MSI's board views and triangulated
// (each to about half a millimetre, their heads' tops 9.5 to 10 mm up).
export const B550_RETENTION = Object.freeze({u: 126.15, v: 91.4, du: 27, dv: 45, head: 9.8});

// `brackets: false` leaves out the two retention brackets and their four
// screws, as a cooler that brings a bracket of its own has them taken off: the
// iCUE LINK TITAN's guide has the board's own AM4 brackets removed and the
// pump's bracket screwed into the board's backplate (case-second-pc.js builds
// the board so where it draws the cooler). Everything else is drawn as with
// them; the board alone has them.
export function createB550Tomahawk(T, {datum = {rear: 0, top: 0, face: 0}, brackets = true} = {}) {
  const root = new T.Group(); root.name = 'MAG B550 TOMAHAWK MAX WIFI';
  root.userData = {units: 'mm', accuracy: 'Placed from MSI\'s to-scale layout and ATX; covers traced from MSI\'s renders fitted with cameras; heights are estimates where noted'};
  const P = (u, v, h = 0) => b550Point(datum, u, v, h);
  const material = (name, options) => {const m = new T.MeshStandardMaterial(options); m.name = name; return m;};
  const lin = hex => new T.Color(hex).toArray();
  // The covers' brushed finish: fine streaks at 45°, from the upper left to the
  // lower right of the straight-down views, as all of MSI's renders show them;
  // a fixed pattern (no randomness at run time), its rows about 0.15 mm apart.
  const brushed = (() => {
    const w = 2, h = 256, data = new Uint8Array(w * h * 4);
    let seed = 20261114, level = .5;
    for (let y = 0; y < h; y++) {
      seed = (seed * 16807) % 2147483647; level = level * .4 + (seed / 2147483647) * .6;
      const v = Math.round(255 * (.8 + .2 * level));
      for (let x = 0; x < w; x++) data.set([v, v, v, 255], (y * w + x) * 4);
    }
    const t = new T.DataTexture(data, w, h, T.RGBAFormat, T.UnsignedByteType);
    Object.assign(t, {wrapS: T.RepeatWrapping, wrapT: T.RepeatWrapping, magFilter: T.LinearFilter, minFilter: T.LinearMipmapLinearFilter, generateMipmaps: true, needsUpdate: true});
    t.colorSpace = T.SRGBColorSpace; t.repeat.set(1 / 38, 1 / 38); t.rotation = Math.PI / 4;
    return t;
  })();
  const mats = {
    pcb: material('PCB', {color: 0xffffff, vertexColors: true, roughness: .62, metalness: .1}),
    sink: material('Heatsinks', {color: 0xffffff, vertexColors: true, roughness: .42, metalness: .6, map: brushed}),
    matte: material('Matte covers', {color: 0xffffff, vertexColors: true, roughness: .78, metalness: .25}),
    plastic: material('Plastic', {color: 0xffffff, vertexColors: true, roughness: .55, metalness: 0}),
    gloss: material('Gloss plastic', {color: 0xffffff, vertexColors: true, roughness: .3, metalness: 0}),
    metal: material('Metal', {color: 0xffffff, vertexColors: true, roughness: .26, metalness: .92}),
    shield: material('I/O shield', {color: 0xffffff, vertexColors: true, roughness: .7, metalness: .35}),
    print: material('Print', {color: 0xffffff, vertexColors: true, roughness: .6, metalness: 0}),
    hole: material('Openings', {color: 0x020203, roughness: 1, metalness: 0}),
  };
  const C = {
    pcb: lin(0x1b1c1e), print: lin(0x74787c), printDim: lin(0x34373a), dot: lin(0x5d6165), gold: lin(0xb08a3a), silk: lin(0xd2d5d8), pad: lin(0x9aa0a6),
    sink: lin(0x3a3d42), sinkDark: lin(0x1d1e21), sinkLight: lin(0x45484d), sinkEdge: lin(0x8a8f95), groove: lin(0x0c0d0f), plate: lin(0x4a4c50),
    black: lin(0x08090a), grey: lin(0x2a2c2f), dimm: lin(0x08090a), latch: lin(0x2c2e31), rim: lin(0x5a5d61), dimmEnd: lin(0x9b9ea3), white: lin(0xd8dadc),
    red: lin(0xb3161e), blue: lin(0x1d58c8), steel: lin(0xc2c8ce), nickel: lin(0x9aa1a7), brass: lin(0xc89b3c), pin: lin(0x9c8450), chrome: lin(0xd6dadd),
    can: lin(0xa9afb5), canTop: lin(0xbcc1c6), canMark: lin(0x2b2d30), goldCap: lin(0xd9b45a), goldTop: lin(0xe8dcb0), choke: lin(0x8d9195),
    socket: lin(0x6c6d70), socketDark: lin(0x56575a), socketHole: lin(0x26272a), socketRim: lin(0x8e8f92), bracket: lin(0x0c0d0e), chip: lin(0x1a1b1d), smdDim: lin(0x3c3e41), smdMid: lin(0x5c5f63), smdLight: lin(0x85898e),
    ioplate: lin(0x26282b), frame: lin(0xb9bec3), label: lin(0xeceef0),
  };
  const batches = new Map(), put = (m, geometry, color) => {if (!batches.has(m)) batches.set(m, []); batches.get(m).push({geometry, color});};
  const at = (g, [x, y, z]) => {g.translate(x, y, z); return g;};
  // A box in board millimetres.
  const box = (m, color, [u0, u1], [v0, v1], [h0, h1]) => {
    const [x0, y1, z0] = P(u0, v0, h0), [x1, y0, z1] = P(u1, v1, h1);
    put(m, at(new T.BoxGeometry(x1 - x0, y1 - y0, z1 - z0), [(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2]), color);
  };
  const shape = (outline, holes = []) => {
    const path = (p, points) => {points.forEach(([u, v], i) => {const [x, y] = P(u, v); i ? p.lineTo(x, y) : p.moveTo(x, y);}); p.closePath(); return p;};
    const s = path(new T.Shape(), outline);
    for (const h of holes) s.holes.push(path(new T.Path(), h));
    return s;
  };
  // An outline [[u, v], …] standing from h0 to h1, with an optional bevel.
  const prism = (m, color, outline, [h0, h1], holes = [], bevel = 0) => {
    const g = new T.ExtrudeGeometry(shape(outline, holes), {depth: h1 - h0 - 2 * bevel, bevelEnabled: bevel > 0, bevelThickness: bevel, bevelSize: bevel,
      bevelOffset: -bevel, bevelSegments: 1, curveSegments: 6});
    put(m, at(g, [0, 0, datum.face + h0 + bevel]), color);
  };
  // A flat print lying on the face at height h.
  const flat = (m, color, outline, h, holes = []) => {
    const g = new T.ShapeGeometry(shape(outline, holes), 6);
    if (typeof h !== 'function') return put(m, at(g, [0, 0, datum.face + h]), color);
    const p = g.attributes.position;
    for (let i = 0; i < p.count; i++) p.setZ(i, datum.face + h(p.getX(i) - datum.rear, datum.top - p.getY(i)));
    g.computeVertexNormals(); put(m, g, color);
  };
  // An outline standing from (u, v) => its foot to (u, v) => its top (flat shaded).
  const slab = (m, color, outline, foot, top) => {
    const g = new T.ExtrudeGeometry(shape(outline), {depth: 1, bevelEnabled: false, curveSegments: 6}), p = g.attributes.position;
    for (let i = 0; i < p.count; i++) {const u = p.getX(i) - datum.rear, v = datum.top - p.getY(i); p.setZ(i, datum.face + (p.getZ(i) > .5 ? top(u, v) : foot(u, v)));}
    g.computeVertexNormals(); put(m, g, color);
  };
  const cylinder = (m, color, u, v, h0, h1, r0, r1 = r0, n = 20) => {
    const g = new T.CylinderGeometry(r1, r0, h1 - h0, n); g.rotateX(Math.PI / 2);
    put(m, at(g, P(u, v, (h0 + h1) / 2)), color);
  };
  const circle = (u, v, r, n = 16) => Array.from({length: n}, (_, i) => [u + r * Math.cos(2 * Math.PI * i / n), v + r * Math.sin(2 * Math.PI * i / n)]);
  const rect = (u0, u1, v0, v1) => [[u0, v0], [u1, v0], [u1, v1], [u0, v1]];
  const roundRect = (u0, u1, v0, v1, r, n = 4) => {
    const out = [];
    for (const [cu, cv, a0] of [[u1 - r, v0 + r, -Math.PI / 2], [u1 - r, v1 - r, 0], [u0 + r, v1 - r, Math.PI / 2], [u0 + r, v0 + r, Math.PI]])
      for (let i = 0; i <= n; i++) {const a = a0 + Math.PI / 2 * i / n; out.push([cu + r * Math.cos(a), cv + r * Math.sin(a)]);}
    return out;
  };
  // A polygon with its corners rounded (radius r, n steps a corner).
  const rounded = (pts, r, n = 4) => {
    const out = [];
    for (let i = 0; i < pts.length; i++) {
      const p = pts[i], a = pts[(i + pts.length - 1) % pts.length], b = pts[(i + 1) % pts.length];
      const da = [a[0] - p[0], a[1] - p[1]], db = [b[0] - p[0], b[1] - p[1]], la = Math.hypot(...da), lb = Math.hypot(...db);
      const ua = [da[0] / la, da[1] / la], ub = [db[0] / lb, db[1] / lb], half = Math.acos(Math.max(-1, Math.min(1, ua[0] * ub[0] + ua[1] * ub[1]))) / 2;
      const d = Math.min(r / Math.tan(half), la / 2, lb / 2), p0 = [p[0] + ua[0] * d, p[1] + ua[1] * d], p1 = [p[0] + ub[0] * d, p[1] + ub[1] * d];
      for (let k = 0; k <= n; k++) {
        const t = k / n, q0 = [p0[0] + (p[0] - p0[0]) * t, p0[1] + (p[1] - p0[1]) * t], q1 = [p[0] + (p1[0] - p[0]) * t, p[1] + (p1[1] - p[1]) * t];
        out.push([q0[0] + (q1[0] - q0[0]) * t, q0[1] + (q1[1] - q0[1]) * t]);
      }
    }
    return out;
  };
  // A line of width w along a polyline, lying flat at height h (each segment a quad).
  const stroke = (m, color, line, w, h) => {
    for (let i = 1; i < line.length; i++) {
      const [a, b] = [line[i - 1], line[i]], d = Math.hypot(b[0] - a[0], b[1] - a[1]), n = [-(b[1] - a[1]) / d * w / 2, (b[0] - a[0]) / d * w / 2];
      const e = [(b[0] - a[0]) / d * w / 2, (b[1] - a[1]) / d * w / 2];
      flat(m, color, [[a[0] + n[0] - e[0], a[1] + n[1] - e[1]], [b[0] + n[0] + e[0], b[1] + n[1] + e[1]], [b[0] - n[0] + e[0], b[1] - n[1] + e[1]], [a[0] - n[0] - e[0], a[1] - n[1] - e[1]]], h);
    }
  };
  // The outline of a closed polygon as a groove.
  const ring = (m, color, pts, w, h) => stroke(m, color, [...pts, pts[0]], w, h);
  // A closed six-sided solid from its bottom and top quads [[u, v, h] × 4],
  // each face wound to face away from the middle (flat shaded).
  const hexa = (m, color, bottom, top) => {
    const pts = [...bottom, ...top].map(([u, v, h]) => new T.Vector3(...P(u, v, h)));
    const mid = pts.reduce((a, p) => a.add(p), new T.Vector3()).multiplyScalar(1 / 8);
    const quads = [[0, 1, 2, 3], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]], tri = [];
    for (const q of quads) for (const [a, b, c] of [[q[0], q[1], q[2]], [q[0], q[2], q[3]]]) {
      const n = new T.Vector3().subVectors(pts[b], pts[a]).cross(new T.Vector3().subVectors(pts[c], pts[a]));
      const centre = pts[a].clone().add(pts[b]).add(pts[c]).multiplyScalar(1 / 3);
      tri.push(...(n.dot(centre.sub(mid)) < 0 ? [pts[a], pts[c], pts[b]] : [pts[a], pts[b], pts[c]]));
    }
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(tri.flatMap(p => p.toArray()), 3)); g.computeVertexNormals();
    put(m, g, color);
  };
  // MSI's lettering flat at height h: the line's start (u, v) at the letters'
  // foot, reading along `along` with their tops toward `up` (unit [du, dv]),
  // `height` the cap height in mm, `width` (when given) the whole line's length
  // (the letters stretched to it), `slant` the letters' lean (tan of it).
  const letters = (m, color, str, {u, v, h, height, width = null, along = [1, 0], up = [0, -1], slant = 0, gap = 1.4}) => {
    const k = height / 10, kx = width ? width / (textUnits(str, gap) + 10 * slant) : k;
    let x = 0;
    for (const ch of str) {
      const [w, ...parts] = GLYPHS[ch];
      for (const part of parts) {
        const map = ([gx, gy]) => {const a = (x + gx + slant * gy) * kx, b = gy * k; return [u + along[0] * a + up[0] * b, v + along[1] * a + up[1] * b];};
        const o = Array.isArray(part) ? part : part.o, holes = Array.isArray(part) ? [] : part.h;
        flat(m, color, o.map(map), h, holes.map(hole => hole.map(map)));
      }
      x += w + gap;
    }
  };
  const markings = [];
  const mark = (label, width, height, [u, v, h], rotation, style = {}) => markings.push({parent: root, label, width, height, position: P(u, v, h), rotation, ...style});
  const lights = [];
  const lit = (name, what, geometry) => {
    const m = material(name, {color: 0x1a1c20, emissive: 0x000000, emissiveIntensity: 0, roughness: .3, metalness: 0});
    const mesh = new T.Mesh(geometry, m); mesh.name = `B550 TOMAHAWK · ${name}`;
    root.add(mesh); lights.push({name, what, mesh});
    return mesh;
  };

  // ---- the PCB, its holes and its print ------------------------------------------------
  {
    const Rr = 5, W = B550_DIMENSIONS.depth, H = B550_DIMENSIONS.height, arc = (cu, cv, a0) => Array.from({length: 6}, (_, i) => {const a = a0 + Math.PI / 2 * i / 5; return [cu + Rr * Math.cos(a), cv + Rr * Math.sin(a)];});
    const outline = [...arc(Rr, Rr, Math.PI), ...arc(W - Rr, Rr, -Math.PI / 2), ...NOTCH, ...arc(W - Rr, H - Rr, 0), ...arc(Rr, H - Rr, Math.PI / 2)];
    const holes = Object.values(B550_HOLES).map(([u, v]) => circle(u, v, B550_HOLE_DIAMETER / 2, 20));
    prism(mats.pcb, C.pcb, outline, [-B550_DIMENSIONS.pcb, 0], holes);
    // Each hole's plated ring and its sixteen vias, two on each of eight spokes.
    for (const [u, v] of Object.values(B550_HOLES)) {
      flat(mats.metal, C.pad, circle(u, v, 2.5, 24), .02, [circle(u, v, B550_HOLE_DIAMETER / 2, 20)]);
      for (let k = 0; k < 8; k++) for (const r of [3.1, 4.1]) flat(mats.metal, C.pad, circle(u + r * Math.cos(k * Math.PI / 4), v + r * Math.sin(k * Math.PI / 4), .3, 6), .02);
    }
    for (const band of BANDS) flat(mats.print, C.print, band, .01);
    // The dots, each a cell of the lattice; none on a hole's plated ring.
    for (const cell of DOT_CELLS.split(' ')) {
      const [A, B] = cell.split('.').map(Number), {p, a, b} = DOT_LATTICE, u = p * (A + a - B - b), v = p * (A + a + B + b);
      if (Object.values(B550_HOLES).some(([hu, hv]) => Math.hypot(u - hu, v - hv) < 2.5 + .6)) continue;
      flat(mats.print, C.dot, circle(u, v, .6, 10), .01);
    }
    // The gold line round the audio part and the light line along the left edge.
    stroke(mats.print, C.gold, GOLD_LINE, .7, .012);
    stroke(mats.print, C.print, EDGE_LINE, .8, .012);
  }

  // ---- the I/O shield and the rear connectors behind it --------------------------------
  const S = B550_IO_SHIELD, FACE = S.face, CONN = -1.14;
  const sockets = {};
  {
    // The plate's openings, each [v0, v1, h0, h1] or a circle [v, h, r].
    const OPEN = [
      {kind: 'button', circle: [11.6, 3.75, 2.25], id: 'flash-bios', name: 'the Flash BIOS button'},
      {kind: 'ps2', circle: [27.75, 24.9, 6.25], id: 'ps2', name: 'the PS/2 port'},
      {kind: 'usb-a', rect: [20.3, 33.5, 9.8, 15.8], tongue: 'black', id: 'usb2-upper', name: 'the upper USB 2.0 port'},
      {kind: 'usb-a', rect: [20.3, 33.5, 1.2, 7.4], tongue: 'black', id: 'usb2-lower', name: 'the lower USB 2.0 port'},
      {kind: 'dp', rect: [40.9, 58.8, 12.6, 19], id: 'dp', name: 'the DisplayPort'},
      {kind: 'hdmi', rect: [41.7, 57.9, 1.8, 6.6], id: 'hdmi', name: 'the HDMI port'},
      {kind: 'rj45', rect: [66.5, 80.4, 19.6, 31.2], id: 'lan', name: 'the 2.5 Gb network jack'},
      {kind: 'usb-a', rect: [66.9, 80.2, 9.8, 15.8], tongue: 'blue', id: 'usb5g-upper', name: 'the upper blue USB port'},
      {kind: 'usb-a', rect: [66.9, 80.2, 1.4, 7.4], tongue: 'blue', id: 'usb5g-lower', name: 'the lower blue USB port'},
      {kind: 'usb-a', rect: [90.9, 104.6, 9.8, 15.8], tongue: 'red', id: 'usb10g-a', name: 'the red USB port'},
      {kind: 'usb-c', rect: [92.6, 103.4, .9, 6.1], id: 'usb10g-c', name: 'the USB-C port'},
      {kind: 'sma', circle: [116.9, 26.1, 4.7], id: 'wifi-1', name: 'the upper Wi-Fi antenna socket'},
      {kind: 'sma', circle: [116.9, 8.6, 4.7], id: 'wifi-2', name: 'the lower Wi-Fi antenna socket'},
      {kind: 'audio', circle: [131.2, 29.7, 3.9], color: 'black', id: 'audio-cs', name: 'the centre and subwoofer jack'},
      {kind: 'audio', circle: [131.2, 18.5, 3.9], color: 'black', id: 'audio-rs', name: 'the rear speaker jack'},
      {kind: 'audio', circle: [143.3, 29.7, 3.9], color: 'black', id: 'audio-in', name: 'the line-in jack'},
      {kind: 'audio', circle: [143.3, 18.5, 3.9], color: 'red', id: 'audio-out', name: 'the line-out jack'},
      {kind: 'audio', circle: [143.3, 7.35, 3.9], color: 'black', id: 'audio-mic', name: 'the microphone jack'},
      {kind: 'spdif', rect: [126.4, 136.4, 1.9, 12.3], id: 'spdif', name: 'the optical S/PDIF output'},
    ];
    const zy = (v, h) => {const [, y, z] = P(0, v, h); return [z, y];};
    const plate = new T.Shape(), [pv0, pv1] = S.v, [ph0, ph1] = S.h;
    {const [a, b] = zy(pv0 + .25, ph0 + .25), [c, d] = zy(pv1 - .25, ph1 - .25); plate.moveTo(a, b); plate.lineTo(c, b); plate.lineTo(c, d); plate.lineTo(a, d); plate.closePath();}
    const pathRect = (p, v0, v1, h0, h1) => {const [a, b] = zy(v0, h0), [c, d] = zy(v1, h1); p.moveTo(a, b); p.lineTo(c, b); p.lineTo(c, d); p.lineTo(a, d); p.closePath(); return p;};
    // A stadium (a pill) in (v, h), as points.
    const stadium = (v0, v1, h0, h1, n = 8) => {
      const r = (h1 - h0) / 2, out = [];
      for (let i = 0; i <= n; i++) {const a = -Math.PI / 2 + Math.PI * i / n; out.push([v1 - r + r * Math.cos(a), (h0 + h1) / 2 + r * Math.sin(a)]);}
      for (let i = 0; i <= n; i++) {const a = Math.PI / 2 + Math.PI * i / n; out.push([v0 + r + r * Math.cos(a), (h0 + h1) / 2 + r * Math.sin(a)]);}
      return out;
    };
    const pathPts = (p, pts) => {pts.forEach(([v, h], i) => {const [a, b] = zy(v, h); i ? p.lineTo(a, b) : p.moveTo(a, b);}); p.closePath(); return p;};
    // A flat outline in (v, h) standing on the rear face from u0 to u1.
    const rearPrism = (m, color, pts, u0, u1) => {
      const sh = pathPts(new T.Shape(), pts), rg = new T.ExtrudeGeometry(sh, {depth: u1 - u0, bevelEnabled: false, curveSegments: 8});
      rg.applyMatrix4(new T.Matrix4().makeRotationY(-Math.PI / 2)); put(m, at(rg, [datum.rear + u1, 0, 0]), color);
    };
    for (const o of OPEN) {
      if (o.kind === 'usb-c') {const [v0, v1, h0, h1] = o.rect; plate.holes.push(pathPts(new T.Path(), stadium(v0 - .5, v1 + .5, h0 - .5, h1 + .5).reverse()));}
      else if (o.rect) {const [v0, v1, h0, h1] = o.rect; plate.holes.push(pathRect(new T.Path(), v0 - .4, v1 + .4, h0 - .4, h1 + .4));}
      else {const [v, h, r] = o.circle, [z, y] = zy(v, h); plate.holes.push(new T.Path().absarc(z, y, r + .3, 0, Math.PI * 2, true));}
    }
    // The shape is drawn in (z, y); a quarter turn about Y lays it on the rear face.
    const toRear = new T.Matrix4().makeRotationY(-Math.PI / 2);
    const g = new T.ExtrudeGeometry(plate, {depth: .8, bevelEnabled: false, curveSegments: 16}); g.applyMatrix4(toRear);
    put(mats.shield, at(g, [datum.rear + FACE + .8, 0, 0]), C.ioplate);
    // The frame round the plate, a bright rim reaching 3 mm into the case.
    for (const [v0, v1, h0, h1] of [[pv0, pv1, ph1 - .6, ph1], [pv0, pv1, ph0, ph0 + .6], [pv0, pv0 + .6, ph0, ph1], [pv1 - .6, pv1, ph0, ph1]]) box(mats.metal, C.frame, [FACE, FACE + 3], [v0, v1], [h0, h1]);
    box(mats.metal, C.frame, [FACE - .3, FACE + .05], [pv0 + .25, pv1 - .25], [ph1 - 1.4, ph1 - .25]);
    box(mats.metal, C.frame, [FACE - .3, FACE + .05], [pv0 + .25, pv1 - .25], [ph0 + .25, ph0 + 1.2]);
    // Its flange: a bright rim about 2 mm wide all round, outside the aperture, where it
    // rests against the inside of a case's back panel (MSI's rear picture).
    for (const [v0, v1, h0, h1] of [[pv0 - 2.1, pv1 + 2.1, ph1, ph1 + 1.7], [pv0 - 2.1, pv1 + 2.1, ph0 - 1.7, ph0], [pv0 - 2.1, pv0, ph0, ph1], [pv1, pv1 + 2.1, ph0, ph1]])
      box(mats.metal, C.frame, [FACE + .9, FACE + 1.4], [v0, v1], [h0, h1]);
    // The connectors' bodies behind it, each from its face to its depth on the board.
    for (const [v0, v1, h1, depth, c] of [[9, 14.2, 7.2, 7, 'black'], [19.4, 35.4, 31.4, 22, 'black'], [40.4, 59.4, 20, 17.5, 'steel'], [65.6, 81.4, 32, 25.7, 'steel'],
      [90.4, 105.2, 16.6, 17, 'steel'], [124.8, 149.8, 36.4, 20.6, 'black']]) box(c === 'black' ? mats.plastic : mats.metal, c === 'black' ? C.black : C.nickel, [CONN, depth], [v0, v1], [0, h1]);
    // Each opening's insides, by kind.
    const outward = [-1, 0, 0];
    for (const o of OPEN) {
      if (o.rect) {
        const [v0, v1, h0, h1] = o.rect;
        if (o.kind === 'usb-a') {
          box(mats.metal, C.steel, [FACE - .4, FACE + .9], [v0 - .4, v1 + .4], [h0 - .4, h1 + .4]);
          box(mats.hole, null, [FACE - .45, FACE + 9], [v0 + .4, v1 - .4], [h0 + .4, h1 - .4]);
          box(mats.plastic, o.tongue === 'black' ? C.black : C[o.tongue], [FACE - .5, FACE + 9], [v0 + 1.2, v1 - 1.2], [h1 - 2.6, h1 - 1]);
        } else if (o.kind === 'usb-c') {
          // A pill: the steel shell, its opening, the tongue across it.
          rearPrism(mats.metal, C.steel, stadium(v0, v1, h0, h1), FACE - .4, FACE + .9);
          rearPrism(mats.hole, null, stadium(v0 + .6, v1 - .6, h0 + .6, h1 - .6), FACE - .45, FACE + 6);
          box(mats.plastic, C.black, [FACE - .5, FACE + 7], [v0 + 2.2, v1 - 2.2], [(h0 + h1) / 2 - .35, (h0 + h1) / 2 + .35]);
        } else if (o.kind === 'dp' || o.kind === 'hdmi') {
          // The shells' own outlines (MSI's rear picture): the DisplayPort a
          // rectangle with its lower corner toward the board's top edge cut off,
          // the HDMI wider at its top, both its lower corners cut.
          const c = o.kind === 'dp' ? 2.2 : 1.8;
          const outline = (i) => o.kind === 'dp' ? [[v0 + i, h0 + c], [v0 + c, h0 + i], [v1 - i, h0 + i], [v1 - i, h1 - i], [v0 + i, h1 - i]]
            : [[v0 + i, h1 - i], [v0 + i, h0 + c + i * .4], [v0 + c + i * .4, h0 + i], [v1 - c - i * .4, h0 + i], [v1 - i, h0 + c + i * .4], [v1 - i, h1 - i]];
          rearPrism(mats.metal, C.steel, outline(-.3), FACE - .4, FACE + .9);
          rearPrism(mats.hole, null, outline(.6), FACE - .45, FACE + 8);
          box(mats.plastic, C.black, [FACE - .5, FACE + 8], [v0 + 2.4, v1 - 2.4], [(h0 + h1) / 2 - .5, (h0 + h1) / 2 + .5]);
        } else if (o.kind === 'rj45') {
          box(mats.metal, C.nickel, [FACE - .4, FACE + .9], [v0, v1], [h0, h1]);
          box(mats.hole, null, [FACE - .45, FACE + 14], [v0 + 1.4, v1 - 1.4], [h0 + 1, h1 - 3.2]);
          box(mats.plastic, C.gold, [FACE - .5, FACE + .2], [v0 + .4, v0 + 1.2], [h1 - 2.6, h1 - 1]);
          box(mats.plastic, C.pad, [FACE - .5, FACE + .2], [v1 - 1.2, v1 - .4], [h1 - 2.6, h1 - 1]);
        } else if (o.kind === 'spdif') {
          box(mats.plastic, C.black, [FACE - .6, FACE + 1], [v0, v1], [h0, h1]);
          box(mats.plastic, C.grey, [FACE - .7, FACE - .5], [v0 + 2.4, v1 - 2.4], [h0 + 2.6, h1 - 2.6]);
        }
        sockets[o.id] = {position: P(FACE - .5, (v0 + v1) / 2, (h0 + h1) / 2), outward, kind: o.kind, name: o.name};
      } else {
        const [v, h, r] = o.circle, tube = (m, color, u0, u1, outer, inner, n = 28) => {
          const s = new T.Shape().absarc(0, 0, outer, 0, Math.PI * 2); s.holes.push(new T.Path().absarc(0, 0, inner, 0, Math.PI * 2, true));
          const rg = new T.ExtrudeGeometry(s, {depth: u1 - u0, bevelEnabled: false, curveSegments: n}); rg.rotateY(-Math.PI / 2);
          put(m, at(rg, P(u1, v, h)), color);
        };
        const disc = (m, color, u, rr) => {const dg = new T.CircleGeometry(rr, 24); dg.rotateY(-Math.PI / 2); put(m, at(dg, P(u, v, h)), color);};
        if (o.kind === 'audio') {
          tube(mats.metal, C.steel, FACE - 1.1, FACE + 1, r, r - .35);
          tube(mats.plastic, o.color === 'red' ? C.red : C.black, FACE - 1.2, FACE + 1, r - .35, 1.9);
          disc(mats.hole, null, FACE - .3, 1.9);
          // The line-out jack's light grey square printed round it.
          if (o.color === 'red') box(mats.shield, C.pad, [FACE - .12, FACE - .02], [136.9, 148.3], [13, 23.4]);
        } else if (o.kind === 'ps2') {
          tube(mats.metal, C.steel, FACE - .8, FACE + 1, r, r * .78);
          disc(mats.plastic, C.black, FACE - .2, r * .78);
          for (const [dv, dh] of [[-1.7, 1.4], [1.7, 1.4], [-2.6, -.6], [2.6, -.6], [-1, -2.3], [1, -2.3]]) {
            const pg = new T.CircleGeometry(.4, 10); pg.rotateY(-Math.PI / 2); put(mats.hole, at(pg, P(FACE - .25, v + dv, h + dh)), null);
          }
        } else if (o.kind === 'button') {
          tube(mats.metal, C.steel, FACE - .6, FACE + .2, r + .6, r);
          disc(mats.plastic, C.black, FACE - 1.1, r);
        } else if (o.kind === 'sma') {
          const nut = new T.CylinderGeometry(r, r, 2.4, 28); nut.rotateZ(Math.PI / 2); put(mats.metal, at(nut, P(FACE - 1.2, v, h)), C.brass);
          tube(mats.metal, C.brass, FACE - 9.5, FACE - 2.4, r * .66, r * .4, 20);
          const pin = new T.CylinderGeometry(.5, .5, 6, 8); pin.rotateZ(Math.PI / 2); put(mats.metal, at(pin, P(FACE - 6.5, v, h)), C.brass);
        }
        sockets[o.id] = {position: P(FACE - .5, v, h), outward, kind: o.kind, name: o.name};
      }
    }
    // MAG on the shield, MSI's mark slanted: it reads up the plate, the
    // letters' tops toward the board's top edge (MSI's rear picture: h 22.6 to
    // 37.6, v 95.1 to 101.5).
    {
      const k = 6.4 / 10, kx = 15 / (textUnits('MAG', 1.6) + 10 * .58);
      let x = 0;
      for (const ch of 'MAG') {
        const [w, ...parts] = GLYPHS[ch];
        for (const part of parts) {
          const o = Array.isArray(part) ? part : part.o, holes = Array.isArray(part) ? [] : part.h;
          const pts = pl => pl.map(([gx, gy]) => {const [, y, z] = P(0, 101.5 - gy * k, 22.6 + (x + gx + .58 * gy) * kx); return new T.Vector2(z, y);});
          const sh = new T.Shape(pts(o));
          for (const hole of holes) sh.holes.push(new T.Path(pts(hole)));
          const sg = new T.ShapeGeometry(sh); sg.applyMatrix4(toRear); put(mats.print, at(sg, [datum.rear + FACE - .04, 0, 0]), lin(0xb4b8bc));
        }
        x += w + 1.6;
      }
    }
  }

  // ---- the I/O cover and the VRM plates beside it ----------------------------------------
  {
    const TOP = IO_H, under = TOP - 2.5;
    // The hood's top plate, brushed; the matte msi plate is its lower part.
    prism(mats.sink, C.sink, [[0, 0], [20, 0], [49.5, 29.5], [49.5, 130.6], [43.9, 136.8], [37.5, 139.5], [0, 102]], [under, TOP], [], .3);
    slab(mats.matte, C.plate, MSI_PLATE, (u, v) => plateTop(u, v) - 2.5, plateTop);
    // Its walls: along the shield, across the top end and down the chamfer;
    // a lip round its open lower edges.
    prism(mats.sink, C.sinkDark, [[0, 0], [1.6, 0], [1.6, 102], [0, 102]], [8, under]);
    slab(mats.sink, C.sinkDark, [[0, 102], [1.6, 103.6], [1.6, 157.7], [0, 157.7]], () => 8, (u, v) => plateTop(u, v) - 2.5);
    prism(mats.sink, C.sinkDark, [[0, 0], [20, 0], [20, 1.6], [0, 1.6]], [8, under]);
    prism(mats.sink, C.sinkDark, [[20, 0], [49.5, 29.5], [48.4, 30.6], [18.9, 1.6]], [12, under]);
    slab(mats.matte, C.plate, [[0, 157.7], [20.2, 157.7], [37.5, 139.5], [36.8, 138.1], [19.6, 156.1], [0, 156.1]], (u, v) => plateTop(u, v) - 5, (u, v) => plateTop(u, v) - 2.5);
    prism(mats.sink, C.sinkDark, [[37.5, 139.5], [43.9, 136.8], [43.3, 135.4], [36.8, 138.1]], [TOP - 5, under]);
    // The fold: a thin bright chamfer between the brushed top and the plate.
    stroke(mats.metal, C.sinkEdge, [[.3, FOLD(.3)], [37.6, FOLD(37.6)]], .35, TOP + .02);
    // The grooves and the screw boss on the top, the dimples in their field.
    for (const line of IO_GROOVES) stroke(mats.sink, C.groove, line, .4, TOP + .02);
    stroke(mats.sink, C.groove, Array.from({length: 13}, (_, i) => {const a = (205 - i * 12.5) * Math.PI / 180; return [IO_SCREW[0] + 3.95 * Math.cos(a), IO_SCREW[1] + 3.95 * Math.sin(a)];}), .4, TOP + .02);
    flat(mats.sink, C.groove, circle(...IO_SCREW, 1.9, 20), TOP + .02, [circle(...IO_SCREW, 1.3, 16)]);
    flat(mats.sink, C.sinkDark, circle(...IO_SCREW, 1.3, 16), TOP + .01);
    for (let i = -2; i < 10; i++) for (let j = 0; j < 48; j++) {
      if ((i + j) % 2) continue;
      const u = 19.5 + 2.75 * i, v = 15.25 + 2.75 * j;
      if (ioDotField(u, v)) flat(mats.sink, C.groove, circle(u, v, .72, 10), TOP + .02);
    }
    // The plate's inset panel and the msi mark on it.
    ring(mats.matte, C.groove, rounded(MSI_PANEL, 2.4), .35, (u, v) => plateTop(u, v) + .02);
    letters(mats.print, lin(0x121315), 'msi', {u: 5.85, v: 151.0, h: (u, v) => plateTop(u, v) + .03, height: 4.25, width: 15.15, slant: .36, gap: 1.8});
    // The VRM plates and the core they stand out from.
    prism(mats.sink, C.sinkDark, [[49.5, 24], [56, 24], [56, vrmFoot(56)], [49.5, 130.6]], [6, 36]);
    for (const [h0, h1, uf] of VRM_PLATES) {
      const topEnd = u => 24 + (u - 49.5) * .5;
      const outline = [[49.5, topEnd(49.5)], [uf - 1.2, topEnd(uf - 1.2)], [uf, topEnd(uf) + 1.2], [uf, vrmFoot(uf)], [49.5, 130.6]];
      prism(mats.sink, C.sink, outline, [h0, h1], [], .5);
      stroke(mats.metal, C.sinkEdge, [[uf - .25, topEnd(uf) + 1.6], [uf - .25, vrmFoot(uf) - .6]], .45, h1 + .01);
    }
    // The top plate's slots, a column of short dark dashes.
    for (let k = 0; k < 16; k++) {const v = 43 + 2.2 * k; flat(mats.sink, C.groove, [[53.0, v], [55.5, v - .35], [55.5, v + .75], [53.0, v + 1.1]], 41.82);}
    // The base the plates stand on, over the VRM.
    prism(mats.sink, C.sink, [[49.5, 14], [72.3, 14], [73.5, 15.2], [73.5, vrmFoot(73.5)], [49.5, 130.6]], [4, 22], [], .5);
    stroke(mats.metal, C.sinkEdge, [[73.25, 16], [73.25, vrmFoot(73.5) - .6]], .45, 22.01);
  }

  // ---- the top VRM cover -----------------------------------------------------------------
  {
    const back = TOP_BACK, top = TOP_H;
    // The core the plates stand out from, over the VRM.
    prism(mats.sink, C.sinkDark, rect(76, 158, back + .7, 12), [0.5, top - 3]);
    for (const [h0, h1, uL, uR, vF] of TOP_PLATES) {
      prism(mats.sink, C.sink, [[uL, back], [uR - 8, back], [uR, back + 8], [uR, vF], [uL + 6, vF], [uL, vF - 6]], [h0, h1], [], .4);
      stroke(mats.metal, C.sinkEdge, [[uL + 6.2, vF - .25], [uR - .2, vF - .25]], .4, h1 + .01);
    }
    // The raised MAG panel and the diagonal fins on the top plate.
    prism(mats.sink, C.sinkLight, roundRect(77.3, 119.3, 2.1, 8.6, 1.6), [top, top + .6]);
    ring(mats.sink, C.groove, roundRect(77.3, 119.3, 2.1, 8.6, 1.6), .35, top + .62);
    for (const u of TOP_RIBS) prism(mats.sink, C.sink, [[u, back + .3], [u + 3.2, back + .3], [Math.min(u + 3.2 + 11, 160.6), 13.1], [Math.min(u + 11, 160.6), 13.1]], [top, top + 1.4], [], .3);
    flat(mats.sink, C.groove, rect(80, 158, 10.6, 11.1), top + .02);
    letters(mats.print, lin(0x101113), 'MAG', {u: 80.0, v: 7.1, h: top + .63, height: 3.5, width: 14.5, slant: .58, gap: 1.6});
  }

  // ---- the 8-pin and the choke beside it -----------------------------------------------
  box(mats.plastic, C.black, [40.7, 57.6], [1.9, 11.4], [0, 13]);
  for (let i = 0; i < 4; i++) for (let j = 0; j < 2; j++) box(mats.hole, null, [41.6 + i * 4.2, 44.8 + i * 4.2], [2.7 + j * 4.3, 6.1 + j * 4.3], [13, 13.05]);
  box(mats.plastic, C.black, [47.1, 54.8], [.5, 1.9], [6, 11]);
  box(mats.plastic, C.choke, [57.4, 63.2], [1.4, 13.6], [0, 9.6]);

  // ---- the AM4 socket and its retention brackets -------------------------------------------
  {
    // The body (u 104.4 to 156, v 69.5 to 114 on both straight-down views laid
    // flat at its top), grey, the lever's housing along its right side with
    // its windows.
    box(mats.plastic, C.socket, [104.4, 145.5], [69.5, 114], [0, 3.6]);
    box(mats.plastic, C.socketDark, [145.5, 156], [69.5, 114], [0, 4.4]);
    for (const [v0, v1] of [[74.8, 79], [88.8, 93], [102.8, 107]]) box(mats.hole, null, [152.6, 154], [v0, v1], [4.4, 4.45]);
    for (const [v0, v1] of [[82.4, 85.2], [96.4, 99.2]]) box(mats.hole, null, [153.6, 154.3], [v0, v1], [4.4, 4.45]);
    // The latch's teeth along the pin field, and SOCKET AM4 moulded along the housing.
    for (const [v0, v1] of [[73.9, 75.4], [80.4, 81.6], [86, 88], [94, 95.5], [100.3, 101.5], [107, 108.2]]) box(mats.hole, null, [145.9, 147.3], [v0, v1], [4.4, 4.45]);
    letters(mats.print, lin(0x3a3b3e), 'SOCKET AM4', {u: 149.4, v: 80.6, h: 4.42, height: 2, width: 22, along: [0, 1], up: [1, 0], gap: 1.6});
    // The pin field: drawn as a grid of dark lines at the pins' pitch, about 1 mm.
    for (let k = 0; k <= 39; k++) {
      flat(mats.plastic, C.socketHole, rect(106 + k, 106.2 + k, 71, 111.5), 3.62);
      flat(mats.plastic, C.socketHole, rect(106, 145.2, 71.1 + k * 1.03, 71.3 + k * 1.03), 3.62);
    }
    // Its middle: the board seen through it, with the capacitors standing there.
    box(mats.plastic, C.socketHole, [119.5, 131], [85, 96.5], [3.6, 3.63]);
    ring(mats.plastic, C.socketRim, rect(119.1, 131.4, 84.6, 96.9), .7, 3.64);
    for (let r = 0; r < 3; r++) for (let c = 0; c < 6; c++) {
      const u = 120.6 + 1.55 * c, v = 86.6 + 3.6 * r;
      box(mats.metal, C.gold, [u, u + 1], [v, v + 1.9], [3.63, 3.9]);
      box(mats.metal, C.steel, [u + .1, u + .9], [v + .55, v + 1.35], [3.9, 3.92]);
    }
    for (let k = 0; k < 4; k++) box(mats.metal, C.gold, [129.6, 130.4], [86.2 + 2.2 * k, 87.2 + 2.2 * k], [3.63, 3.85]);
    // The lever, closed along the foot, its end bent up into the housing.
    {const g = new T.CylinderGeometry(.8, .8, 52.4, 10); g.rotateZ(Math.PI / 2); put(mats.metal, at(g, P(125.8, 114.5, 3.2)), C.chrome);}
    hexa(mats.metal, C.chrome, [[151.6, 113.8, 2.4], [152.8, 113.8, 2.4], [154.4, 112.1, 2.4], [153.2, 112.1, 2.4]], [[151.6, 113.8, 4], [152.8, 113.8, 4], [154.4, 112.1, 4], [153.2, 112.1, 4]]);
    box(mats.metal, C.chrome, [99.4, 100.4], [113.6, 116.2], [2.4, 4]);
    // The printed frame round it, the pin 1 dot and CPU1.
    ring(mats.print, C.silk, rect(103.9, 158, 69.2, 118), .35, .02);
    flat(mats.print, C.silk, circle(103.8, 68.2, .55, 10), .02);
    letters(mats.print, C.silk, 'CPU1', {u: 153, v: 68.9, h: .03, height: 1.5, width: 4.5, gap: 2});
    // The QR label beside it.
    flat(mats.print, C.white, rect(163.4, 168.6, 85.6, 90.8), .25);
    for (const [a, b, c, d] of [[163.8, 165.4, 86, 87.6], [166.6, 168.2, 86, 87.6], [163.8, 165.4, 88.8, 90.4], [165.9, 166.7, 87.2, 88.2], [167, 168, 88.6, 90], [165.6, 166.4, 89.2, 90.4]])
      flat(mats.print, C.black, rect(a, b, c, d), .27);
    // The two retention brackets, black and glossy: a base plate toward the
    // socket (the manual's outline), an upper body over the screws' line whose
    // top dips in a saddle between the screws' bosses, the clip's lug in the
    // middle reaching away from the socket; Phillips screws, chrome. Left out
    // with `brackets: false`.
    const {u: bu, v: bv, du, dv} = B550_RETENTION;
    // The saddle's height along the bracket (s from its middle): high at the
    // bosses, low in the middle (KitGuru's side views).
    const saddle = x => {const a = Math.abs(x); return a >= 22 ? 8.3 : a <= 6 ? 5.3 : 5.3 + 3 * (1 - Math.cos(Math.PI * (a - 6) / 16)) / 2;};
    for (const side of brackets ? [-1, 1] : []) {
      const vs = bv + side * dv, V = t => vs + side * t;     // t: out from the screws' line, away from the socket
      const Pt = (x, t, h) => P(bu + x, V(t), h);
      // The base: its edge toward the socket 10 mm from the screws, chamfered ends.
      prism(mats.gloss, C.bracket, [[-32.5, -6.6], [-30.4, -6.6], [-24.6, -10], [24.6, -10], [30.4, -6.6], [32.5, -6.6], [32.5, 1.4], [-32.5, 1.4]].map(([x, t]) => [bu + x, V(t)]), [0, 2.4], [], .35);
      // The body: from 1.6 out to 4.4 toward the socket, its top the saddle, smooth.
      {
        const N = 32, pos = [], nor = [], push = (q, n) => {pos.push(...q); nor.push(...n);};
        const x = k => -24 + 48 * k / N, slope = xx => (saddle(xx + .01) - saddle(xx - .01)) / .02;
        for (let k = 0; k < N; k++) {
          const xa = x(k), xb = x(k + 1);
          const na = new T.Vector3(-slope(xa), 0, 1).normalize().toArray(), nb = new T.Vector3(-slope(xb), 0, 1).normalize().toArray();
          const a0 = Pt(xa, 1.6, saddle(xa)), a1 = Pt(xa, -4.4, saddle(xa) - .4), b0 = Pt(xb, 1.6, saddle(xb)), b1 = Pt(xb, -4.4, saddle(xb) - .4);
          const flip = side > 0;
          for (const [q, n] of (flip ? [[a0, na], [b0, nb], [b1, nb], [a0, na], [b1, nb], [a1, na]] : [[a0, na], [b1, nb], [b0, nb], [a0, na], [a1, na], [b1, nb]])) push(q, n);
          // The two long faces.
          const out = [0, side < 0 ? 1 : -1, 0].map(c => c), inn = out.map(c => -c);
          const c0 = Pt(xa, 1.6, 2.3), c1 = Pt(xb, 1.6, 2.3), d0 = Pt(xa, -4.4, 2.3), d1 = Pt(xb, -4.4, 2.3);
          for (const q of (flip ? [c0, c1, b0, c0, b0, a0] : [c0, b0, c1, c0, a0, b0])) push(q, out);
          for (const q of (flip ? [d0, a1, b1, d0, b1, d1] : [d0, b1, a1, d0, d1, b1])) push(q, inn);
        }
        const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setAttribute('normal', new T.Float32BufferAttribute(nor, 3));
        put(mats.gloss, g, C.bracket);
      }
      // The bosses round the screws, and the lug.
      for (const x of [-du, du]) cylinder(mats.gloss, C.bracket, bu + x, vs, 0, 8.3, 4.7, 4.5, 28);
      prism(mats.gloss, C.bracket, rounded([[-3.4, -4.4], [3.4, -4.4], [3.4, 6.5], [-3.4, 6.5]].map(([x, t]) => [bu + x, V(t)]), 1, 3), [0, 5.6], [], .3);
      hexa(mats.gloss, C.bracket, [[bu - 3.4, V(1.6), 5.6], [bu + 3.4, V(1.6), 5.6], [bu + 3.4, V(5.2), 5.6], [bu - 3.4, V(5.2), 5.6]],
        [[bu - 3.4, V(1.6), 7.2], [bu + 3.4, V(1.6), 7.2], [bu + 3.4, V(4.2), 6.2], [bu - 3.4, V(4.2), 6.2]]);
      // The screws: domed heads with their cross.
      for (const x of [-du, du]) {
        cylinder(mats.metal, C.chrome, bu + x, vs, 8.3, 9.1, 3.6, 3.6, 28);
        cylinder(mats.metal, C.chrome, bu + x, vs, 9.1, 9.8, 3.6, 2.5, 28);
        for (const [a, b] of [[[-1.9, -.32], [1.9, .32]], [[-.32, -1.9], [.32, 1.9]]]) box(mats.hole, null, [bu + x + a[0], bu + x + b[0]], [vs + a[1], vs + b[1]], [9.6, 9.82]);
      }
    }
  }

  // ---- capacitors, chokes and chips in view ------------------------------------------------
  {
    // Solid capacitors: aluminium cans, a dark top with its pale vent cross.
    const caps = [[116.5, 31], [123.7, 31], [131, 31], [138.2, 31], [78, 49], [78, 56], [78, 63], [78, 71.5], [78, 78.5], [78, 85.5],
      [172.6, 69.8], [174, 112.5], [218.5, 34.5], [225, 34.5], [220, 69], [220, 76.5], [219.6, 84], [224.5, 112.5], [224.5, 120.5], [238.2, 130],
      [46, 196.5], [55, 196.5], [45.3, 234.2], [54.5, 234.2]];
    for (const [u, v] of caps) {
      cylinder(mats.metal, C.can, u, v, 0, 7.4, 3, 3, 18); cylinder(mats.metal, C.can, u, v, 7.4, 7.7, 3, 2.75, 18);
      flat(mats.metal, C.canTop, circle(u, v, 2.55, 18), 7.72);
      ring(mats.plastic, C.canMark, circle(u, v, 2.6, 18), .22, 7.73);
      flat(mats.plastic, C.canMark, [[u - 1.7, v - .1], [u + 1.7, v - .1], [u + 1.7, v + .1], [u - 1.7, v + .1]], 7.74);
      flat(mats.plastic, C.canMark, [[u - .1, v - 1.7], [u + .1, v - 1.7], [u + .1, v + 1.7], [u - .1, v + 1.7]], 7.74);
    }
    // The small parts: flat light marks, the larger ones a little raised. None
    // on a mounting hole's plated ring or its vias (out to 4.4 mm, drawn with
    // the PCB): the marks there are the hole's own plating and vias, which the
    // straight-down views show as light as parts, and a box read there would
    // cap the hole a standoff's screw goes through.
    const onHole = (u0, v0, w, h) => Object.values(B550_HOLES).some(([u, v]) => Math.hypot(Math.max(u0 - u, 0, u - u0 - w), Math.max(v0 - v, 0, v - v0 - h)) < 4.5);
    for (let i = 0; i < SMALL_PARTS.length; i += 11) {
      const n = (a, b) => parseInt(SMALL_PARTS.slice(i + a, i + b), 36) / 10;
      const u0 = n(0, 3), v0 = n(3, 6), w = n(6, 8), h = n(8, 10), shade = [C.smdDim, C.smdMid, C.smdLight][SMALL_PARTS[i + 10]];
      if (onHole(u0, v0, w, h)) continue;
      if (w * h < 2) flat(mats.plastic, shade, rect(u0, u0 + w, v0, v0 + h), .35);
      else box(mats.plastic, shade, [u0, u0 + w], [v0, v0 + h], [0, .8]);
    }
    // Three small tinned packages at the fins' edge below the caps, each with two round pads beside it.
    for (const [v0, v1] of [[97.3, 104.1], [105.7, 112.5], [114.5, 122.5]]) {
      box(mats.metal, C.steel, [72.7, 75.3], [v0, v1], [0, 1.3]);
      box(mats.plastic, C.chip, [73.1, 74.9], [v0 + 1.2, v1 - 1.2], [1.3, 1.35]);
      for (const dv of [-.55, .55]) cylinder(mats.metal, C.steel, 75.9, (v0 + v1) / 2 + dv + .6, 0, .5, .38, .38, 10);
    }
    // The audio capacitors, gold.
    for (const [u, v] of [[15.5, 272.6], [22.2, 272.6], [15.5, 280.1], [22.2, 280.1], [29.4, 280.1]]) {
      cylinder(mats.plastic, C.goldCap, u, v, 0, 8.2, 3, 3, 18); flat(mats.metal, C.goldTop, circle(u, v, 2.6, 16), 8.22);
      flat(mats.plastic, C.canMark, [[u - 1.6, v - .1], [u + 1.6, v - .1], [u + 1.6, v + .1], [u - 1.6, v + .1]], 8.24);
    }
    // The memory's chokes and the flat shunt beside the DIMM slots.
    box(mats.plastic, C.choke, [217.4, 228.2], [54.6, 65.6], [0, 5]);
    box(mats.plastic, C.choke, [216.2, 223.4], [22.6, 29.8], [0, 4.2]);
    for (const u0 of [216.4, 223.6]) {
      box(mats.plastic, C.chip, [u0, u0 + 6], [48.4, 52.4], [0, 1]);
      for (let k = 0; k < 4; k++) {box(mats.metal, C.pad, [u0 + .6 + k * 1.4, u0 + 1.2 + k * 1.4], [47.6, 48.4], [0, .4]); box(mats.metal, C.pad, [u0 + .6 + k * 1.4, u0 + 1.2 + k * 1.4], [52.4, 53.2], [0, .4]);}
    }
    // The chips: the PWM controller beside the VRM, the Super I/O, the audio codec.
    box(mats.plastic, C.chip, [81.6, 88], [62, 73.6], [0, 1]);
    ring(mats.print, C.silk, rect(80.6, 89, 60.6, 75), .25, .02);
    box(mats.plastic, C.chip, [12, 27.5], [215, 228.5], [0, 1.6]);
    for (let k = 0; k < 14; k++) {
      box(mats.metal, C.pad, [11, 12], [215.6 + k * .92, 216 + k * .92], [0, .4]); box(mats.metal, C.pad, [27.5, 28.5], [215.6 + k * .92, 216 + k * .92], [0, .4]);
      box(mats.metal, C.pad, [12.6 + k * 1.02, 13 + k * 1.02], [214, 215], [0, .4]); box(mats.metal, C.pad, [12.6 + k * 1.02, 13 + k * 1.02], [228.5, 229.5], [0, .4]);
    }
    box(mats.plastic, C.chip, [15.4, 23.8], [254.6, 263], [0, 1.2]);
    // The CMOS battery in its holder: the holder's ring and latch, the coin cell.
    cylinder(mats.gloss, C.black, 87.7, 221, 0, 2.6, 11.6, 11.6, 36);
    box(mats.gloss, C.black, [84.7, 90.7], [230, 233.1], [0, 2.6]);
    cylinder(mats.metal, C.chrome, 87.7, 221, 2.6, 5.6, 10, 10, 40);
    flat(mats.metal, C.steel, circle(87.7, 221, 9.2, 40), 5.62);
    letters(mats.print, C.nickel, 'CR2032', {u: 80.8, v: 222.1, h: 5.64, height: 1.6, width: 13.8, gap: 2});
  }

  // ---- DIMM slots ---------------------------------------------------------------------------
  {
    const [v0, v1] = B550_DIMM_RUN;
    for (const u of Object.values(B550_DIMM_SLOTS)) {
      box(mats.plastic, C.dimm, [u - 3.5, u + 3.5], [v0 + 4, v1 - 4], [0, 6.6]);
      box(mats.hole, null, [u - .9, u + .9], [v0 + 7.9, 94.2], [6.6, 6.65]); box(mats.hole, null, [u - .9, u + .9], [99.5, 154.2], [6.6, 6.65]);
      for (const e of [-1, 1]) box(mats.plastic, C.rim, [u + e * 3.5 - (e > 0 ? .5 : 0), u + e * 3.5 + (e < 0 ? .5 : 0)], [v0 + 4, v1 - 4], [6.2, 6.62]);
      // The latch at the top end, its ribbed lever leaning out; the fixed end at the foot, its pale cap.
      box(mats.plastic, C.dimm, [u - 3.5, u + 3.5], [v0, v0 + 4], [0, 10]);
      // (its ribbed top over v 18 to 22 on both straight-down views)
      hexa(mats.plastic, C.dimm, [[u - 3.2, v0 - 1, 6], [u + 3.2, v0 - 1, 6], [u + 3.2, v0 + 3, 6], [u - 3.2, v0 + 3, 6]],
        [[u - 3.2, v0 - 3, 14.4], [u + 3.2, v0 - 3, 14.4], [u + 3.2, v0 + 1, 14.4], [u - 3.2, v0 + 1, 14.4]]);
      for (let k = 0; k < 4; k++) box(mats.plastic, C.latch, [u - 3, u + 3], [v0 - 2.6 + k * 1, v0 - 2.2 + k * 1], [14.4, 14.7]);
      box(mats.plastic, C.dimm, [u - 3.5, u + 3.5], [v1 - 4, v1 - 1.4], [0, 9]);
      // The fixed end's pale tab and the pin over it (both straight-down views).
      box(mats.plastic, C.dimmEnd, [u - 2.9, u + 3], [v1 - 1.9, v1 + 1.3], [0, 7.2]);
      box(mats.plastic, C.dimmEnd, [u - .7, u + .9], [v1 - 4.9, v1 - 2.7], [0, 7.6]);
    }
  }

  // ---- PCIe slots: the armoured x16, the x1s and the second x16 ------------------------
  {
    const x16 = 86.4, x1 = 24.9;
    for (const [name, v] of Object.entries(B550_PCIE_SLOTS)) {
      const len = name === 'PCI_E2' || name === 'PCI_E4' ? x1 : x16, u0 = B550_PCIE_START, u1 = u0 + len;
      box(mats.plastic, C.black, [u0, u1], [v - 3.3, v + 3.3], [0, 11.2]);
      box(mats.hole, null, [u0 + 1.6, u1 - 1], [v - .9, v + .9], [11.2, 11.25]);
      if (name !== 'PCI_E1') for (const e of [-1, 1]) box(mats.plastic, C.rim, [u0, u1], [v + e * 3.3 - (e > 0 ? .5 : 0), v + e * 3.3 + (e < 0 ? .5 : 0)], [10.8, 11.22]);
      if (name === 'PCI_E1') {
        // The steel armour: a bright shell over the slot, its lips round the opening.
        box(mats.metal, C.steel, [u0 - .6, u1 + 2.4], [v - 3.6, v - 3.2], [1, 11.6]); box(mats.metal, C.steel, [u0 - .6, u1 + 2.4], [v + 3.2, v + 3.6], [1, 11.6]);
        box(mats.metal, C.steel, [u0 - .6, u1 + 2.4], [v - 3.6, v - 1.15], [11.2, 11.6]); box(mats.metal, C.steel, [u0 - .6, u1 + 2.4], [v + 1.15, v + 3.6], [11.2, 11.6]);
        box(mats.metal, C.steel, [u0 - .6, u0], [v - 3.6, v + 3.6], [1, 11.6]); box(mats.metal, C.steel, [u1 + 1.8, u1 + 2.4], [v - 3.6, v + 3.6], [1, 11.6]);
      }
      if (len === x16) {
        // The retention latch at the slot's end.
        box(mats.plastic, C.black, [u1, u1 + 10.5], [v - 4, v + 4], [0, 9.6]);
        box(mats.plastic, C.black, [u1 + 10.5, u1 + 17.2], [v - 2.2, v + 2.2], [0, 7]);
        hexa(mats.plastic, C.black, [[u1 + 14, v - 2.2, 7], [u1 + 17.2, v - 2.2, 7], [u1 + 17.2, v + 2.2, 7], [u1 + 14, v + 2.2, 7]],
          [[u1 + 13, v - 2.2, 9.4], [u1 + 15.6, v - 2.2, 9.4], [u1 + 15.6, v + 2.2, 9.4], [u1 + 13, v + 2.2, 9.4]]);
      }
    }
  }

  // ---- M.2 covers --------------------------------------------------------------------------
  {
    const s1 = M2_SINK_1, s2 = M2_SINK_2;
    prism(mats.sink, C.sink, s1.outline, [2, s1.top], [], .5);
    // Its end plate, a recessed panel with the number, parted from the body by a slant.
    flat(mats.matte, C.sinkDark, rounded(s1.plate, 1.4), s1.top + .02);
    ring(mats.sink, C.groove, rounded(s1.plate, 1.4), .3, s1.top + .03);
    stroke(mats.sink, C.groove, [[58, 155.4], [68.7, 171.6]], .35, s1.top + .02);
    stroke(mats.metal, C.sinkEdge, [[s1.rib[0], s1.rib[2]], [s1.rib[1], s1.rib[2]]], .4, s1.top + .03);
    letters(mats.print, C.label, '01.', {u: 48.0, v: 167.5, h: s1.top + .04, height: 3.5, width: 5.5, gap: 1.6});
    letters(mats.print, lin(0x0e0f11), 'LIGHTNING GEN4 M.2', {u: 94.8, v: 156.2, h: s1.top + .03, height: 2.9, width: 44.5, gap: 1.6});
    prism(mats.sink, C.sink, s2.outline, [2, s2.top], [], .5);
    ring(mats.sink, C.groove, roundRect(...s2.panel, 2), .35, s2.top + .03);
    stroke(mats.metal, C.sinkEdge, [[s2.rib[0], s2.rib[2]], [s2.rib[1], s2.rib[2]]], .4, s2.top + .03);
    letters(mats.print, C.label, '02.', {u: 85.0, v: 272.6, h: s2.top + .04, height: 3.0, width: 7.0, gap: 1.6});
    for (const [sink, screws] of [[s1, s1.screws], [s2, s2.screws]]) for (const [u, v] of screws) {
      cylinder(mats.metal, C.nickel, u, v, sink.top, sink.top + .9, 2.4, 2.1, 18);
      box(mats.hole, null, [u - 1.4, u + 1.4], [v - .25, v + .25], [sink.top + .9, sink.top + .92]);
      box(mats.hole, null, [u - .25, u + .25], [v - 1.4, v + 1.4], [sink.top + .9, sink.top + .92]);
    }
  }
  // The second M.2 socket, at the end of its cover.
  box(mats.plastic, C.black, [150, 157.2], [255.6, 276.5], [0, 3]);

  // ---- the chipset cover and its light ----------------------------------------------------
  {
    prism(mats.sink, C.sink, CHIP_SINK, [2, CHIP_TOP], [], .8);
    prism(mats.sink, C.sinkLight, CHIP_CAP, [6, CHIP_TOP + .9], [], .5);
    flat(mats.sink, C.groove, rect(139.6, 221.4, CHIP_GROOVE - .3, CHIP_GROOVE + .3), CHIP_TOP + .02);
    for (const [u, v] of [[157.3, 200.25], [191.5, 200.25]]) {flat(mats.sink, C.groove, circle(u, v, 1.5, 16), CHIP_TOP + .03, [circle(u, v, 1, 12)]); flat(mats.sink, C.sinkDark, circle(u, v, 1, 12), CHIP_TOP + .02);}
    // The panel with the crosshair, the dimples, the band with TOMAHAWK.
    ring(mats.sink, C.groove, rounded([[142.5, 210.8], [180.2, 210.8], [191.3, 221.9], [191.3, 232.5], [142.5, 232.5]], 2.2), .35, CHIP_TOP + .03);
    for (const [a, b] of [[[171.3, 215.8], [173.4, 219.3]], [[171.3, 228.6], [173.4, 225.2]], [[177.5, 222], [181.7, 222]]]) stroke(mats.sink, C.groove, [a, b], .9, CHIP_TOP + .04);
    for (let n = 0; n < 7; n++) for (let u = n % 2 ? 187.9 : 185.2; u < 219.6; u += 5.65) {
      const v = 211.5 + 3.4 * n;
      if (u > 183.4 + (v - 211.5)) flat(mats.sink, C.groove, circle(u, v, .75, 12), CHIP_TOP + .03);
    }
    flat(mats.sink, C.sinkDark, roundRect(157.9, 220, 235.4, 245, 1.6), CHIP_TOP + .02);
    ring(mats.sink, C.groove, roundRect(157.9, 220, 235.4, 245, 1.6), .3, CHIP_TOP + .03);
    letters(mats.print, C.label, 'TOMAHAWK', {u: 175.2, v: 242.5, h: CHIP_TOP + .05, height: 4.7, width: 41.8, gap: 1.3});
    // Its light: a clear edge under the cover's top-left, shining onto the board toward the slots.
    const g = new T.ExtrudeGeometry(shape([[156.6, 186.6], [139.4, 194.4], [139.4, 233], [165.6, 255.4], [167.2, 254.2], [141, 232.2], [141, 195.4], [157.4, 188]]), {depth: 1.4, bevelEnabled: false});
    lit('Chipset light', 'the light strip under the chipset cover\'s edge, which shines onto the board toward the slots', at(g, [0, 0, datum.face + .6]));
  }

  // ---- connectors along the edges -----------------------------------------------------------
  {
    // The 24-pin, its latch toward the edge; the SATA ports in the notch.
    box(mats.plastic, C.black, [229.6, 239.1], [74.6, 125.1], [0, 13.4]);
    for (let i = 0; i < 12; i++) for (let j = 0; j < 2; j++) box(mats.hole, null, [230.4 + j * 4.3, 233.6 + j * 4.3], [75.6 + i * 4.2, 79 + i * 4.2], [13.4, 13.45]);
    box(mats.plastic, C.black, [239.1, 240.5], [98, 105.7], [5, 11]);
    for (const [v0, v1] of [[206.8, 224.4], [225.7, 243.3], [244.6, 262.2]]) {
      box(mats.plastic, C.black, [220, 237.4], [v0, v1], [0, 15.4]);
      for (const h of [2.2, 9.6]) box(mats.hole, null, [232.6, 237.45], [v0 + 2, v1 - 2], [h, h + 3.6]);
    }
    // Headers, black with their pins: [u0, u1, v0, v1, height]
    const HEADERS = [
      [177.6, 187.4, 1.6, 7.8, 11.6], [190.8, 200.6, 1.6, 7.8, 11.6], [213.9, 223.5, 3.2, 5.5, 8.4],
      [232.8, 239.1, 20.9, 30.7, 11.6], [232.8, 239.1, 35.8, 45.7, 11.6],
      [48.8, 58.6, 141.9, 148.1, 11.6], [62.9, 67.2, 133.4, 146.2, 8.4], [221.9, 228.1, 266.5, 276.3, 11.6],
      [188.3, 198, 287.8, 290.2, 8.4], [215.6, 225.2, 287.1, 289.4, 8.4], [230.3, 236.2, 296.6, 301.1, 8.4],
      [16.5, 29.7, 296.7, 301.7, 8.4], [46.8, 56.4, 297.8, 300.1, 8.4], [66.8, 76.6, 296, 302.2, 11.6],
      [87.4, 92.5, 298, 300.6, 8.4], [121.4, 131.2, 295.6, 301.9, 11.6], [135.8, 149, 296.3, 301.3, 8.4],
      [153.4, 166.6, 296.3, 301.3, 8.4], [200.2, 209.8, 297.7, 300.1, 8.4], [214.1, 227.2, 296.3, 301.3, 8.4],
      [98.3, 103.3, 227.8, 230.4, 8.4],
    ];
    for (const [u0, u1, v0, v1, h] of HEADERS) {
      // Its printed outline, about half a millimetre outside it (both straight-down views).
      ring(mats.print, C.silk, rect(u0 - .45, u1 + .45, v0 - .45, v1 + .45), .3, .02);
      // A fan header (11.6 high) is a shrouded 4-pin with its wall; the rest bare pins on a black base.
      if (h > 10) {box(mats.gloss, C.black, [u0, u1], [v0, v1], [0, 2.8]); box(mats.gloss, C.black, [u0, u1], [v0 + (v1 - v0) * .72, v1], [2.8, 6.4]); ring(mats.plastic, C.rim, rect(u0 + .15, u1 - .15, v0 + .15, v1 - .15), .3, 2.82);}
      else {box(mats.gloss, C.black, [u0, u1], [v0, v1], [0, 2.5]); ring(mats.plastic, C.rim, rect(u0 + .15, u1 - .15, v0 + .15, v1 - .15), .25, 2.52);}
      // Pins, a 2.54 mm grid along the longer side.
      const along = u1 - u0 >= v1 - v0, n = Math.max(1, Math.round((along ? u1 - u0 : v1 - v0) / 2.54)), m = Math.max(1, Math.round((along ? v1 - v0 : u1 - u0) / 2.54));
      for (let i = 0; i < n; i++) for (let j = 0; j < m; j++) {
        const pu = along ? u0 + (i + .5) * (u1 - u0) / n : u0 + (j + .5) * (u1 - u0) / m, pv = along ? v0 + (j + .5) * (v1 - v0) / m : v0 + (i + .5) * (v1 - v0) / n;
        box(mats.metal, C.pin, [pu - .32, pu + .32], [pv - .32, pv + .32], [2.5, h * .72]);
      }
    }
    // The front USB-C header: a steel shell with its slot.
    box(mats.gloss, C.black, [231.7, 239.8], [134.7, 152.5], [0, 6.2]);
    ring(mats.metal, C.nickel, rect(233.4, 238.1, 137.2, 150), .45, 6.22);
    box(mats.hole, null, [233.8, 237.7], [137.6, 149.6], [6.2, 6.25]);
    box(mats.plastic, C.grey, [235.3, 236.2], [138.8, 148.4], [6.25, 6.3]);
    // The 19-pin USB 3 header and the LED switch.
    ring(mats.print, C.silk, rect(172.55, 195.55, 295.35, 302.45), .3, .02);
    box(mats.plastic, C.black, [173, 195.1], [295.8, 302], [0, 9]);
    box(mats.hole, null, [174, 194.1], [296.8, 301], [9, 9.05]);
    box(mats.plastic, C.black, [93.8, 102.8], [297.2, 301.1], [0, 3.4]);
    box(mats.plastic, C.white, [96.6, 99.6], [298.4, 300], [3.4, 5]);
    // The four EZ Debug LEDs beside the 24-pin.
    for (const [i, name] of ['CPU', 'DRAM', 'VGA', 'BOOT'].entries()) {
      const g = new T.BoxGeometry(1.6, .8, .6), [x, y, z] = P(236.6, 63.6 + i * 2, .3);
      lit(`EZ Debug LED ${name}`, `the ${name} light of the four EZ Debug LEDs, lit only when that part fails at start`, at(g, [x, y, z]));
    }
  }

  // ---- prints on the board -------------------------------------------------------------------
  letters(mats.print, C.silk, 'msi', {u: 42.5, v: 206.4, h: .03, height: 3.6, width: 14.2, slant: .36, gap: 1.8});
  letters(mats.print, C.silk, 'MAG B550 TOMAHAWK MAX WIFI', {u: 61.0, v: 206.15, h: .03, height: 3.1, width: 75.0, gap: 1.5});
  // CORE BOOST and DDR4 BOOST read up the board, their tops toward the rear edge.
  letters(mats.print, C.silk, 'CORE BOOST', {u: 168.8, v: 63.1, h: .03, height: 3, width: 32.8, along: [0, -1], up: [-1, 0], slant: .3, gap: 1.6});
  letters(mats.print, C.silk, 'DDR4 BOOST', {u: 173.5, v: 63.1, h: .03, height: 3, width: 32.8, along: [0, -1], up: [-1, 0], slant: .3, gap: 1.6});
  mark('EZ Debug LED', 22, 2.4, [242.4, 86, .03], [0, 0, -Math.PI / 2], {color: '#c9cdd1', font: 'italic 700 64px system-ui,sans-serif'});
  // I/O prints on the shield's face, seen from behind the case: along the
  // board (+v) or up from it (+h).
  const ioMark = (label, width, height, v, h, up = false, color = '#c8ccd0') => markings.push({parent: root, label, width, height, position: P(FACE - .05, v, h),
    rotation: [Math.PI / 2, -Math.PI / 2, up ? Math.PI / 2 : 0], color, font: '600 64px system-ui,sans-serif'});
  ioMark('Flash BIOS Button', 22, 2.2, 11.6, 21, true); ioMark('DisplayPort', 13, 1.6, 38.6, 19, true); ioMark('HDMI', 7, 1.8, 38.6, 5.4, true);
  ioMark('2.5G', 7, 2.6, 64.3, 24.9, true); ioMark('Wi-Fi 6E', 7.4, 1.6, 113.2, 18, true); ioMark('TypeC', 5.2, 1.6, 105.2, 2.7, true);
  for (const h of [12.6, 4.4]) ioMark('SS', 3, 1.8, 63.6, h, true);
  for (const h of [12.6, 3.6]) ioMark('SS10', 4.4, 1.8, 87.6, h, true);
  // The audio jacks' and the optical output's names, beside them on the plate (MSI's rear picture).
  ioMark('CS-Out', 9.6, 1.9, 124.7, 30.5, true); ioMark('RS-Out', 9.6, 1.9, 124.7, 19.7, true); ioMark('SPDIF OUT', 11.6, 1.9, 124.7, 5.8, true);
  ioMark('L-in', 5.4, 1.8, 138, 30.6, true); ioMark('L-Out', 6.2, 1.8, 138, 20.2, true); ioMark('Mic-in', 6.4, 1.8, 138, 7.8, true);

  for (const [m, parts] of batches) {
    const mesh = new T.Mesh(mergeGeometries(T, parts), m);
    mesh.name = `B550 TOMAHAWK · ${m.name}`; mesh.castShadow = mesh.receiveShadow = true;
    root.add(mesh);
  }
  const holes = Object.fromEntries(Object.entries(B550_HOLES).map(([k, [u, v]]) => [k, P(u, v, -B550_DIMENSIONS.pcb)]));
  return {root, markings, sockets, lights, holes};
}
