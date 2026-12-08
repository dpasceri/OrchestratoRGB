/**
 * The Corsair HX1200i SHIFT power supply (black,
 * CP-9020267, model RPS0194), the kind with an iCUE LINK hub built in: its
 * box, covers and seams, the fan grille and the 140 mm fan behind it, the
 * SHIFT side with its eleven modular sockets in their printed boxes, the iCUE
 * LINK, USB and fan-speed ports and the spec label on the end inside the case,
 * the back with the AC inlet, switch and vent, the pressed top and every print,
 * each word drawn here as strokes, so nothing is left for a page to print. It
 * has no lights. Pure geometry: three.js comes in as T; no DOM, network,
 * storage or hardware.
 *
 * Units: millimetres. Its own frame, as it is usually fitted (fan down): the
 * origin is the middle of the box; +X from the back (the AC inlet) to the end
 * with the ports and the label; +Y up from the fan's face; +Z out of the side
 * printed CORSAIR and HX1200i SHIFT, so the SHIFT sockets face -Z.
 *
 * Size. Corsair's product page for CP-9020267 and its HXi SHIFT quick start
 * guide: 200 x 150 x 86 mm (the HX1000i SHIFT is 180 long), part 75-005790, a
 * 140 mm fan, Type 5 cables, 30 mm of room wanted beside the sockets in other
 * makers' cases. Hardware Busters' review lists 150 x 85 x 180, the HX1000i
 * SHIFT's length, and KitGuru's review of the HX1500i SHIFT (the same box)
 * 150 x 85 x 200. Hardware Busters' own photographs give 200: the SHIFT side
 * rectified at 200 puts the motherboard socket's nine rows of pins 3.00 mm
 * apart, their true pitch; both ends' outlines are 1.73 times as wide as
 * tall, 86.6 against 150, nearer Corsair's 86 than the reviews' 85. So
 * Corsair's size is drawn. The ATX12V design guide (rev. 1.1, figure 4): the
 * back's mounting holes, 6 mm in from the edges, 138 x 74 mm apart, and the
 * ones for the other way up; the photograph puts them within 0.4 mm of that.
 *
 * Traced. Every face from Hardware Busters' straight-on photographs of this
 * unit (2000 px), each rectified on its outline at its own scale and laid back
 * over the model drawn square on:
 * - the SHIFT side (9.03 px/mm, from the 3.00 mm pin pitch): the sockets'
 *   cut-outs, latches and pins, the printed boxes, the words set into them
 *   and the warning line under them, every letter's place and width measured
 *   (Corsair's squared lettering, 2.15 mm tall), seven screws, the seam under
 *   the top cover with a notch 79.4 mm each side of the middle, the fan
 *   cover's lip with its seam rising round a tab 25.5 mm wide under the
 *   warning line and four notches. The print stands 0.4 degrees off level on
 *   that unit; it is drawn level;
 * - the label side (9.155 px/mm): CORSAIR with the sails, HX1200i and the
 *   boxed SHIFT, traced as outlines (marching squares on a smoothed copy, to
 *   0.05 mm); its seam, 0.8 mm higher between two upright slots 50.8 mm apart,
 *   with a notch near each end;
 * - the back, turned over (it was photographed fan up): the vent's outline
 *   and its Ys, the inlet's flange, opening and pins, the rocker and its
 *   bezel, the sails and // HX1200i in white (each letter measured), the fan
 *   cover's tab and its two screws, the holes;
 * - the end with the label: the spec label with its black head (the logo and
 *   the model's name), its table, part number and totals, the regulatory
 *   lines (each line's place, height and length measured), the barcode, the
 *   warning triangles, the Hi-POT plate, the Q.C. ring and the certification
 *   marks in their measured boxes; the iCUE LINK group (two LINK ports, the
 *   USB-C, the 2-pin fan-speed socket, the printed frame, the LiNK badge with
 *   the sails in its hexagon, and – USB – TACH –, each letter measured), two
 *   screws, the fan cover's tab with its left screw and the HIGH VOLTAGE
 *   sticker over the right one (its words placed round it by angle, its bolt
 *   traced);
 * - the fan face: the grille's field, its edge where the Ys stop short in
 *   round ends, the screws in their pressed rings (124.5 mm apart, a 140 mm
 *   fan's; 123 to 124 on the photograph), CORSAIR in its plain strip; the fan
 *   sits 1.0 mm toward the back of the box's middle;
 * - the top (6 px/mm): the pressed field (its marks end 65.3 mm each side of
 *   the middle and 88.8 and 85.6 mm along, a plain border beyond), two
 *   hexagonal recesses with a hole in each and two round holes;
 * - the cross-section's chamfers, read on both ends' outlines: 5.2 mm across
 *   by 6.4 up on the fan side (the four corners give 5.1 to 5.6 by 6.1 to
 *   6.8), 4.65 by 5.35 on the top.
 * The grille and the back's vent are Corsair's interlocking Ys, each fitted to
 * its rectified photograph so the drawn holes' outlines run along the pressed
 * rims (the lattice's place, the arms' length and width): the grille 19.5 mm
 * between Ys in a row, rows 5.75 apart, arms 5.8 long and 3.3 wide, stems
 * toward the back; the vent 12.25 and 3.43, arms 3.4 by 2.0, stems up, and at
 * its edge only the arms more than half pressed, as on the photograph. The
 * top's pressed Ys repeat 23.0 mm across and 6.5 along (read by
 * autocorrelation on its photograph), which does not resolve their shape:
 * their arms (5.8 long, 2.8 wide) and the lattice's place are fitted to
 * Corsair's angled render of the top, drawn through a camera fitted to that
 * render on ten points of the SHIFT side and the end (to 5 px in 2,560).
 * Corsair's eleven gallery renders and the guide's line drawings were used for
 * shapes the photographs do not show square on, and for which way the fan
 * face's print reads; their fan is black, as the review's is.
 *
 * Estimates. Every depth a square-on picture cannot show: how far the
 * sockets, ports and openings are sunk, how proud the tabs, bezels, rocker and
 * screw heads stand (HX1200I_SHIFT_TAB has the back's), the inlet's pins'
 * length. The top's Ys' arms, fitted to a render, not measured. The fan's
 * blades: their count (seven) and sweep, read off the review's photograph of
 * the fan, half hidden by its cable and a plastic film, and Corsair's render,
 * not traced. The lettering is Corsair's squared capitals drawn with straight
 * strokes and rounded corners, each letter fitted to its measured place and
 * width, not traced outline by outline. The label's print under a millimetre
 * tall (the warnings in five languages, the addresses, the Chinese and Korean
 * words, the certificates' small lines and that unit's serial number) is
 * drawn as grey bars along its measured lines of words, its certification
 * marks plainly; the barcode is a pattern. Not drawn: what is seen through
 * the grilles inside.
 */
import { mergeGeometries } from './case-model.js';

export const HX1200I_SHIFT_DIMENSIONS = Object.freeze({length: 200, width: 150, height: 86});
export const HX1200I_SHIFT_INFO = Object.freeze({
  model: 'Corsair HX1200i SHIFT',
  kind: 'Power supply · Corsair',
  about: 'A 1200 W fully modular ATX power supply whose cable sockets sit on its side, with an iCUE LINK hub built in '
    + 'that powers and talks to up to 24 iCUE LINK devices. It has no lights.',
});
// Its faces in its own frame: the back (AC inlet) and the end with the label
// and ports, the fan's face and the top, the label side and the SHIFT side.
export const HX1200I_SHIFT_FRAME = Object.freeze({back: -100, front: 100, fan: -43, top: 43, label: 75, shift: -75});
// The back's mounting holes (z, y), ATX's for either way up: the four corners
// a case screws through, and two more.
export const HX1200I_SHIFT_HOLES = Object.freeze([[-69, 37], [69, 37], [-69, -37], [69, -37], [69, 27], [-45, 37]].map(p => Object.freeze(p)));

// The fan cover's tab over the back's lower edge: its top (y), how far it
// stands off the back, and how far the heads of its two screws do
// (estimates): a case's plate meets those heads first.
export const HX1200I_SHIFT_TAB = Object.freeze({top: -32.2, proud: .6, screws: 1.8});

const L = 100, H = 43, W = 75, TAU = Math.PI * 2;
// The long edges' chamfers [across, up]: the fan side's and the top's.
const CH = {fan: [5.2, 6.4], top: [4.65, 5.35]};
// The six faces: their in-plane axes (u right, v up, seen from outside), the
// way out and the plane's distance.
const FACES = {
  back: {U: [0, 0, 1], V: [0, 1, 0], N: [-1, 0, 0], at: L},
  front: {U: [0, 0, -1], V: [0, 1, 0], N: [1, 0, 0], at: L},
  label: {U: [1, 0, 0], V: [0, 1, 0], N: [0, 0, 1], at: W},
  shift: {U: [-1, 0, 0], V: [0, 1, 0], N: [0, 0, -1], at: W},
  fan: {U: [1, 0, 0], V: [0, 0, 1], N: [0, -1, 0], at: H},
  top: {U: [1, 0, 0], V: [0, 0, -1], N: [0, 1, 0], at: H},
};
// The end faces' outline (u, v), the cross-section with its four chamfers.
const END = [[-W, -H + CH.fan[1]], [-W + CH.fan[0], -H], [W - CH.fan[0], -H], [W, -H + CH.fan[1]], [W, H - CH.top[1]], [W - CH.top[0], H], [-W + CH.top[0], H],
  [-W, H - CH.top[1]]];

// ---- the long sides ----------------------------------------------------------------
// Where the top cover's skirt ends on each side (v), a seam with small
// notches in its lower edge (`dips`, u); on the label side its middle stands
// higher (`raised` [u0, u1, v]) between two upright slots. The SHIFT side
// also has the fan cover's lip: its seam rises round a tab under the warning
// line [u0, u1, top] and has four notches.
const SEAMS = {
  shift: {top: 33.45, dips: [-79.4, 79.4], bottom: -32.8, tab: [-12.6, 12.9, -28.2], notches: [-88.2, -20.9, 21.9, 89.2]},
  label: {top: 27.2, dips: [-89.3, 89.3], raised: [-25.4, 25.4, 28], slots: [-25.4, 25.4], bottom: null},
};
// The sockets, as the SHIFT side shows them (u = -x, v = y): a cut-out the
// housing sits in, `pins` on a 3.00 mm pitch two wide, upright (`up`) or
// lying, the latch's notch beside it [u0, u1, v0, v1], the printed box it is in.
const SOCKETS = [
  {name: '12V-2x6', kind: '12V-2x6', pins: 12, sense: 4, up: true, box: [-74.03, -63.26, 8.6, 29.13], latch: [-63.26, -59.71, 16.37, 21.37], label: '12V-2x6'},
  {name: 'PCIe 1', kind: 'PCIe 8-pin', pins: 8, up: true, box: [-53.61, -45.5, 10.6, 27.13], latch: [-45.5, -42.84, 16.48, 21.25], label: 'PCIe'},
  {name: 'PCIe 2', kind: 'PCIe 8-pin', pins: 8, up: true, box: [-53.5, -45.6, -11.6, 5.05], latch: [-45.6, -42.06, -5.6, -.94], label: 'PCIe'},
  {name: 'Motherboard 18-pin', kind: 'ATX 18-pin', pins: 18, up: true, box: [-35.5, -27.3, -4.5, 27.25], latch: [-27.3, -23.97, 9.16, 13.82], label: 'MOTHERBOARD'},
  {name: 'Motherboard 10-pin', kind: 'ATX 10-pin', pins: 10, up: true, box: [-17.3, -9.3, 7.49, 27.25], latch: [-9.3, -5.66, 14.82, 19.59], label: 'MOTHERBOARD'},
  {name: 'SATA/PATA 1', kind: 'SATA/PATA 6-pin', pins: 6, up: true, box: [-17.2, -9.3, -9.16, 4.5], latch: [-9.3, -5.66, -4.72, .06], label: 'SATA / PATA'},
  {name: 'CPU 1', kind: 'EPS 8-pin', pins: 8, up: false, box: [10.1, 26.97, 13.49, 21.37], latch: [16.2, 20.87, 21.37, 24.92], label: 'CPU'},
  {name: 'CPU 2', kind: 'EPS 8-pin', pins: 8, up: false, box: [32.41, 49.17, 13.49, 21.25], latch: [38.4, 43.17, 21.25, 24.92], label: 'CPU'},
  {name: 'SATA/PATA 2', kind: 'SATA/PATA 6-pin', pins: 6, up: false, box: [1.11, 14.87, -8.71, -.83], latch: [5.66, 10.32, -.83, 2.72], label: 'SATA / PATA'},
  {name: 'SATA/PATA 3', kind: 'SATA/PATA 6-pin', pins: 6, up: false, box: [18.31, 31.96, -8.71, -.94], latch: [22.75, 27.53, -.94, 2.72], label: 'SATA / PATA'},
  {name: 'SATA/PATA 4', kind: 'SATA/PATA 6-pin', pins: 6, up: false, box: [35.4, 49.06, -8.71, -.83], latch: [39.96, 44.62, -.83, 2.72], label: 'SATA / PATA'},
];
// The printed boxes round them: lines [u0, v0, u1, v1], 0.33 mm wide.
const BOX_LINES = [
  [-74.64, -16.32, -74.64, 29.95], [-56.05, -16.32, -56.05, 29.95], [-38.24, -16.32, -38.24, 29.95], [-22.25, -16.32, -22.25, 5.72], [-4.66, 5.72, -4.66, 29.95],
  [9.6, 5.72, 9.6, 29.95], [50.17, -16.32, 50.17, 29.95],
  [-74.64, 29.95, -33.96, 29.95], [-8.66, 29.95, -4.66, 29.95], [9.6, 29.95, 26.3, 29.95], [33.6, 29.95, 50.17, 29.95], [-22.25, 5.72, 50.17, 5.72],
  [-74.64, -16.32, -72.25, -16.32], [-58.6, -16.32, -50.8, -16.32], [-43.6, -16.32, 4.0, -16.32], [23.75, -16.32, 50.17, -16.32],
];
// The words set into the boxes' edges and the warning line under them: each
// letter's middle and width (u) as measured on the photograph, on a line
// centred on the box's edge, 2.15 mm tall in a 0.42 mm stroke (null: a space).
const BOX_WORDS = [
  ['12V-2x6', -16.32, [[-70.72, .64], [-69, 1.42], [-67, 1.64], [-65.39, .64], [-63.84, 1.53], [-62, 1.2], [-60.06, 1.53]]],
  ['PCIe', -16.32, [[-49.17, 1.53], [-47.22, 1.42], [-45.95, .43], [-44.62, 1.31]]],
  ['MOTHERBOARD', 29.95, [[-31.78, 2.09], [-29.28, 1.76], [-27.28, 1.53], [-25.22, 1.64], [-23.06, 1.31], [-21.06, 1.53], [-18.84, 1.53], [-16.67, 1.65],
    [-14.5, 1.76], [-12.28, 1.53], [-10.17, 1.53]]],
  ['CPU', 29.95, [[28.06, 1.31], [30.06, 1.53], [32.06, 1.53]]],
  ['SATA / PATA', -16.32, [[5.84, 1.53], [7.78, 1.87], [9.73, 1.53], [11.61, 1.76], null, [14.06, 1.09], null, [16.5, 1.54], [18.45, 1.87], [20.28, 1.53],
    [22.17, 1.75]]],
];
const WARNING = {text: 'DESIGNED FOR USE WITH GENUINE CORSAIR TYPE 5 CABLE SETS ONLY', v: -25.9, letters: [
  [-56.45, 1.87], [-54.33, 1.42], [-52.28, 1.53], [-50.67, .53], [-49, 1.64], [-46.67, 1.87], [-44.39, 1.54], [-42.17, 1.75], null,
  [-39.11, 1.42], [-37, 1.86], [-34.67, 1.65], null, [-31.5, 1.76], [-29.22, 1.64], [-27.17, 1.53], null,
  [-23.56, 2.97], [-21.34, .53], [-19.78, 1.64], [-17.56, 1.87], null,
  [-14.34, 1.65], [-12.11, 1.64], [-9.89, 1.86], [-7.5, 1.76], [-5.78, .53], [-4, 1.86], [-1.73, 1.53], null,
  [1.22, 1.42], [3.34, 1.87], [5.72, 1.76], [7.89, 1.64], [10.17, 1.98], [11.83, .42], [13.56, 1.65], null,
  [16.61, 1.76], [18.84, 1.75], [21.11, 1.64], [23.17, 1.53], null, [26.17, 1.53], null,
  [29.11, 1.42], [31.39, 1.98], [33.72, 1.76], [35.89, 1.42], [37.78, 1.42], null,
  [40.78, 1.64], [42.89, 1.64], [44.95, 1.75], [47.06, 1.75], null, [50.17, 1.98], [52.56, 1.87], [54.78, 1.42], [56.5, 1.76]]};
const SHIFT_PRINT = {cap: 2.15, weight: .195};
// Screws on the SHIFT side (u, v): hex button heads near the ends, cross-head ones between.
const SHIFT_SCREWS = {hex: [[-96.2, 25.3], [-96.2, -19.7], [96.3, 25.3], [96.3, -19.7]], cross: [[-78.4, -2.5], [-.1, 17.5], [54.3, -2.5]]};

// ---- the label side's prints ---------------------------------------------------------
// Traced at 9.155 px/mm, in mm about each group's middle, as flat [u, v, ...]
// loops (outline, then its holes): the logo, centred at u -67.0, v -5.24 (x,
// y); the model's name and its SHIFT box, centred at 44.77, -5.05.
// The sails (four), then C O R S A I R.
const LOGO = [[[-22.4,-4.67,-18.83,-3.39,-16.51,-2.83,-15.6,-2.72,-14.58,-2.74,-13.99,-2.86,-13.16,-3.37,-12.88,-2.95,-12.74,-2.37,-12.71,-2.04,-12.79,-1.58,-13.12,-1,-14.25,0.18,-17.02,2.39,-17.74,2.84,-17.81,2.69,-17.41,1.64,-17.2,0.43,-17.3,-1.17,-17.49,-1.63,-17.58,-1.5,-17.55,-0.48,-17.67,0.22,-17.89,0.43,-19.6,1.53,-19.78,1.58,-19.88,1.45,-19.63,0.76,-19.48,-0.44,-19.56,-1.57,-19.71,-2.03,-19.77,-1.75,-19.76,-1.1,-19.89,-0.57,-20.07,-0.4,-20.66,-0.1,-21.6,0.36,-21.89,0.43,-21.59,-0.95,-21.59,-2.04,-21.86,-3.22,-22.56,-4.55,-22.53,-4.66]],[[-20.07,0.2,-19.99,0.43,-20.31,1.27,-21.24,1.78,-21.38,1.78,-21.41,1.67,-21.11,1.02,-20.98,0.43,-20.47,0.24]],[[-17.89,1.12,-17.8,1.31,-18.15,2.36,-19.2,3.07,-19.35,3.06,-18.87,1.49,-18.22,1.19]],[[-14.32,0.97,-14.23,1.16,-14.28,1.74,-14.44,2.18,-14.84,2.8,-15.74,3.73,-16.91,4.56,-17.2,4.67,-17.23,4.48,-16.97,3.89,-16.68,2.58,-15.16,1.75,-14.66,1.27,-14.47,0.98]],[[-8.71,-2.23,-8.2,-2.12,-7.66,-1.87,-7.33,-1.57,-7.32,-1.31,-7.73,-1.05,-8.42,-1.4,-8.79,-1.49,-9.47,-1.42,-9.77,-1.28,-10.17,-0.88,-10.36,-0.44,-10.42,-0.04,-10.34,0.47,-10.03,1.05,-9.48,1.46,-9.11,1.53,-8.71,1.49,-7.77,1.11,-7.56,1.23,-7.36,1.6,-7.45,1.74,-7.84,2.02,-8.24,2.14,-8.82,2.25,-9.52,2.21,-10.39,1.83,-10.87,1.34,-11.24,0.4,-11.25,-0.33,-10.94,-1.19,-10.39,-1.79,-9.88,-2.08,-9.48,-2.2]],[[-3.43,-2.22,-2.89,-2.12,-2.45,-1.93,-1.78,-1.35,-1.53,-0.91,-1.38,-0.37,-1.39,0.43,-1.54,0.94,-1.8,1.41,-2.08,1.71,-2.56,2.04,-3.33,2.24,-4.2,2.22,-4.89,1.95,-5.57,1.31,-5.91,0.43,-5.92,-0.33,-5.62,-1.2,-5.15,-1.72,-4.27,-2.17],[-3.46,-1.5,-4.24,-1.39,-4.53,-1.22,-4.81,-0.91,-5.08,-0.29,-5.07,0.4,-4.92,0.76,-4.48,1.27,-3.94,1.51,-3.33,1.51,-2.88,1.31,-2.42,0.83,-2.24,0.4,-2.23,-0.29,-2.4,-0.77,-2.82,-1.24]],[[3.81,-2.15,3.96,-2.11,3.97,-1.97,3.07,-0.62,3.14,-0.44,3.7,-0.05,3.92,0.4,3.93,1.09,3.68,1.67,3.48,1.87,2.68,2.19,0.42,2.18,0.33,1.89,0.4,-2.08,0.79,-2.16,1.14,-2.11,1.21,-0.77,1.37,-0.65,1.88,-0.64,2.17,-0.77,3.12,-2.08,3.37,-2.16],[2.45,0.07,1.25,0.11,1.19,0.25,1.19,1.27,1.26,1.42,2.25,1.48,2.65,1.42,2.9,1.29,3.1,0.94,3.09,0.54,2.86,0.27]],[[7.56,-2.19,8.07,-2.05,8.58,-1.68,8.79,-1.17,8.81,-0.77,8.74,-0.44,8.5,-0.08,8.18,0.15,6.77,0.58,6.47,0.82,6.41,1.13,6.47,1.31,6.61,1.43,7.09,1.55,7.52,1.51,8.25,1.21,8.48,1.42,8.6,1.67,8.43,1.9,7.85,2.16,6.83,2.27,6.21,2.08,5.81,1.74,5.62,1.31,5.64,0.54,5.92,0.18,6.19,-0.04,7.45,-0.42,7.85,-0.65,7.99,-0.91,7.92,-1.2,7.6,-1.44,7.12,-1.5,6.65,-1.41,6.1,-1.1,5.89,-1.06,5.54,-1.31,5.49,-1.5,5.57,-1.64,5.92,-1.87,6.47,-2.1,7.12,-2.2]],[[14.41,-2.12,14.53,-2.04,14.48,-1.75,12.74,2.15,12.51,2.25,11.98,2.22,10.52,-0.99,10.19,-1.82,10.18,-2.08,10.36,-2.13,10.87,-2.07,11.24,-1.3,11.42,-1.12,13.17,-1.09,13.38,-1.2,13.78,-2.08],[12.88,-0.37,11.93,-0.39,11.72,-0.29,12.11,0.8,12.29,1.04,12.44,0.98,12.71,0.4,12.94,-0.19]],[[16.84,-2.12,16.99,-2.06,17.02,-1.9,17,1.93,16.88,2.2,16.37,2.23,16.24,2.18,16.2,2,16.24,-1.82,16.34,-2.08]],[[22.45,-2.12,22.56,-2.04,22.53,-1.86,21.72,-0.69,21.67,-0.51,22.23,-0.04,22.53,0.54,22.52,1.27,22.27,1.72,21.87,2.05,21.36,2.21,19.61,2.25,19.02,2.18,18.96,1.89,18.98,-1.24,19.06,-2.08,19.54,-2.12,19.72,-2.06,19.8,-1.79,19.81,-0.73,19.94,-0.61,20.41,-0.6,20.67,-0.67,20.93,-0.91,21.76,-2.08],[20.68,0.11,20.05,0.1,19.83,0.22,19.78,1.31,19.87,1.47,21,1.52,21.57,1.27,21.71,0.83,21.6,0.4,21.21,0.17]]];
// H X 1 2 0 0, the i's stem and dot, then the SHIFT box: its line, T F I H S, its line.
const MODEL = [[[-42.48,-8.53,-42.3,-8.46,-42.26,-8.35,-42.2,-1.58,-42.16,-1.49,-42.02,-1.45,-36.73,-1.48,-36.66,-8.38,-36.48,-8.52,-34.91,-8.52,-33.87,-8.5,-33.58,-8.38,-33.52,7.71,-33.52,8.18,-33.65,8.32,-36.48,8.36,-36.65,8.25,-36.69,1.55,-36.84,1.42,-37.53,1.4,-42.02,1.4,-42.16,1.45,-42.23,1.66,-42.23,8.22,-42.48,8.37,-45.19,8.37,-45.37,8.25,-45.36,-8.38,-45.19,-8.54]],[[-18.25,-8.51,-18.09,-8.42,-18.09,-8.3,-22.73,0.06,-18.28,7.93,-18.14,8.22,-18.16,8.33,-20.32,8.4,-21.48,8.32,-23.93,3.85,-24.59,2.68,-24.73,2.57,-24.93,2.72,-28,8.3,-28.39,8.38,-31.38,8.31,-31.44,8.18,-31.32,7.92,-27.44,1.12,-26.89,-0.04,-27.71,-1.61,-30.91,-7.14,-31.45,-8.17,-31.5,-8.42,-31.27,-8.5,-28.5,-8.51,-28.19,-8.42,-25.3,-3.06,-25.02,-2.58,-24.87,-2.5,-24.75,-2.56,-24.36,-3.21,-21.59,-8.46,-21.3,-8.53]],[[-11.58,-8.5,-11.17,-8.42,-11.12,-8.02,-11.09,8.22,-11.24,8.4,-13.11,8.41,-13.82,8.14,-17.14,6.37,-17.14,3.78,-17.04,3.65,-16.86,3.67,-14.64,4.63,-14.39,4.68,-14.28,4.61,-14.23,-8.38,-14.02,-8.5]],[[0.41,-8.5,1.49,-8.47,1.7,-8.38,1.7,-5.95,1.63,-5.78,-5.61,-5.72,-5.7,-5.64,-5.74,-5.46,-5.7,-4.2,-5.52,-3.25,-5.05,-2.75,-0.3,-0.52,0.6,0.1,0.95,0.52,1.34,1.23,1.52,1.77,1.71,3.01,1.71,5.09,1.52,6.04,1.28,6.65,0.95,7.23,0.1,7.97,-0.51,8.27,-1.67,8.52,-3.49,8.62,-4.98,8.57,-6.77,8.43,-8.41,8.13,-8.52,7.85,-8.52,6.98,-8.49,5.79,-8.41,5.63,-4.98,5.87,-3.49,5.87,-2.59,5.75,-2.01,5.52,-1.67,5.21,-1.52,4.8,-1.41,3.99,-1.51,2.76,-1.66,2.36,-1.86,2.08,-2.91,1.43,-6.86,-0.41,-7.69,-0.96,-8.12,-1.5,-8.51,-2.41,-8.72,-3.71,-8.79,-5.04,-8.77,-8.38,-8.48,-8.48]],[[10.63,-8.6,12.3,-8.38,13.44,-7.92,13.95,-7.51,14.26,-7.14,14.58,-6.63,14.8,-6.02,15.08,-4.27,15.24,-0.48,15.21,2.83,14.98,5.5,14.73,6.4,14.27,7.24,13.8,7.71,12.96,8.18,12.27,8.39,10.52,8.62,8.92,8.62,7.2,8.46,6.01,8.12,5.09,7.49,4.35,6.37,4.1,5.46,3.91,3.7,3.8,-0.67,3.91,-3.97,4.13,-5.76,4.55,-6.87,4.83,-7.26,5.27,-7.72,6.05,-8.18,7.58,-8.55,8.99,-8.62],[10.27,-5.91,8.95,-5.94,8.02,-5.8,7.58,-5.58,7.31,-5.25,7.12,-4.85,6.98,-3.64,6.91,-1.54,7.01,3.67,7.12,4.61,7.34,5.21,7.62,5.54,8.09,5.76,9.69,5.88,10.52,5.85,11.14,5.71,11.52,5.5,11.73,5.17,11.94,4.58,12.09,3.12,12.13,0.5,12.09,-2.62,11.95,-4.34,11.84,-4.93,11.44,-5.58,11.1,-5.77]],[[23.38,-8.63,24.55,-8.59,25.42,-8.46,26.55,-8.12,27.17,-7.79,27.67,-7.29,28.25,-6.27,28.55,-4.85,28.75,-1.94,28.77,2.39,28.56,5.23,28.31,6.32,27.83,7.23,27.34,7.74,26.69,8.12,25.42,8.49,24.5,8.61,22.97,8.64,21.19,8.55,19.62,8.15,18.98,7.79,18.21,6.94,17.8,5.96,17.52,4.61,17.39,2.14,17.38,-2.27,17.55,-4.93,17.77,-6.12,18.09,-6.86,18.53,-7.48,19.16,-7.95,19.8,-8.25,20.8,-8.48,22.06,-8.62],[23.86,-5.91,22.06,-5.88,21.16,-5.62,20.77,-5.11,20.61,-4.55,20.5,-3.11,20.44,-0.67,20.5,2.39,20.64,4.39,20.89,5.21,21.11,5.52,21.44,5.73,22.06,5.88,23.92,5.89,24.83,5.68,25.12,5.5,25.28,5.27,25.5,4.54,25.67,2.83,25.69,0.17,25.61,-3.11,25.48,-4.42,25.28,-5.13,25.05,-5.5,24.58,-5.78]],[[33.78,-8.46,33.94,-8.35,33.97,-7.47,34.03,2.65,33.89,2.75,33.39,2.78,31.2,2.76,31.08,2.65,31.05,2.14,31.02,-8.35,31.14,-8.44,31.67,-8.46]],[[33.53,5.71,33.94,5.72,34.06,5.89,34.08,8.45,33.69,8.52,31.31,8.52,31.14,8.46,31.05,7.38,31.09,5.79,31.25,5.69]],[[37.72,-8.63,37.88,-8.48,37.92,-7.47,38.03,8.33,37.94,8.53,37.61,8.56,37.36,8.47,37.28,8.14,37.14,-7.69,37.17,-8.56,37.33,-8.64]],[[43.08,-8.31,43.22,-8.2,43.23,-7.58,43.25,-5.25,43.14,-5.1,42.67,-5.08,42.55,-5.13,42.48,-6.12,42.39,-6.25,39.28,-6.27,39.11,-6.37,39.09,-6.96,39.25,-7.12,42.42,-7.18,42.5,-7.33,42.53,-8.25,42.67,-8.34]],[[43.11,-4.53,43.25,-4.38,43.28,-2.04,43.17,-1.83,39.55,-1.79,39.25,-1.82,39.14,-1.9,39.12,-2.41,39.23,-2.6,40.56,-2.66,40.7,-2.74,40.72,-4.16,40.88,-4.27,41.28,-4.27,41.44,-4.16,41.5,-2.71,42.45,-2.68,42.55,-2.89,42.56,-4.42,42.67,-4.51]],[[43.14,-0.86,43.27,-0.74,43.27,-0.23,43.11,-0.02,39.5,0,39.25,-0.04,39.14,-0.19,39.14,-0.7,39.28,-0.86]],[[42.89,0.9,43.19,0.92,43.3,1.01,43.3,1.66,43.14,1.76,41.69,1.81,41.64,3.27,41.8,3.42,43.25,3.47,43.33,3.59,43.3,4.23,42.86,4.3,40.05,4.31,39.22,4.23,39.17,4.1,39.22,3.52,40.75,3.42,40.84,3.3,40.88,2.9,40.8,1.85,40.42,1.76,39.25,1.74,39.14,1.55,39.22,0.97,39.5,0.92]],[[40.48,5.08,41.12,5.17,41.53,5.56,41.78,6.98,41.88,7.23,42.05,7.29,42.5,7.24,42.64,6.98,42.64,5.36,42.78,5.29,43.25,5.35,43.41,6.29,43.38,7.28,43.19,7.74,42.95,8,42.56,8.15,42.09,8.18,41.61,8.13,41.25,7.96,41.03,7.56,40.8,6.12,40.64,5.98,40.3,5.96,39.97,6.06,39.86,6.43,39.88,8,39.69,8.08,39.28,7.99,39.16,7.21,39.22,5.63,39.61,5.22,40.05,5.09]],[[45.08,-8.64,45.19,-8.48,45.36,8.14,45.3,8.52,44.78,8.55,44.61,8.4,44.58,7.67,44.45,-8.46,44.61,-8.63]]];
const LOGO_AT = [-67, -5.24], MODEL_AT = [44.77, -5.05];

// ---- the fan face (u = x, v = z, seen from below) ----------------------------------------
// The fan's middle and its four screws (124.5 mm apart), each in a pressed
// ring; the grille's field (whole Ys, cut short with round ends at its edge)
// and what it keeps clear: round each screw, and a strip for CORSAIR, which
// reads toward the back, the tops of its letters toward the SHIFT side.
const FAN = {x: -1, z: 0, screws: 62.25, ring: [3, 5.7], hub: 21, tip: 68.2, blades: 7};
const GRILLE = {rect: [-71.5, 68.5, -66.8, 66.8], screwClear: 7, strip: [-72, -47.5, -2.7, 2.4], print: {x: -57.8, z: -.15, length: 21.2, cap: 3.1}};
// Corsair's Ys, each pattern [pitch, rows apart, arm length, arm radius] in
// mm, the axis its rows are stacked along, which way the stems point, a Y's
// middle (that face's u, v) and, at the field's edge, the least share of an
// arm that is pressed (the vent leaves out the short stubs the grille keeps).
const YS = {
  grille: {pitch: 19.5, row: 5.75, arm: 5.8, radius: 1.65, stack: 'u', stem: -1, origin: [.75, 0]},
  vent: {pitch: 12.25, row: 3.43, arm: 3.4, radius: 1, stack: 'v', stem: 1, origin: [5.75, .75], least: .52},
  top: {pitch: 23, row: 6.5, arm: 5.8, radius: 1.4, stack: 'u', stem: -1, origin: [0, 0]},
};

// ---- the back (u = z, v = y, seen from behind, fan down) -------------------------------------
// The vent's field: its outline, steps round the switch and the inlet, kept
// clear round the holes; the fan cover's tab [u0, u1, v0, v1] and its screws.
const VENT = {outline: [[-72.6, -30.3], [13.2, -30.3], [13.2, 18.8], [31.5, 18.8], [31.5, 25.2], [70.4, 25.2], [70.4, 40.3], [-72.6, 40.3]], holeClear: 3.4,
  rect: [-72.8, 70.6, -30.6, 40.6]};
const BACK_TAB = {box: [-59, 59.3, -H, HX1200I_SHIFT_TAB.top], screws: [[-40.25, -37.6], [40.75, -37.6]]};
// The rocker: its bezel and its face [u0, u1, v0, v1]; O and I on it.
const SWITCH = {bezel: [16, 29.7, -14.6, 5.6], rocker: [18.2, 27.5, -12, 3.5], o: [23.4, -2.7], i: [23.4, -9]};
// The IEC C14 inlet: its flange's outline, the opening (its two corners on
// the earth pin's side cut), the two flat pins and the earth pin [u0, u1, v],
// the flange's screws.
const INLET = {flange: [[35.7, -21], [41.3, -24.3], [41.3, -30.7], [52, -30.7], [52, -24.3], [58.3, -21], [58.3, 9.2], [52, 12.2], [52, 18.6], [41.3, 18.6],
  [41.3, 12.2], [35.7, 9.2]], opening: [[38.8, -19.3], [52.5, -19.3], [56, -15.8], [56, 2.3], [52.5, 5.8], [38.8, 5.8]],
  pins: [[39.9, 45.4, .7], [39.9, 45.4, -13.5], [47.6, 50.6, -6.5]], screws: [[46.6, 15.3], [46.6, -26.6]]};
// The sails above the rocker [u, v, width] and // HX1200i under it (each
// letter's middle and width measured), both white.
const BACK_PRINT = {logo: [23.05, 12.06, 8.8], model: {text: '// HX1200i', v: -17.8, cap: 2.1, weight: .14,
  letters: [[15.95, .75], [16.95, .75], null, [19.39, 1.54], [21.67, 1.42], [23.28, .64], [24.89, 1.42], [26.89, 1.42], [28.95, 1.53], [30.39, .4]]}};

// ---- the end with the label (u = -z, v = y, seen from that end) --------------------------
// The fan cover's tab and the screw that shows: the other is under the HIGH
// VOLTAGE sticker.
const FRONT_TAB = {box: [-60.5, 60, -H, -32.5], screws: [[-40, -37.5]]};
const STICKER = {box: [-59.5, 45.5, -25.5, 33.5], head: 23.3};
const LINK = {frame: [51.9, 72.1, -20.9, 21.55], badge: [53.9, 70.5, 19.22, 23.93], hex: [56.5, 21.58, 2.45], ports: [[53.2, 71, 10.7, 18.5], [53.2, 71, .4, 8.4]],
  words: -2.83, usbc: [56.85, -12.55, 8.6, 3.3], tach: [63.3, 71.3, -16.6, -8.3], tag: [54, 62, -19.5, -18.3], screws: [[62, 29], [61.7, -24.7]]};
// LiNK in the badge, and – USB – TACH – across the frame (each letter measured).
const LINK_WORDS = {name: {text: 'LiNK', u: 64.45, v: 21.5, cap: 3.2, width: 10.3, weight: .19},
  ports: {text: '–USB–TACH–', v: -2.83, cap: 2.65, weight: .17,
    letters: [[52.61, 1.54], [54.95, 1.75], [57, 1.64], [58.95, 1.53], [61.22, 1.42], [63.39, 1.54], [65.06, 1.75], [67, 1.42], [69, 1.64], [71.45, 1.43]]}};
// The sticker: its middle and radius; its words run clockwise round it,
// their feet at radius 3 and 1.35 mm tall, each word [text, from, to] in
// degrees (anticlockwise from +u), with a dot at each angle in `dots`.
const DANGER = {u: 40, v: -36.85, r: 5, foot: 3, tall: 1.35, words: [['HIGH', 204.6, 136.8], ['VOLTAGE', 120.4, 2.2], ['DANGER', 341.5, 228.8]], dots: [351, 217]};
// The spec label's print, in the label's lettering [text, u, v, cap, width,
// weight], each line's place and length measured on the photograph: the table
// and its headings in English and Spanish, the part number, the totals, the
// regulatory lines and the maker's line.
const LABEL_TEXT = [
  ['MODEL / MODELO /', -40.85, 22.15, 1.15, 12.2, .16], ['RPS0194', -22.83, 22.11, 1.15, 6.2, .16],
  ['POWER SUPPLY / FUENTE DE ALIMENTACIÓN /', -40, 20.65, 1, 27.2, .15], ['PART NUMBER: CP-9020267 / 75-005790', -33.33, 18.28, 1.15, 29.2, .16],
  ['AC INPUT', -49.11, 15.72, 1.15, 6.25, .16], ['Entrada de CA', -49.06, 13.44, .8, 6.85, .13], ['100-240V a.c. · 15-7.5A · 47-63Hz', -25.5, 15.4, 1.1, 22.45, .14],
  ['200-240V a.c.', -34.33, 13.67, 1.1, 8.35, .14], ['(Only for Korea)', -27.5, 13.5, .6, 5.6, .13], ['· 10A · 47-63Hz', -18.33, 13.67, 1.1, 11.35, .14],
  ['DC OUTPUT', -49.11, 10.85, 1.15, 7.6, .16], ['Salida de CC', -49.22, 8.62, .8, 5.65, .13],
  ['+3.3V', -38.89, 9.72, 1.2, 3.9, .14], ['+5V', -30, 9.72, 1.2, 2.55, .14], ['+12V', -21, 9.72, 1.2, 3.2, .14], ['+5Vsb', -12.06, 9.7, 1.2, 4.2, .14],
  ['MAX LOAD', -49.06, 6.06, 1.15, 7.1, .16], ['Carga Máximo', -49.06, 3.78, .8, 6.85, .13],
  ['25A', -38.94, 4.9, 1.2, 2.85, .14], ['25A', -30.06, 4.9, 1.2, 2.85, .14], ['100A', -21.11, 4.88, 1.2, 3.65, .14], ['3.0A', -12.11, 4.88, 1.2, 3.2, .14],
  ['MAX POWER', -49.03, .97, 1.15, 8.1, .16], ['Wataje Combinado', -49.06, -1.22, .8, 9.05, .13], ['Máximo', -49.06, -2.33, .8, 3.75, .13],
  ['150W', -34.44, 1.47, 1.2, 4.1, .14], ['1200W', -21.06, 1.4, 1.2, 5.1, .14], ['15W', -12.11, 1.4, 1.2, 3, .14],
  ['TOTAL POWER: 1200W', -25.61, -1.39, 1.15, 15.1, .16], ['PODER TOTAL /', -30.44, -2.78, 1.05, 8.55, .15],
  ['I.T.E. POWER SUPPLY.', -1.56, 21.67, .8, 10.55, .16],
  ['UK', 2.89, -6.89, 2.75, 5.85, .22], ['CA', 2.94, -10.11, 2.75, 5.95, .22],
  ['IS 13252 (Part 1)/', 35.9, -6.45, 1.6, 16.45, .1], ['IEC 60950-1', 35.72, -8.9, 1.6, 11.3, .1],
  ['R-41178250', 36.17, -18.78, 1.6, 11.55, .1], ['www.bis.gov.in', 35.72, -21.38, 1.35, 15.3, .1],
  ['CORSAIR MEMORY, INC. · MADE IN CHINA ·', 9.39, -24, 1.15, 30.4, .16],
  ['Q.C.', -1.11, -19.44, .95, 2.9, .14], ['PASSED', -1.06, -20.94, .9, 4.4, .14],
];
// The label's print too small to letter (0.65 mm tall): the warnings in five
// languages, the addresses, the Chinese and Korean words, the certificates'
// small lines and the unit's own serial number, each line [v, height, its
// words' runs u0, u1, ...] as measured on the photograph, drawn as grey bars,
// which look like that print from a step away. The four columns of upright
// Chinese at the table's left edge [u0, u1, v0, v1].
const FINE_PRINT = [
  [19.94, .78, [-6.78, -6.56, -6.11, -2.44, -2, 4.22, 4.56, 6.22, 6.67, 7.22]],
  [18.83, .78, [-6.67, -6.56, -6, -5.89, -4.56, -3.78, -3.33, 0, .44, 1.33, 1.67, 2, 2.89, 4.78, 5.67, 6.89, 7.33, 9, 9.67, 10, 10.44, 10.67, 11, 11.11, 11.44, 12.56, 13, 14.89, 15.33, 15.78, 16.33, 17.33, 18, 18.11, 18.67, 18.78, 19.44, 19.89]],
  [17.72, .56, [-6.67, -5.56, -4.78, -3.22, -2.78, -2.11, -1.67, -1, -.56, -.44, -.11, 2.44, 3.33, 6.22, 6.67, 8.56, 9, 10.22, 10.67, 11.67]],
  [16.39, .78, [-6.78, -1.33, -.89, 1.67, 2.11, 8.67]],
  [15.28, .78, [-6.78, -6.11, -5.78, -5, -4.33, -2.33, -1.78, -.33, .56, 1, 1.89, 2.67, 3, 4, 4.67, 6.33, 6.78, 9.67, 10.11, 11.11, 11.56, 12.11, 12.56, 14.44, 14.89, 16.89, 17.78, 18, 18.56, 19.22, 19.89, 20.11, 20.56, 20.89]],
  [14.22, .67, [-6.78, -4.78, -4.33, -3.33, -2.89, .67, 1.11, 1.22, 1.89, 3.22, 4.56, 5, 5.44, 5.56, 6, 7.89, 8.33, 8.78, 9.22, 9.67, 10.89, 14.11]],
  [12.94, .78, [-6.78, -1.89, -1.56, 6.44]],
  [11.78, .67, [-6.67, -4.11, -3.78, -.33, .44, .89, 1.33, 2.44, 3, 3.11, 3.44, 3.56, 4, 5.67, 6.44, 11.11, 12.11, 15.67, 16.11, 16.22, 16.78, 17.11]],
  [10.72, .78, [-6.78, -5.33, -4.89, -1.22, -.44, .89, 1.33, 3.11, 3.44, 3.89, 4.33, 7.78, 8.11, 10.89, 11.33, 15.11]],
  [9.67, .67, [-6.67, -6.56, -6.11, -5.78, -5.33, -5.22, -4.56, -3.56, -3.11, -2.89, -2.56, -2.44, -1.78, -.67, -.33, .67, 1.11, 6.11, 6.56, 7.67, 8.11, 9.22, 9.67, 10.33, 10.78, 15.44]],
  [8.28, .78, [-6.78, -4.44, -4.11, -.44, .22, 1.89, 2.22, 2.89, 3.22, 4.78, 5.11, 8.78]],
  [7.22, .67, [-6.78, -5.56, -5.11, -4, -3.56, -2.78, -2.44, -.56, -.11, 0, 1, 1.44, 1.89, 3.56, 4.22, 4.44, 4.89, 6.22, 6.56, 8.44, 8.78, 9.56, 10, 11, 11.44, 12.22, 12.56, 13.67, 14.11, 14.56, 15, 17.44]],
  [6.11, .67, [-6.67, -5.78, -5.33, -4, -3.22, -2.44, -1.78, -1.33, -.89, -.11, .56, 2.33, 2.78, 3, 3.56, 3.67, 4.89, 6.78, 7.11, 9.11, 10, 10.22, 11.44, 14, 14.44, 14.56, 15, 15.11, 15.56, 16, 16.44, 16.89, 17.33, 19]],
  [5.11, .67, [-6.22, -6.11, -5.56, -4.33, -3.67, -3.44, -3.11, -1, -.56, .11, .56, 2.89, 3.33, 5.44, 6.11, 6.89, 7.44, 7.56, 8.33, 11.67, 12.56, 13.56, 14.44, 14.56, 15.11, 16.56, 17, 18]],
  [3.78, .67, [-6.78, -2.44, -1.78, .89, 1.22, 6.22]],
  [2.61, .78, [-6.78, -5, -4.56, -3.44, -3, -2.22, -1.78, .11, .44, 1.89, 2.33, 3.44, 4.11, 6.22, 6.56, 7.56, 7.89, 9.78, 10.11, 11.22, 11.89, 12.89, 13.22, 15, 15.67, 15.78, 16.11, 16.44, 16.89, 20.67]],
  [1.61, .78, [-6.78, -5, -4.56, -4.44, -3.89, -3.67, -3.11, -1, -.56, -.44, .22, 5.78, 6.44, 10, 10.44, 12, 12.44, 14.56, 15, 16, 16.44, 17.78, 18.22, 21.44]],
  [.28, 1, [-6.78, -4.89, -4.11, -.11, .44, 4.56]],
  [-.78, .89, [-6.78, -6, -5.67, -1.78, -1.44, 4.56, 4.89, 5.56, 5.89, 7.78, 8.22, 13, 13.67, 18.67, 19, 20.78, 21.22, 21.44]],
  [-2.11, .89, [-6.67, -5, -4.33, -.67]],
  [-3.22, .89, [-6.56, -4.11, -3.56, -2.89, -2.56, -1, -.56, -.44, -.11, 0, .44, 1.22, 1.56, 2.11, 2.56, 2.67, 3.44, 3.78, 4.89, 6.44, 7, 9.22, 9.89, 10.44, 11.33, 12.44, 12.78, 13.44, 13.89, 15.33, 16.11, 16.78, 17.11, 18.67, 19.22, 21.44]],
  [16.17, .78, [23.33, 27.67, 28.11, 32.56, 33.22, 34.44]],
  [14.94, .78, [23.33, 29.22, 29.56, 30.44, 30.89, 31, 31.33, 32.56, 33, 34.22]],
  [13.83, .78, [23.33, 26.89, 27.33, 33.22]],
  [12, .89, [23.33, 27.67, 28, 35.33, 35.78, 37.11]],
  [10.83, .78, [23.33, 25.67, 26, 29.67, 30.11, 32.78, 33.11, 37.67]],
  [9.67, .89, [23.33, 27.44, 27.78, 33.89]],
  [8.61, .78, [23.33, 25.67, 26.11, 27.89, 28.56, 29.78]],
  [6.78, .89, [23.44, 24, 24.33, 26.11, 27.22, 29.78, 30.11, 30.89]],
  [5.61, .78, [23.33, 24.89, 25.89, 28.11, 28.56, 31]],
  [4.56, .89, [23.44, 24.89, 25.33, 27, 28, 28.78, 29.11, 29.67, 30, 30.67, 31, 31.78]],
  [22.11, 1.11, [-34.11, -33.67, -33, -30.56, -30.22, -29.89, -29.11, -28.33, -28, -27]],
  [20.61, 1, [-24.78, -24, -23.67, -22.33, -22, -21.78, -21.33, -20.78, -19.56, -19.33, -19, -18.89, -18.44, -17.67, -17.33, -16.67, -16.22, -15.44, -15, -14.22, -13.89, -13.56, -13.22, -13.11]],
  [-2.83, 1, [-25.56, -25.22, -24.67, -22.44, -22.11, -21.33, -20.67, -20.22, -19.56, -19, -18.56, -16.56]],
  [-24, 1.33, [25.22, 30.89]],
  [14.5, .78, [-50.78, -49.67, -49.11, -47.44]],
  [9.72, .78, [-50.78, -49.67, -49.11, -47.44]],
  [5, .67, [-51.11, -49.44, -48.67, -48, -47.67, -47]],
  [-.11, .89, [-52.33, -50.67, -49.78, -49.22, -48.89, -48.22, -47.44, -46.22]],
  [-13.72, .78, [-1.56, -.22, .11, 1.11, 1.44, 2.22, 2.56, 3, 3.56, 6.56]],
  [-14.72, .78, [-1.56, -.89, -.33, .33, .89, 1.33, 1.78, 6, 6.33, 7.89]],
  [-9.83, .33, [7.67, 8.11, 8.44, 8.56, 9, 9.78, 10.11, 10.56]],
  [-5.5, .33, [-47.56, -47.33, -46.44, -45.44]],
  [-7.33, .22, [-47.11, -46.89, -45.89, -45.67, -44.89, -44.78]],
  [-8.28, .33, [-47.33, -46.89, -46.56, -45.89]],
  [-10.39, .33, [-47.56, -45.44]],
  [-11.06, .33, [-47.56, -47.44, -47.11, -47, -46.56, -45.89, -45.56, -45.44, -44.22, -44.11]],
  [-5.5, .33, [-33.56, -33.33, -33, -32.22, -31.78, -30.89, -30.44, -29.67]],
  [-6.22, .44, [-33.33, -31.78, -31.44, -31.33]],
  [-7.22, .44, [-33.56, -31.11]],
  [-8.17, .33, [-33.56, -33.22, -32.67, -32, -31.44, -31.33, -31, -30.44, -29.67, -28.89, -28.56, -28.44]],
  [-10.61, .33, [-33.56, -32.22, -31.78, -31.67, -31, -30.89, -30.44, -30.33, -30, -29.89, -29.44, -29.33]],
  [-21, 1.11, [-54.44, -51.89, -50.67, -47.78, -47.44, -46.67, -46.33, -42.56, -42.22, -41.44, -41.11, -40.44, -40.11, -39.22, -38.78, -36.89]],
  [20.61, .78, [36.11, 43.67]]];
const UPRIGHT_PRINT = [[-58.3, -57.4, 12.3, 16.8], [-58.3, -57.4, 7.3, 12.1], [-58.3, -57.4, 2.6, 7.1], [-58.3, -57.4, -3.2, 2.1]];
// The label's shapes: the barcode's run [u0, u1, v0, v1] and its box, the two
// warning triangles (middles; base, apex), the Hi-POT plate and its words, the
// Q.C. ring, the CE mark (its two letters' middles, radius); the
// certification marks drawn plainly: the two TÜV boxes [u0, u1, v0, v1, where
// the black square ends], the round TÜV mark, FCC, RCM, the RoHS mark, the
// crossed bin, KC and BIS, each in its measured box.
const LABEL_SHAPES = {barcode: [-54.7, -22.8, -19.9, -14.3], box: [-57.4, -8.2, -24.4, -12.7], triangles: [25.75, 31.6], base: 17.9, apex: 22.6,
  plate: [5.3, 27.1, -22.4, -17.1], hipot: ['Hi-POT OK', 16.25, -19.45, 2.2, 18.1, .13], ring: [-1.05, -20.2, 2.45], ce: [[15.3, -8.25], [20, -8.25], 2.5],
  tuv: [[-57.3, -43.3, -11.7, -4.7, -50.6], [-42, -27.9, -11.8, -4.7, -34.9]], tuvRound: [-23.45, -8.1, 2.95], fcc: [-17.9, -9.7, -11.3, -5.4],
  rcm: [-7.9, -1.7, -10.7, -6.4], rohs: [9.3, -7.1, 1.65], bin: [22.5, 27, -12, -5.3], kc: [-5.7, -2.5, -16.1, -11.6], bis: [33.3, 38.3, -16.6, -11.6]};

// ---- the top (u = x, v = -z, seen from above) --------------------------------------------
const TOP = {field: [-88.8, 85.6, -65.3, 65.3], hex: [[90.75, 58.9], [89.3, -64.8]], hexR: 4.1, round: [[-84.5, -40.5], [-80.4, 46.1]]};

// ---- small kit -------------------------------------------------------------------------
const arcPts = (cu, cv, r, a0, a1, n) => Array.from({length: n + 1}, (_, i) => {const a = a0 + (a1 - a0) * i / n; return [cu + r * Math.cos(a), cv + r * Math.sin(a)];});
const circlePts = (cu, cv, r, n = 24) => arcPts(cu, cv, r, 0, TAU, n).slice(0, -1);
function rectPts(u0, u1, v0, v1, r = 0, n = 4) {
  r = Math.min(r, (u1 - u0) / 2, (v1 - v0) / 2);
  if (r <= 0) return [[u0, v0], [u1, v0], [u1, v1], [u0, v1]];
  return [...arcPts(u1 - r, v0 + r, r, -Math.PI / 2, 0, n), ...arcPts(u1 - r, v1 - r, r, 0, Math.PI / 2, n), ...arcPts(u0 + r, v1 - r, r, Math.PI / 2, Math.PI, n),
    ...arcPts(u0 + r, v0 + r, r, Math.PI, Math.PI * 1.5, n)];
}
// A polygon's corners rounded, each by up to r, as points.
function roundPts(pts, r, n = 3) {
  return pts.flatMap((P, i) => {
    const A = pts[(i + pts.length - 1) % pts.length], B = pts[(i + 1) % pts.length];
    const la = Math.hypot(A[0] - P[0], A[1] - P[1]), lb = Math.hypot(B[0] - P[0], B[1] - P[1]), k = Math.min(r, la / 2, lb / 2);
    const a = [P[0] + (A[0] - P[0]) * k / la, P[1] + (A[1] - P[1]) * k / la], b = [P[0] + (B[0] - P[0]) * k / lb, P[1] + (B[1] - P[1]) * k / lb];
    return Array.from({length: n + 1}, (_, j) => {const t = j / n, s = 1 - t; return [s * s * a[0] + 2 * s * t * P[0] + t * t * b[0], s * s * a[1] + 2 * s * t * P[1] + t * t * b[1]];});
  });
}
const pairs = list => {const out = []; for (let i = 0; i < list.length; i += 2) out.push([list[i], list[i + 1]]); return out;};
const signedArea = pts => pts.reduce((s, [x, y], i) => {const [u, v] = pts[(i + 1) % pts.length]; return s + x * v - u * y;}, 0) / 2;
function bounds(glyphs) {
  let u0 = Infinity, v0 = Infinity, u1 = -Infinity, v1 = -Infinity;
  for (const g of glyphs) for (const l of g) for (let i = 0; i < l.length; i += 2) {u0 = Math.min(u0, l[i]); u1 = Math.max(u1, l[i]); v0 = Math.min(v0, l[i + 1]); v1 = Math.max(v1, l[i + 1]);}
  return [u0, v0, u1, v1];
}
// Signed distances in a face's plane (negative inside).
const boxSD = ([u0, u1, v0, v1], u, v) => {
  const qx = Math.abs(u - (u0 + u1) / 2) - (u1 - u0) / 2, qy = Math.abs(v - (v0 + v1) / 2) - (v1 - v0) / 2;
  return Math.hypot(Math.max(qx, 0), Math.max(qy, 0)) + Math.min(Math.max(qx, qy), 0);
};
function polygonSD(pts, u, v) {
  let d = Infinity, inside = false;
  for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
    const [ax, ay] = pts[j], [bx, by] = pts[i], ex = bx - ax, ey = by - ay, t = Math.max(0, Math.min(1, ((u - ax) * ex + (v - ay) * ey) / (ex * ex + ey * ey)));
    d = Math.min(d, Math.hypot(u - ax - ex * t, v - ay - ey * t));
    if ((ay > v) !== (by > v) && u < ax + (v - ay) * ex / ey) inside = !inside;
  }
  return inside ? -d : d;
}
const smin = (a, b, k) => {const h = Math.max(k - Math.abs(a - b), 0) / k; return Math.min(a, b) - h * h * k * .25;};
const smoothstep = (a, b, x) => {const t = Math.max(0, Math.min(1, (x - a) / (b - a))); return t * t * (3 - 2 * t);};

// ---- Corsair's lettering, drawn as strokes ------------------------------------------------
// Every word the supply carries is printed in Corsair's squared lettering: straight strokes of
// one weight, the round letters as rounded rectangles. Each glyph is centre lines in its own box
// (x 0 to 1 across, y 0 to 1 up the cap height, lowercase to .68, descenders to -.3), each point
// [x, y] or [x, y, r] (a corner rounded by r, in cap heights); `w` its outer width in caps, `d`
// dots (square, a stroke across). The text is laid out from the widths, or each letter at the
// middle and width measured on the photographs.
const CR = .3, cr = .24;
const GLYPHS = {
  A: {w: .8, s: [[[0, 0], [.5, 1], [1, 0]], [[.21, .34], [.79, .34]]]},
  B: {w: .72, s: [[[0, 0], [0, 1], [.9, 1, CR], [.9, .53, CR], [0, .53]], [[0, .53], [1, .53, CR], [1, 0, CR], [0, 0]]]},
  C: {w: .72, s: [[[1, 1], [0, 1, CR], [0, 0, CR], [1, 0]]]},
  D: {w: .74, s: [[[0, 0], [0, 1], [1, 1, CR], [1, 0, CR], [0, 0]]]},
  E: {w: .64, s: [[[1, 1], [0, 1], [0, 0], [1, 0]], [[0, .52], [.86, .52]]]},
  F: {w: .62, s: [[[1, 1], [0, 1], [0, 0]], [[0, .52], [.86, .52]]]},
  G: {w: .76, s: [[[1, 1], [0, 1, CR], [0, 0, CR], [1, 0, CR], [1, .5], [.52, .5]]]},
  H: {w: .76, s: [[[0, 0], [0, 1]], [[1, 0], [1, 1]], [[0, .52], [1, .52]]]},
  I: {w: 0, s: [[[.5, 0], [.5, 1]]]},
  J: {w: .62, s: [[[1, 1], [1, 0, CR], [0, 0, CR], [0, .3]]]},
  K: {w: .72, s: [[[0, 0], [0, 1]], [[0, .42], [1, 1]], [[.36, .62], [1, 0]]]},
  L: {w: .6, s: [[[0, 1], [0, 0], [1, 0]]]},
  M: {w: .9, s: [[[0, 0], [0, 1], [.5, .38], [1, 1], [1, 0]]]},
  N: {w: .78, s: [[[0, 0], [0, 1], [1, 0], [1, 1]]]},
  O: {w: .8, s: [[[0, 0, CR], [1, 0, CR], [1, 1, CR], [0, 1, CR], [0, 0, CR]]]},
  P: {w: .72, s: [[[0, 0], [0, 1], [1, 1, CR], [1, .45, CR], [0, .45]]]},
  Q: {w: .8, s: [[[0, 0, CR], [1, 0, CR], [1, 1, CR], [0, 1, CR], [0, 0, CR]], [[.62, .26], [1.04, -.06]]]},
  R: {w: .72, s: [[[0, 0], [0, 1], [1, 1, CR], [1, .45, CR], [0, .45]], [[.5, .45], [1, 0]]]},
  S: {w: .72, s: [[[1, 1], [0, 1, CR], [0, .52, CR], [1, .52, CR], [1, 0, CR], [0, 0]]]},
  T: {w: .72, s: [[[0, 1], [1, 1]], [[.5, 1], [.5, 0]]]},
  U: {w: .76, s: [[[0, 1], [0, 0, CR], [1, 0, CR], [1, 1]]]},
  V: {w: .78, s: [[[0, 1], [.5, 0], [1, 1]]]},
  W: {w: 1.2, s: [[[0, 1], [.24, 0], [.5, .78], [.76, 0], [1, 1]]]},
  X: {w: .74, s: [[[0, 0], [1, 1]], [[0, 1], [1, 0]]]},
  Y: {w: .76, s: [[[0, 1], [.5, .48], [1, 1]], [[.5, .48], [.5, 0]]]},
  Z: {w: .7, s: [[[0, 1], [1, 1], [0, 0], [1, 0]]]},
  0: {w: .66, s: [[[0, 0, CR], [1, 0, CR], [1, 1, CR], [0, 1, CR], [0, 0, CR]]]},
  1: {w: .36, s: [[[0, .78], [1, 1], [1, 0]]]},
  2: {w: .66, s: [[[0, 1], [1, 1, CR], [1, .52, CR], [0, .52, CR], [0, 0], [1, 0]]]},
  3: {w: .66, s: [[[0, 1], [1, 1, CR], [1, 0, CR], [0, 0]], [[.28, .52], [1, .52]]]},
  4: {w: .7, s: [[[.76, 0], [.76, 1], [0, .32], [1, .32]]]},
  5: {w: .66, s: [[[1, 1], [0, 1], [0, .56], [1, .56, CR], [1, 0, CR], [0, 0]]]},
  6: {w: .66, s: [[[1, 1], [0, 1, CR], [0, 0, CR], [1, 0, CR], [1, .56, CR], [0, .56]]]},
  7: {w: .64, s: [[[0, 1], [1, 1], [.34, 0]]]},
  8: {w: .66, s: [[[0, 0, CR], [1, 0, CR], [1, 1, CR], [0, 1, CR], [0, 0, CR]], [[0, .52], [1, .52]]]},
  9: {w: .66, s: [[[0, 0], [1, 0, CR], [1, 1, CR], [0, 1, CR], [0, .44, CR], [1, .44]]]},
  a: {w: .6, s: [[[.06, .68], [1, .68, cr], [1, 0], [0, 0, cr], [0, .36, cr], [1, .36]]]},
  b: {w: .6, s: [[[0, 1], [0, 0], [1, 0, cr], [1, .68, cr], [0, .68]]]},
  c: {w: .56, s: [[[1, .68], [0, .68, cr], [0, 0, cr], [1, 0]]]},
  d: {w: .6, s: [[[1, 1], [1, 0], [0, 0, cr], [0, .68, cr], [1, .68]]]},
  e: {w: .6, s: [[[0, .36], [1, .36], [1, .68, cr], [0, .68, cr], [0, 0, cr], [1, 0]]]},
  f: {w: .42, s: [[[1, 1], [.34, 1, cr], [.34, 0]], [[0, .68], [.9, .68]]]},
  g: {w: .6, s: [[[1, .68], [0, .68, cr], [0, .04, cr], [1, .04]], [[1, .68], [1, -.26, cr], [.06, -.26]]]},
  h: {w: .6, s: [[[0, 1], [0, 0]], [[0, .68], [1, .68, cr], [1, 0]]]},
  i: {w: 0, s: [[[.5, 0], [.5, .68]]], d: [[.5, .95]]},
  j: {w: .2, s: [[[1, .68], [1, -.26, cr], [0, -.26]]], d: [[1, .95]]},
  k: {w: .56, s: [[[0, 1], [0, 0]], [[0, .28], [1, .68]], [[.38, .44], [1, 0]]]},
  l: {w: 0, s: [[[.5, 0], [.5, 1]]]},
  m: {w: .9, s: [[[0, 0], [0, .68], [1, .68, cr], [1, 0]], [[.5, .68], [.5, 0]]]},
  n: {w: .6, s: [[[0, 0], [0, .68], [1, .68, cr], [1, 0]]]},
  o: {w: .6, s: [[[0, 0, cr], [1, 0, cr], [1, .68, cr], [0, .68, cr], [0, 0, cr]]]},
  p: {w: .6, s: [[[0, -.3], [0, .68], [1, .68, cr], [1, 0, cr], [0, 0]]]},
  q: {w: .6, s: [[[1, -.3], [1, .68], [0, .68, cr], [0, 0, cr], [1, 0]]]},
  r: {w: .44, s: [[[0, 0], [0, .68], [1, .68]]]},
  s: {w: .56, s: [[[1, .68], [0, .68, cr], [0, .36, cr], [1, .36, cr], [1, 0, cr], [0, 0]]]},
  t: {w: .42, s: [[[.34, 1], [.34, 0, cr], [1, 0]], [[0, .68], [.9, .68]]]},
  u: {w: .6, s: [[[0, .68], [0, 0, cr], [1, 0]], [[1, .68], [1, 0]]]},
  v: {w: .6, s: [[[0, .68], [.5, 0], [1, .68]]]},
  w: {w: .92, s: [[[0, .68], [.24, 0], [.5, .54], [.76, 0], [1, .68]]]},
  x: {w: .58, s: [[[0, 0], [1, .68]], [[0, .68], [1, 0]]]},
  y: {w: .6, s: [[[0, .68], [0, .04, cr], [1, .04]], [[1, .68], [1, -.26, cr], [.06, -.26]]]},
  z: {w: .56, s: [[[0, .68], [1, .68], [0, 0], [1, 0]]]},
  '-': {w: .5, s: [[[0, .48], [1, .48]]]},
  '–': {w: .66, s: [[[0, .48], [1, .48]]]},
  '/': {w: .5, s: [[[0, -.06], [1, 1.06]]]},
  '.': {w: 0, s: [], d: [[.5, 0]]},
  ',': {w: .14, s: [[[1, .06], [0, -.2]]]},
  ':': {w: 0, s: [], d: [[.5, 0], [.5, .58]]},
  '·': {w: 0, s: [], d: [[.5, .45]]},
  '!': {w: 0, s: [[[.5, .3], [.5, 1]]], d: [[.5, 0]]},
  '+': {w: .62, s: [[[0, .45], [1, .45]], [[.5, .14], [.5, .76]]]},
  '(': {w: .3, s: [[[1, 1.08], [0, .74, .5], [0, .26, .5], [1, -.08]]]},
  ')': {w: .3, s: [[[0, 1.08], [1, .74, .5], [1, .26, .5], [0, -.08]]]},
  "'": {w: 0, s: [[[.5, .72], [.5, 1]]]},
  '´': {w: .2, s: [[[0, .82], [1, .98]]]},
};
// Accented letters: the letter with an acute over it.
for (const [ch, base, high] of [['Á', 'A', 1.18], ['Ó', 'O', 1.18], ['á', 'a', .88], ['é', 'e', .88], ['ó', 'o', .88]]) {
  const g = GLYPHS[base];
  GLYPHS[ch] = {w: g.w, s: [...g.s, [[.38, high], [.66, high + .16]]], d: g.d};
}
// One glyph's strokes in a face's plane: its outer box from x0 (u) over `width`, its baseline at
// v0, `cap` tall, the stroke `sw` mm wide. Returns polylines of [u, v] and the dots.
function glyphStrokes(ch, x0, v0, width, cap, sw, slant = 0) {
  const g = GLYPHS[ch];
  if (!g) return {lines: [], dots: []};
  const iw = Math.max(0, width - sw), ih = cap - sw, n = cap < 1.6 ? 1 : 2;
  const at = ([x, y]) => [x0 + sw / 2 + x * iw + slant * y * ih, v0 + sw / 2 + y * ih];
  const lines = g.s.map(line => {
    const closed = line.length > 2 && line[0][0] === line.at(-1)[0] && line[0][1] === line.at(-1)[1];
    const pts = closed ? line.slice(0, -1) : line;
    return {closed, pts: roundLine(pts.map(at), pts.map(p => (p[2] ?? 0) * ih), closed, n)};
  });
  return {lines, dots: (g.d ?? []).map(at)};
}
// A polyline's corners rounded, each by its own radius (0 keeps it sharp).
function roundLine(pts, radii, closed, n) {
  const out = [], m = pts.length;
  for (let i = 0; i < m; i++) {
    const P = pts[i], rad = radii[i];
    if (!rad || (!closed && (i === 0 || i === m - 1))) {out.push(P); continue;}
    const A = pts[(i + m - 1) % m], B = pts[(i + 1) % m], la = Math.hypot(A[0] - P[0], A[1] - P[1]), lb = Math.hypot(B[0] - P[0], B[1] - P[1]);
    const k = Math.min(rad, la / 2, lb / 2), a = [P[0] + (A[0] - P[0]) * k / la, P[1] + (A[1] - P[1]) * k / la], b = [P[0] + (B[0] - P[0]) * k / lb, P[1] + (B[1] - P[1]) * k / lb];
    for (let j = 0; j <= n; j++) {const t = j / n, s = 1 - t; out.push([s * s * a[0] + 2 * s * t * P[0] + t * t * b[0], s * s * a[1] + 2 * s * t * P[1] + t * t * b[1]]);}
  }
  return out;
}
// A line of text: laid out from the glyphs' widths (`gap` caps between letters, a space .45 caps),
// its middle at (u, v), `cap` mm tall, the stroke `weight` caps wide; `width` stretches it to a
// measured length. `letters`: instead, each letter's measured [middle, width] (null for a space).
function textStrokes(text, {u, v, cap, weight, width, letters, gap = .2, slant = 0}) {
  const chars = [...text], sw = weight * cap, out = {lines: [], dots: [], sw};
  let boxes;
  if (letters) boxes = chars.map((ch, i) => letters[i] && [letters[i][0] - letters[i][1] / 2, letters[i][1]]);
  else {
    let x = 0; boxes = [];
    for (const ch of chars) {
      if (ch === ' ') {boxes.push(null); x += .45 * cap; continue;}
      const w = ((GLYPHS[ch]?.w ?? .6) * cap) + sw * (GLYPHS[ch]?.w ? 0 : 1);
      boxes.push([x, w]); x += w + gap * cap;
    }
    const total = x - gap * cap, k = width ? width / total : 1;
    boxes = boxes.map(b => b && [u - (width ?? total) / 2 + b[0] * k, b[1] * k]);
  }
  chars.forEach((ch, i) => {
    if (!boxes[i]) return;
    const g = glyphStrokes(ch, boxes[i][0], v - cap / 2, boxes[i][1], cap, sw, slant);
    out.lines.push(...g.lines); out.dots.push(...g.dots);
  });
  return out;
}

// Strokes as flat triangles (z 0, facing +z): each polyline mitred at its corners and squared at
// its ends, each dot a square a stroke across.
function strokeGeometry(T, {lines, dots, sw}) {
  const p = [], h = sw / 2;
  const quad = (a, b, c, d) => p.push(a[0], a[1], 0, b[0], b[1], 0, c[0], c[1], 0, a[0], a[1], 0, c[0], c[1], 0, d[0], d[1], 0);
  for (const {pts: raw, closed} of lines) {
    const pts = raw.filter((q, i) => !i || Math.hypot(q[0] - raw[i - 1][0], q[1] - raw[i - 1][1]) > 1e-6), n = pts.length;
    if (n < 2) continue;
    const dir = i => {const a = pts[i], b = pts[(i + 1) % n], l = Math.hypot(b[0] - a[0], b[1] - a[1]); return [(b[0] - a[0]) / l, (b[1] - a[1]) / l];};
    if (!closed) {   // squared ends: the first and last points pushed out by half a stroke
      const d0 = dir(0), d1 = dir(n - 2);
      pts[0] = [pts[0][0] - d0[0] * h, pts[0][1] - d0[1] * h]; pts[n - 1] = [pts[n - 1][0] + d1[0] * h, pts[n - 1][1] + d1[1] * h];
    }
    const off = pts.map((_, i) => {
      const a = closed || i ? dir((i + n - 1) % n) : null, b = closed || i < n - 1 ? dir(i) : null;
      if (!a || !b) {const d = a ?? b; return [-d[1] * h, d[0] * h];}
      let mx = -a[1] - b[1], my = a[0] + b[0];
      const ml = Math.hypot(mx, my);
      if (ml < 1e-6) return [-b[1] * h, b[0] * h];
      mx /= ml; my /= ml;
      const c = Math.max(.45, mx * -b[1] + my * b[0]);
      return [mx * h / c, my * h / c];
    });
    for (let i = 0; i < (closed ? n : n - 1); i++) {
      const j = (i + 1) % n, a = pts[i], b = pts[j], oa = off[i], ob = off[j];
      quad([a[0] - oa[0], a[1] - oa[1]], [b[0] - ob[0], b[1] - ob[1]], [b[0] + ob[0], b[1] + ob[1]], [a[0] + oa[0], a[1] + oa[1]]);
    }
  }
  for (const [u, v] of dots) quad([u - h, v - h], [u + h, v - h], [u + h, v + h], [u - h, v + h]);
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.Float32BufferAttribute(p, 3));
  g.setAttribute('normal', new T.Float32BufferAttribute(Array.from({length: p.length / 3}, () => [0, 0, 1]).flat(), 3));
  return g;
}
// Strokes bent round a circle (cu, cv), reading clockwise with the letters'
// tops outward: x along the arc at radius `mid` from the angle `centre`, the
// letters' feet at radius `base`.
function bendStrokes({lines, dots, sw}, cu, cv, base, mid, centre) {
  const at = ([x, y]) => {const a = centre - x / mid, rho = base + y; return [cu + rho * Math.cos(a), cv + rho * Math.sin(a)];};
  return {sw, lines: lines.map(l => ({closed: l.closed, pts: l.pts.map(at)})), dots: dots.map(at)};
}

// A field of Corsair's Ys over a face's rectangle `rect` [u0, u1, v0, v1]:
// every Y of the lattice whose arms reach into the field, each arm kept only
// where the field leaves room for its round end (`region`: the signed distance
// to the field's edge, negative inside), so Ys at the edge stop short in round
// ends as the pressed panels' do, and only when what is left of it is at least
// `least` of its length.
// Returns a distance-field alpha (0 in a hole; alpha-to-coverage gives a crisp
// edge at any distance) and a normal map in which the steel dips into each hole.
function yField(T, rect, spec, region, {ppm = 4, relief = .8, holes = true, anisotropy = 4} = {}) {
  const [u0, u1, v0, v1] = rect, {pitch, row, arm, radius: R, stack, stem, origin: [ou, ov], least = 0} = spec;
  const w = Math.ceil((u1 - u0) * ppm), h = Math.ceil((v1 - v0) * ppm);
  // The arms' directions: the stem along the stacking axis, the others 120 degrees round.
  const a0 = stack === 'u' ? (stem > 0 ? 0 : Math.PI) : (stem > 0 ? Math.PI / 2 : -Math.PI / 2);
  const dirs = [0, 1, 2].map(k => [Math.cos(a0 + k * TAU / 3), Math.sin(a0 + k * TAU / 3)]);
  // Every arm, clipped: sampled from the Y's middle out; the longest run of samples with room for the round end.
  const segs = [], reach = arm + R, STEPS = 28;
  const along = stack === 'u' ? [v0 - reach, v1 + reach] : [u0 - reach, u1 + reach], across = stack === 'u' ? [u0 - reach, u1 + reach] : [v0 - reach, v1 + reach];
  const o = stack === 'u' ? [ou, ov] : [ov, ou];
  for (let j = Math.floor((across[0] - o[0]) / row); j <= Math.ceil((across[1] - o[0]) / row); j++) {
    const off = j & 1 ? .5 : 0, a = o[0] + j * row;
    for (let i = Math.floor((along[0] - o[1]) / pitch - off); i <= Math.ceil((along[1] - o[1]) / pitch - off); i++) {
      const b = o[1] + (i + off) * pitch, [cu, cv] = stack === 'u' ? [a, b] : [b, a], site = segs.length;
      const arms = [];
      for (const [dx, dy] of dirs) {
        let best = null, start = -1;
        for (let k = 0; k <= STEPS + 1; k++) {
          const ok = k <= STEPS && region(cu + dx * arm * k / STEPS, cv + dy * arm * k / STEPS) <= -R;
          if (ok && start < 0) start = k;
          if (!ok && start >= 0) {if (!best || k - 1 - start > best[1] - best[0]) best = [start, k - 1]; start = -1;}
        }
        if (!best || best[1] - best[0] < least * STEPS) continue;
        const ax = cu + dx * arm * best[0] / STEPS, ay = cv + dy * arm * best[0] / STEPS, ex = dx * arm * (best[1] - best[0]) / STEPS, ey = dy * arm * (best[1] - best[0]) / STEPS;
        arms.push({ax, ay, ex, ey, l2: ex * ex + ey * ey, joined: best[0] === 0});
      }
      if (arms.length) segs.push({site, arms, cu, cv});
    }
  }
  // The arms in a grid of cells, for the per-pixel search.
  const cell = 4, cols = Math.ceil((u1 - u0) / cell) + 2, rows = Math.ceil((v1 - v0) / cell) + 2, grid = Array.from({length: cols * rows}, () => []);
  for (const y of segs) {
    const c0 = Math.floor((y.cu - reach - u0) / cell) + 1, c1 = Math.floor((y.cu + reach - u0) / cell) + 1, r0 = Math.floor((y.cv - reach - v0) / cell) + 1, r1 = Math.floor((y.cv + reach - v0) / cell) + 1;
    for (let c = Math.max(0, c0); c <= Math.min(cols - 1, c1); c++) for (let r = Math.max(0, r0); r <= Math.min(rows - 1, r1); r++) grid[r * cols + c].push(y);
  }
  const field = new Float32Array(w * h), k = R * .8, near = (reach + 2) ** 2;
  for (let py = 0; py < h; py++) {
    const v = v0 + (py + .5) / ppm, r = Math.floor((v - v0) / cell) + 1;
    for (let px = 0; px < w; px++) {
      const u = u0 + (px + .5) / ppm, list = grid[r * cols + Math.floor((u - u0) / cell) + 1];
      let d = 8;
      if (list.length) for (const y of list) {
        const cx = u - y.cu, cy = v - y.cv;
        if (cx * cx + cy * cy > near) continue;
        let dy = Infinity;
        for (const s of y.arms) {
          const qx = u - s.ax, qy = v - s.ay, t = s.l2 ? Math.max(0, Math.min(1, (qx * s.ex + qy * s.ey) / s.l2)) : 0, rx = qx - s.ex * t, ry = qy - s.ey * t;
          const c = Math.sqrt(rx * rx + ry * ry) - R;
          dy = s.joined && dy !== Infinity ? smin(dy, c, k) : Math.min(dy, c);
        }
        d = Math.min(d, dy);
      }
      field[py * w + px] = d;
    }
  }
  const tex = (data, srgb) => {
    const t = new T.DataTexture(data, w, h, T.RGBAFormat, T.UnsignedByteType);
    Object.assign(t, {magFilter: T.LinearFilter, minFilter: T.LinearMipmapLinearFilter, generateMipmaps: true, anisotropy, needsUpdate: true});
    if (srgb) t.colorSpace = T.SRGBColorSpace;
    return t;
  };
  let alpha = null;
  if (holes) {
    const a = new Uint8Array(w * h * 4);
    for (let i = 0; i < w * h; i++) a.fill(Math.round(255 * Math.min(1, Math.max(0, .5 + field[i] * ppm / 3))), i * 4, i * 4 + 4);
    alpha = tex(a);
  }
  // The steel dips into each hole over `relief` mm.
  const hgt = Float32Array.from(field, d => smoothstep(0, relief, d)), n = new Uint8Array(w * h * 4), half = ppm * relief * .3;
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const i = y * w + x, dx = (hgt[x < w - 1 ? i + 1 : i] - hgt[x ? i - 1 : i]) * half, dy = (hgt[y < h - 1 ? i + w : i] - hgt[y ? i - w : i]) * half, l = Math.sqrt(dx * dx + dy * dy + 1);
    n[i * 4] = 128 - 127 * dx / l; n[i * 4 + 1] = 128 - 127 * dy / l; n[i * 4 + 2] = 128 + 127 / l; n[i * 4 + 3] = 255;
  }
  return {alpha, normal: tex(n), sites: segs.length};
}

export function createHX1200iShift(T, {anisotropy = 4} = {}) {
  const root = new T.Group(); root.name = 'Corsair HX1200i SHIFT';
  root.userData = {units: 'mm', dimensions: HX1200I_SHIFT_DIMENSIONS, info: HX1200I_SHIFT_INFO,
    accuracy: 'Traced from straight-on review photographs of this unit at its published size and checked against Corsair\'s renders; depths and the top\'s pressed shapes are estimates'};
  const lin = hex => new T.Color(hex).toArray();
  const C = {coat: lin(0x15171a), skirt: lin(0x101214), seam: lin(0x050506), white: lin(0xeef0f2), grey: lin(0x8e9499), line: lin(0xa3a8ac), black: lin(0x040405),
    plastic: lin(0x1b1c1e), rocker: lin(0x232427), flange: lin(0x2a2b2d), port: lin(0x0d0e10), steel: lin(0xb0b6bc), head: lin(0x202326), label: lin(0xe8e9e6),
    ink: lin(0x101112), print: lin(0x8e908f), cavity: lin(0x020202), tag: lin(0x4a4d50), frame: lin(0x111214), blade: lin(0x232427), hub: lin(0x1c1d20)};
  const material = (name, options) => {const m = new T.MeshStandardMaterial(options); m.name = name; return m;};
  const m = {
    coat: material('Powder-coated steel', {color: 0xffffff, vertexColors: true, roughness: .62, metalness: .12}),
    plastic: material('Black plastic', {color: 0xffffff, vertexColors: true, roughness: .45, metalness: .05}),
    metal: material('Metal', {color: 0xffffff, vertexColors: true, roughness: .3, metalness: .85}),
  };
  // The spec label and its stickers are printed on the steel's batch: one draw fewer.
  m.label = m.coat;
  const batches = new Map(), put = (mat, geometry, color) => {if (!batches.has(mat)) batches.set(mat, []); batches.get(mat).push({geometry, color});};
  // A part made in a face's plane (u, v; +z out of the face), put on that face `out` mm outside it.
  const basis = {};
  for (const [name, f] of Object.entries(FACES)) basis[name] = new T.Matrix4().makeBasis(new T.Vector3(...f.U), new T.Vector3(...f.V), new T.Vector3(...f.N));
  const onFace = (g, face, out = 0) => {
    const f = FACES[face], n = new T.Vector3(...f.N).multiplyScalar(f.at + out);
    return g.applyMatrix4(new T.Matrix4().copy(basis[face]).setPosition(n));
  };
  const shapeOf = (outer, holes = []) => {
    const s = new T.Shape((signedArea(outer) < 0 ? [...outer].reverse() : outer).map(([u, v]) => new T.Vector2(u, v)));
    for (const h of holes) s.holes.push(new T.Path((signedArea(h) > 0 ? [...h].reverse() : h).map(([u, v]) => new T.Vector2(u, v))));
    return s;
  };
  const flatOn = (mat, face, out, outer, holes, color) => put(mat, onFace(new T.ShapeGeometry(shapeOf(outer, holes), 4), face, out), color);
  // A raised part: its outline extruded `depth` out of the face from `out`.
  const raised = (mat, face, out, outer, depth, color, holes = []) =>
    put(mat, onFace(new T.ExtrudeGeometry(shapeOf(outer, holes), {depth, bevelEnabled: false, curveSegments: 4}).translate(0, 0, out), face, 0), color);
  // A sunk opening: its walls from `top` (mm out of the face) down to `-depth`, facing in, and its floor.
  const sunk = (mat, face, outline, depth, wall, floor, top = 0) => {
    const g = new T.ExtrudeGeometry(shapeOf(outline), {depth: depth + top, bevelEnabled: false, curveSegments: 4}), pos = g.attributes.position, p = [];
    for (const gr of g.groups.filter(gr => gr.materialIndex === 1))
      for (let i = gr.start; i < gr.start + gr.count; i += 3) for (const o of [0, 2, 1]) p.push(pos.getX(i + o), pos.getY(i + o), pos.getZ(i + o) - depth);
    const walls = new T.BufferGeometry();
    walls.setAttribute('position', new T.Float32BufferAttribute(p, 3)); walls.computeVertexNormals();
    walls.setAttribute('uv', new T.Float32BufferAttribute(new Float32Array(p.length / 3 * 2), 2));
    put(mat, onFace(walls, face, 0), wall);
    if (floor) flatOn(mat, face, -depth, outline, [], floor);
  };
  // Traced glyphs on a face: centred on `at`, scaled and turned.
  const glyphsOn = (mat, face, out, glyphs, [au, av], scale, color, angle = 0) => {
    const c = Math.cos(angle), s = Math.sin(angle);
    for (const g of glyphs) {
      const loops = g.map(l => pairs(l).map(([u, v]) => [au + scale * (u * c - v * s), av + scale * (u * s + v * c)]));
      flatOn(mat, face, out, loops[0], loops.slice(1), color);
    }
  };
  // Glyphs placed by their own bounds: their middle at (u, v), `size` wide (or tall, `by`).
  const fitGlyphs = (mat, face, out, glyphs, u, v, size, color, {by = 'width', angle = 0} = {}) => {
    const b = bounds(glyphs), k = size / (by === 'width' ? b[2] - b[0] : b[3] - b[1]), mu = (b[0] + b[2]) / 2, mv = (b[1] + b[3]) / 2, c = Math.cos(angle), s = Math.sin(angle);
    glyphsOn(mat, face, out, glyphs, [u - k * (mu * c - mv * s), v - k * (mu * s + mv * c)], k, color, angle);
    return k;
  };
  // Lettering: strokes flat on a face, `out` mm outside it.
  const ink = (mat, face, out, strokes, color) => put(mat, onFace(strokeGeometry(T, strokes).translate(0, 0, out), face, 0), color);
  const write = (mat, face, out, text, options, color) => ink(mat, face, out, textStrokes(text, options), color);
  // A pressed or perforated field: a plane over `rect` on a face with its own textures.
  const fieldPlane = (name, face, out, outline, rect, maps, options = {}, holes = []) => {
    const g = new T.ShapeGeometry(shapeOf(outline, holes), 4), pos = g.attributes.position, uv = g.attributes.uv, [u0, u1, v0, v1] = rect;
    for (let i = 0; i < pos.count; i++) uv.setXY(i, (pos.getX(i) - u0) / (u1 - u0), (pos.getY(i) - v0) / (v1 - v0));
    const mat = material(name, {color: 0x15171a, roughness: .55, metalness: .25, normalMap: maps.normal, normalScale: new T.Vector2(.8, .8), ...options});
    if (maps.alpha) Object.assign(mat, {alphaMap: maps.alpha, alphaTest: .5, alphaToCoverage: true, side: T.DoubleSide});
    const mesh = new T.Mesh(onFace(g, face, out), mat); mesh.name = `HX1200i SHIFT · ${name}`; root.add(mesh);
    return mesh;
  };
  const crossHead = (face, u, v, r = 2.75, out = 0) => {
    const g = new T.CylinderGeometry(r * .92, r, 1.2, 20); g.rotateX(Math.PI / 2); g.translate(u, v, out + .6); put(m.metal, onFace(g, face, 0), C.head);
    for (const [w, h] of [[r * 1.1, r * .22], [r * .22, r * 1.1]]) flatOn(m.coat, face, out + 1.22, rectPts(u - w / 2, u + w / 2, v - h / 2, v + h / 2), [], C.black);
  };
  const hexHead = (face, u, v, r = 2.6, out = 0) => {
    const g = new T.CylinderGeometry(r * .8, r, 1.1, 20); g.rotateX(Math.PI / 2); g.translate(u, v, out + .55); put(m.metal, onFace(g, face, 0), C.head);
    flatOn(m.coat, face, out + 1.12, circlePts(u, v, r * .42, 6), [], C.black);
  };

  // ---- the box: the long faces and the chamfers between them ------------------------
  {
    // A strip along x between two points (y, z) of the cross-section, facing out.
    const strip = ([ya, za], [yb, zb]) => {
      const g = new T.BufferGeometry(), p = [-L, ya, za, L, ya, za, L, yb, zb, -L, ya, za, L, yb, zb, -L, yb, zb];
      const mid = [(ya + yb) / 2, (za + zb) / 2], n = [-(zb - za), yb - ya];
      if (n[0] * mid[0] + n[1] * mid[1] < 0) for (let i = 0; i < p.length; i += 9) for (let k = 0; k < 3; k++) [p[i + 3 + k], p[i + 6 + k]] = [p[i + 6 + k], p[i + 3 + k]];
      g.setAttribute('position', new T.Float32BufferAttribute(p, 3)); g.computeVertexNormals();
      g.setAttribute('uv', new T.Float32BufferAttribute(new Float32Array(12), 2));
      put(m.coat, g, C.coat);
    };
    for (const s of [-1, 1]) {
      strip([-H, s * (W - CH.fan[0])], [-H + CH.fan[1], s * W]);
      strip([H - CH.top[1], s * W], [H, s * (W - CH.top[0])]);
    }
    // The long sides: the top cover's skirt above its seam, the rest below; the SHIFT side cut for its sockets.
    const side = (face, cuts) => {
      const s = SEAMS[face];
      flatOn(m.coat, face, 0, rectPts(-L, L, -H + CH.fan[1], s.top), cuts.filter(c => Math.max(...c.map(p => p[1])) < s.top), C.coat);
      flatOn(m.coat, face, 0, rectPts(-L, L, s.top, H - CH.top[1]), [], C.skirt);
    };
    side('label', []);
    side('shift', SOCKETS.map(s => roundPts(socketOutline(s), .7, 2)));
    flatOn(m.coat, 'front', 0, END, [], C.coat);
    // The back is cut for its vent, the fan face for its grille: each field is a plane of its own.
    flatOn(m.coat, 'back', 0, END, [ventPlane()], C.coat);
    const [g0, g1, h0, h1] = GRILLE.rect;
    flatOn(m.coat, 'fan', 0, rectPts(-L, L, -W + CH.fan[0], W - CH.fan[0]), [rectPts(g0 - 1, g1 + 1, h0 - 1, h1 + 1)], C.coat);
    const [t0, t1, s0, s1] = TOP.field;
    flatOn(m.coat, 'top', 0, rectPts(-L, L, -W + CH.top[0], W - CH.top[0]), [rectPts(t0, t1, -s1, -s0)], C.coat);
  }

  // ---- seams on the long sides -----------------------------------------------------------
  {
    const line = (face, u0, u1, v, w = .5) => flatOn(m.coat, face, .02, rectPts(u0, u1, v - w / 2, v + w / 2), [], C.seam);
    const dip = (face, u, v, r) => flatOn(m.coat, face, .03, arcPts(u, v, r, Math.PI, TAU, 8), [], C.seam);
    for (const face of ['label', 'shift']) {
      const s = SEAMS[face];
      if (s.raised) {
        const [r0, r1, rv] = s.raised;
        line(face, -L, r0, s.top); line(face, r0, r1, rv); line(face, r1, L, s.top);
        for (const u of s.slots) flatOn(m.coat, face, .03, rectPts(u - .7, u + .7, 26.8, 29.3, .6, 2), [], C.seam);
      } else line(face, -L, L, s.top);
      for (const u of s.dips) dip(face, u, s.top - .2, face === 'label' ? 1.15 : .7);
      if (s.bottom === null) continue;
      const [t0, t1, tv] = s.tab;
      // The lower seam runs round the lip's tab.
      line(face, -L, t0 - .25, s.bottom); line(face, t1 + .25, L, s.bottom);
      flatOn(m.coat, face, .02, roundPts([[t0 - .25, s.bottom - .25], [t0 + .25, s.bottom - .25], [t0 + .25, tv - .25], [t1 - .25, tv - .25], [t1 - .25, s.bottom - .25],
        [t1 + .25, s.bottom - .25], [t1 + .25, tv + .25], [t0 - .25, tv + .25]], .6, 2), [], C.seam);
      for (const u of s.notches) dip(face, u, s.bottom - .2, .7);
    }
  }

  // ---- the fan cover's tabs over both ends, with their screws -------------------------------
  for (const [face, tab] of [['back', BACK_TAB], ['front', FRONT_TAB]]) {
    const [u0, u1, v0, v1] = tab.box, r = 2.5;
    const shape = [[u0, v0], [u1, v0], ...arcPts(u1 - r, v1 - r, r, 0, Math.PI / 2, 4), ...arcPts(u0 + r, v1 - r, r, Math.PI / 2, Math.PI, 4)];
    raised(m.coat, face, 0, shape, HX1200I_SHIFT_TAB.proud, C.coat);
    flatOn(m.coat, face, .01, [[u0 - .4, v0], [u1 + .4, v0], ...arcPts(u1 - r, v1 - r, r + .4, 0, Math.PI / 2, 4), ...arcPts(u0 + r, v1 - r, r + .4, Math.PI / 2, Math.PI, 4)],
      [shape], C.seam);
    // The screws' heads, their cross marks HX1200I_SHIFT_TAB.screws off the end.
    for (const [u, v] of tab.screws) crossHead(face, u, v, 2.6, HX1200I_SHIFT_TAB.screws - 1.22);
  }

  // ---- the SHIFT side: sockets, printed boxes, words, screws -----------------------------------
  const sockets = [];
  for (const s of SOCKETS) {
    const outline = roundPts(socketOutline(s), .7, 2), [u0, u1, v0, v1] = s.box, cu = (u0 + u1) / 2, cv = (v0 + v1) / 2;
    sunk(m.plastic, 'shift', outline, 2.2, C.plastic, C.plastic);
    // The housing's face: square cavities on a 3.00 mm pitch with a pin in each.
    const rows = s.pins / 2, cells = [];
    for (let i = 0; i < rows; i++) for (let k = 0; k < 2; k++) {
      const along = (i - (rows - 1) / 2) * 3, across = (k - .5) * 3;
      cells.push(s.up ? [cu + across + (s.sense ? 1.8 : 0), cv + along] : [cu + along, cv + across]);
    }
    if (s.sense) for (let i = 0; i < 4; i++) cells.push([cu - 2.2, cv + (i - 1.5) * 2.27, 'sense']);
    for (const [u, v, sense] of cells) {
      const h = sense ? .75 : 1.2;
      flatOn(m.plastic, 'shift', -2.15, rectPts(u - h, u + h, v - h, v + h, .25, 1), [], C.cavity);
      flatOn(m.metal, 'shift', -2.1, rectPts(u - .28, u + .28, v - .28, v + .28), [], C.steel);
    }
    // The latch's ramp in its notch.
    const [l0, l1, w0, w1] = s.latch;
    raised(m.plastic, 'shift', -2.2, rectPts(l0 + .3, l1 - .3, w0 + .4, w1 - .4, .3, 1), 1.1, C.plastic);
    sockets.push(Object.freeze({name: s.name, kind: s.kind, pins: s.pins + (s.sense ?? 0), label: s.label, position: Object.freeze([-cu, cv, -W + 2.2].map(v => +v.toFixed(3))),
      outward: Object.freeze([0, 0, -1])}));
  }
  for (const [u0, v0, u1, v1] of BOX_LINES) flatOn(m.coat, 'shift', .03, rectPts(Math.min(u0, u1) - .165, Math.max(u0, u1) + .165, Math.min(v0, v1) - .165, Math.max(v0, v1) + .165), [], C.line);
  for (const [text, v, letters] of BOX_WORDS) write(m.coat, 'shift', .04, text, {v, letters, ...SHIFT_PRINT}, C.line);
  write(m.coat, 'shift', .04, WARNING.text, {v: WARNING.v, letters: WARNING.letters, ...SHIFT_PRINT}, C.line);
  for (const [u, v] of SHIFT_SCREWS.hex) hexHead('shift', u, v, 2.5);
  for (const [u, v] of SHIFT_SCREWS.cross) crossHead('shift', u, v, 2.75);

  // ---- the label side: CORSAIR with its sails, HX1200i and the boxed SHIFT ------------------------
  glyphsOn(m.coat, 'label', .03, LOGO, LOGO_AT, 1, C.white);
  glyphsOn(m.coat, 'label', .03, MODEL, MODEL_AT, 1, C.white);

  // ---- the fan face: the grille, its screws in pressed rings, CORSAIR, the fan ---------------
  {
    const {rect, screwClear, strip} = GRILLE, sx = [-1, 1].map(s => FAN.x + s * FAN.screws), sz = [-1, 1].map(s => FAN.z + s * FAN.screws);
    const region = (u, v) => {
      let d = Math.max(boxSD(rect, u, v), -boxSD(strip, u, v));
      for (const x of sx) for (const z of sz) d = Math.max(d, screwClear - Math.hypot(u - x, v - z));
      return d;
    };
    const area = [rect[0] - 1, rect[1] + 1, rect[2] - 1, rect[3] + 1];
    fieldPlane('Fan grille', 'fan', -.6, rectPts(...area), area, yField(T, area, YS.grille, region, {ppm: 4, relief: .85, anisotropy}));
    for (const x of sx) for (const z of sz) {
      raised(m.coat, 'fan', -.6, circlePts(x, z, FAN.ring[1], 28), .6, C.coat, [circlePts(x, z, FAN.ring[0], 28)]);
      hexHead('fan', x, z, 2.7, -.8);
    }
    const {x, z, length} = GRILLE.print;
    fitGlyphs(m.coat, 'fan', .03, LOGO.slice(4), x, z, length, C.white, {angle: Math.PI});
  }
  // The fan: its frame's face against the cover, the rotor behind the grille.
  const fan = new T.Group(); fan.name = 'HX1200i SHIFT · 140 mm fan'; fan.position.set(FAN.x, -H + 1.1, FAN.z); root.add(fan);
  const rotor = new T.Group(); rotor.name = 'HX1200i SHIFT · Fan rotor'; fan.add(rotor);
  {
    // The frame (in the plastic's batch: it does not turn), both faces.
    const frame = new T.ShapeGeometry(shapeOf(rectPts(-70, 70, -70, 70, 5), [circlePts(0, 0, 69.2, 72)]), 2);
    for (const turn of [Math.PI / 2, -Math.PI / 2]) put(m.plastic, frame.clone().rotateX(turn).translate(FAN.x, -H + 1.1 + (turn > 0 ? 0 : .02), FAN.z), C.frame);
    // The rotor: seven swept blades round the hub, one mesh.
    const blade = new T.Shape();
    blade.moveTo(FAN.hub - 1, -9); blade.quadraticCurveTo(46, -27, FAN.tip, -8); blade.quadraticCurveTo(FAN.tip + 1.5, 6, 62, 13); blade.quadraticCurveTo(42, 11, FAN.hub - 1, 9.5);
    blade.closePath();
    const parts = Array.from({length: FAN.blades}, (_, i) => {const g = new T.ShapeGeometry(blade, 8); g.rotateZ(i * TAU / FAN.blades); g.rotateX(Math.PI / 2); g.translate(0, 9, 0); return {geometry: g, color: C.blade};});
    parts.push({geometry: new T.CylinderGeometry(FAN.hub, FAN.hub, 16, 40).translate(0, 8, 0), color: C.hub});
    const blades = new T.Mesh(mergeGeometries(T, parts), material('Fan rotor', {color: 0xffffff, vertexColors: true, roughness: .55, metalness: 0, side: T.DoubleSide}));
    blades.name = 'HX1200i SHIFT · Fan rotor'; rotor.add(blades);
  }

  // ---- the top: the pressed field, two hex holes and two round ones ---------------------------
  {
    const [x0, x1, z0, z1] = TOP.field, rect = [x0, x1, -z1, -z0];
    fieldPlane('Pressed top', 'top', 0, rectPts(...rect), rect, yField(T, rect, YS.top, (u, v) => boxSD(rect, u, v), {ppm: 2.5, relief: 1.2, holes: false, anisotropy}),
      {roughness: .6, metalness: .12, normalScale: new T.Vector2(.9, .9)});
    // The hexagonal recesses, a corner toward each side, with a hole in each.
    const hexPts = (cu, cv, rr) => arcPts(cu, cv, rr, Math.PI / 2, Math.PI * 2.5, 6).slice(0, -1);
    for (const [x, z] of TOP.hex) {
      flatOn(m.coat, 'top', .02, hexPts(x, -z, TOP.hexR), [hexPts(x, -z, TOP.hexR - .55)], C.seam);
      flatOn(m.coat, 'top', .03, circlePts(x, -z, 1.65, 16), [], C.black);
    }
    for (const [x, z] of TOP.round) flatOn(m.coat, 'top', .03, circlePts(x, -z, 1.4, 16), [], C.black);
  }

  // ---- the back: the vent, the inlet, the rocker, the prints, the holes ---------------------------------
  {
    const holeAt = HX1200I_SHIFT_HOLES.map(([z, y]) => [z, y]);
    const region = (u, v) => {
      let d = polygonSD(VENT.outline, u, v);
      for (const [hu, hv] of holeAt) d = Math.max(d, VENT.holeClear - Math.hypot(u - hu, v - hv));
      return d;
    };
    // The plane has the inlet's opening cut through it.
    fieldPlane('Back vent', 'back', 0, ventPlane(), VENT.rect, yField(T, VENT.rect, YS.vent, region, {ppm: 5, relief: .6, anisotropy}), {}, [roundPts(INLET.opening, .8, 2)]);
    // Behind the vent the parts inside stand close: a dark wall across the end, so it does not show the fan.
    flatOn(m.plastic, 'back', -3, END.map(([u, v]) => [u * .97, v * .97]), [roundPts(INLET.opening, .8, 2)], C.cavity);
    for (const [u, v] of holeAt) flatOn(m.coat, 'back', .02, circlePts(u, v, 1.75, 16), [], C.black);
  }
  {
    // The rocker in its bezel, O above I.
    const [b0, b1, c0, c1] = SWITCH.bezel, [r0, r1, s0, s1] = SWITCH.rocker;
    raised(m.plastic, 'back', 0, rectPts(b0, b1, c0, c1, .8), 1.2, C.plastic);
    raised(m.plastic, 'back', 1.2, rectPts(r0, r1, s0, s1, .8), 2.4, C.rocker);
    flatOn(m.plastic, 'back', 3.62, circlePts(...SWITCH.o, 1.6, 20), [circlePts(...SWITCH.o, 1.0, 20)], C.white);
    flatOn(m.plastic, 'back', 3.62, rectPts(SWITCH.i[0] - .3, SWITCH.i[0] + .3, SWITCH.i[1] - 1.4, SWITCH.i[1] + 1.4), [], C.white);
  }
  {
    // The C14 inlet: its flange (the opening through it), the walls and floor inside, three pins, two screws.
    const flange = roundPts(INLET.flange, 2.2, 3);
    raised(m.plastic, 'back', 0, flange, 1.6, C.flange, [roundPts(INLET.opening, .8, 2)]);
    sunk(m.plastic, 'back', roundPts(INLET.opening, .8, 2), 8, C.flange, C.black, 1.6);
    for (const [u0, u1, v] of INLET.pins) {
      const g = new T.BoxGeometry(u1 - u0, .8, 6); g.translate((u0 + u1) / 2, v, -3.2); put(m.metal, onFace(g, 'back', 0), C.steel);
    }
    for (const [u, v] of INLET.screws) crossHead('back', u, v, 2.3, 1.6);
  }
  {
    // The sails above the rocker and // HX1200i under it, in white.
    const [lu, lv, lw] = BACK_PRINT.logo, {text, ...print} = BACK_PRINT.model;
    fitGlyphs(m.coat, 'back', .03, LOGO.slice(0, 4), lu, lv, lw, C.white);
    write(m.coat, 'back', .03, text, print, C.white);
  }

  // ---- the end with the label: the spec label, the iCUE LINK ports, the HIGH VOLTAGE sticker ----------------------
  {
    const [u0, u1, v0, v1] = STICKER.box;
    raised(m.label, 'front', 0, rectPts(u0, u1, v0, v1, 1.5), .15, C.label);
    flatOn(m.label, 'front', .16, [[u0, STICKER.head], [u1, STICKER.head], ...arcPts(u1 - 1.5, v1 - 1.5, 1.5, 0, Math.PI / 2, 4), ...arcPts(u0 + 1.5, v1 - 1.5, 1.5, Math.PI / 2, Math.PI, 4)],
      [], C.ink);
    // Its head: the logo and the model's name in white, as on the side.
    fitGlyphs(m.label, 'front', .18, LOGO, -45.6, 28.15, 23.85, C.white);
    fitGlyphs(m.label, 'front', .18, MODEL, 30.3, 28.2, 28.3, C.white);
    // The print: the table, the totals and the other lines in the label's
    // lettering; the barcode (a pattern) in its box, the two warning triangles
    // with ! and the bolt, the Hi-POT plate, the Q.C. ring, CE and UKCA.
    for (const [text, u, v, cap, width, weight] of LABEL_TEXT) write(m.label, 'front', .18, text, {u, v, cap, width, weight}, C.ink);
    const {barcode: [b0, b1, b2, b3], box, triangles, base, apex, plate, hipot, ring: [ru, rv, rr], ce: [cl, cr2, cR]} = LABEL_SHAPES;
    flatOn(m.label, 'front', .17, rectPts(box[0], box[1], box[2], box[3], .6, 2), [rectPts(box[0] + .3, box[1] - .3, box[2] + .3, box[3] - .3, .4, 2)], C.ink);
    for (let i = 0, u = b0; u < b1; i++) {
      const w = [.25, .45, .25, .7, .25, .25, .45][i % 7];
      flatOn(m.label, 'front', .18, rectPts(u, Math.min(u + w, b1), b2, b3), [], C.ink); u += w + [.3, .25, .45, .3, .25, .5, .3][i % 7];
    }
    for (const [k, cu] of triangles.entries()) {
      const half = (apex - base) / Math.sqrt(3);
      flatOn(m.label, 'front', .18, roundPts([[cu - half, base], [cu + half, base], [cu, apex]], .5, 2), [], C.ink);
      if (k === 0) write(m.label, 'front', .19, '!', {u: cu, v: base + 1.55, cap: 2.4, weight: .2}, C.white);
      else flatOn(m.label, 'front', .19, [[.2, 1.4], [-.75, -.15], [-.1, -.15], [-.4, -1.4], [.75, .3], [.1, .3], [.45, 1.4]].map(([a, b]) => [cu + a, base + 1.6 + b]), [], C.white);
    }
    flatOn(m.label, 'front', .18, rectPts(...plate), [], C.ink);
    write(m.label, 'front', .19, hipot[0], {u: hipot[1], v: hipot[2], cap: hipot[3], width: hipot[4], weight: hipot[5]}, C.white);
    flatOn(m.label, 'front', .18, circlePts(ru, rv, rr, 32), [circlePts(ru, rv, rr - .25, 32)], C.ink);
    const strokes = (sw, ...lines) => ink(m.label, 'front', .18, {sw, dots: [], lines: lines.map(pts => ({closed: false, pts}))}, C.ink);
    for (const [cu, cv] of [cl, cr2]) strokes(.6, arcPts(cu, cv, cR, Math.PI / 3, Math.PI * 5 / 3, 16));
    strokes(.6, [[cr2[0] - cR, cr2[1]], [cr2[0] + cR * .55, cr2[1]]]);
    // The small print as grey bars, the upright Chinese as columns.
    for (const [v, h, runs] of FINE_PRINT) for (let k = 0; k < runs.length; k += 2) {
      if (runs[k + 1] - runs[k] < .15) continue;
      flatOn(m.label, 'front', .18, rectPts(runs[k], runs[k + 1], v - h * .31, v + h * .31), [], C.print);
    }
    for (const [a, b, c, d] of UPRIGHT_PRINT) flatOn(m.label, 'front', .18, rectPts(a, b, c, d), [], C.print);
    // The certification marks.
    const {tuv, tuvRound: [tu, tv, tr], fcc, rcm, rohs: [ou, ov, or], bin, kc, bis} = LABEL_SHAPES;
    const tri = (cu, cv, half) => roundPts([[cu - half, cv - half * .58], [cu + half, cv - half * .58], [cu, cv + half * 1.15]], half * .12, 2);
    for (const [u0, u1, v0, v1, split] of tuv) {
      flatOn(m.label, 'front', .18, rectPts(u0, u1, v0, v1, .8, 2), [rectPts(u0 + .12, u1 - .12, v0 + .12, v1 - .12, .7, 2)], C.ink);
      flatOn(m.label, 'front', .18, rectPts(u0 + .3, split, v0 + .3, v1 - .3, .9, 2), [rectPts(u0 + .75, split - .45, v0 + 1.9, v1 - .75, .6, 2)], C.ink);
      flatOn(m.label, 'front', .18, tri((u0 + split) / 2, v1 - 2.35, 1.35), [tri((u0 + split) / 2, v1 - 2.35, .9)], C.ink);
    }
    flatOn(m.label, 'front', .18, circlePts(tu, tv, tr, 40), [circlePts(tu, tv, tr - .3, 40)], C.ink);
    flatOn(m.label, 'front', .18, tri(tu, tv + .55, 1.3), [tri(tu, tv + .55, .85)], C.ink);
    {
      const [u0, u1, v0, v1] = fcc, h = v1 - v0, sw = h * .19, cu = u1 - h / 2, cv = (v0 + v1) / 2;
      strokes(sw, [[u0 + sw / 2, v0], [u0 + sw / 2, v1 - sw / 2], [u0 + h * .55, v1 - sw / 2]], [[u0 + sw / 2, cv + h * .02], [u0 + h * .45, cv + h * .02]]);
      strokes(sw, arcPts(cu, cv, h / 2 - sw / 2, Math.PI / 4, Math.PI * 7 / 4, 20));
      strokes(sw * .8, arcPts(cu + h * .06, cv, h * .2, Math.PI / 4, Math.PI * 7 / 4, 14));
    }
    {
      const [u0, u1, v0, v1] = rcm, mu = (u0 + u1) / 2, sw = .42;
      strokes(sw, [...roundPts([[u0 + .2, v0 + .2], [u1 - .2, v0 + .2], [mu, v1 - .2]], .5, 2), [u0 + .3, v0 + .2]]);
      strokes(sw, [[mu - 1.1, v0 + 1.55], [mu - .25, v0 + .85], [mu + 1.25, v0 + 2.55]]);
    }
    flatOn(m.label, 'front', .18, circlePts(ou, ov, or, 32), [circlePts(ou, ov, or - .32, 32)], C.ink);
    strokes(.3, [[ou - .9, ov + .5], [ou + .8, ov + .5], [ou + .3, ov + .95]], [[ou + .9, ov - .4], [ou - .8, ov - .4], [ou - .3, ov - .85]]);
    {
      const [u0, u1, v0, v1] = bin, mu = (u0 + u1) / 2;
      strokes(.32, [[mu - 1.3, v0 + 2.6], [mu - 1, v1 - 1.6], [mu + 1, v1 - 1.6], [mu + 1.3, v0 + 2.6], [mu - 1.3, v0 + 2.6]], [[mu - 1.6, v1 - 1.2], [mu + 1.6, v1 - 1.2]]);
      strokes(.32, [[u0 + .4, v1 - .6], [u1 - .4, v0 + 1.9]], [[u1 - .4, v1 - .6], [u0 + .4, v0 + 1.9]]);
      flatOn(m.label, 'front', .18, rectPts(mu - 1.7, mu + 1.7, v0, v0 + .9), [], C.ink);
    }
    {
      const [u0, u1, v0, v1] = kc, sw = .55, cv = (v0 + v1) / 2;
      strokes(sw, [[u0 + sw / 2, v0], [u0 + sw / 2, v1]], [[u1, v1 - .2], [u0 + sw, cv], [u1, v0 + .2]]);
    }
    {
      const [u0, u1, v0, v1] = bis, sw = .4;
      flatOn(m.label, 'front', .18, rectPts(u0, u1, v0, v1, 1, 2), [rectPts(u0 + sw, u1 - sw, v0 + sw, v1 - sw, .7, 2)], C.ink);
      write(m.label, 'front', .18, 'S', {u: (u0 + u1) / 2, v: (v0 + v1) / 2, cap: 3.2, width: 2.2, weight: .2}, C.ink);
    }
  }
  {
    // The iCUE LINK group: the printed frame broken by the badge and USB - TACH, two LINK ports, the USB-C, the fan-speed socket.
    const [f0, f1, g0, g1] = LINK.frame, w = .3;
    const seg = (a0, a1, b0, b1) => flatOn(m.coat, 'front', .03, rectPts(a0, a1, b0, b1), [], C.grey);
    seg(f0 - w, f0, g0, LINK.words - 1.1); seg(f0 - w, f0, LINK.words + 1.1, g1); seg(f1, f1 + w, g0, LINK.words - 1.1); seg(f1, f1 + w, LINK.words + 1.1, g1);
    seg(f0 - w, f1 + w, g0 - w, g0); seg(f0 - w, f0 + 1.2, g1, g1 + w); seg(f1 - 1.2, f1 + w, g1, g1 + w);
    const [b0, b1, c0, c1] = LINK.badge, [hu, hv, hr] = LINK.hex;
    flatOn(m.coat, 'front', .03, rectPts(b0, b1, c0, c1, 1.2), [rectPts(b0 + .35, b1 - .35, c0 + .35, c1 - .35, .9)], C.grey);
    flatOn(m.coat, 'front', .03, circlePts(hu, hv, hr, 6), [circlePts(hu, hv, hr - .4, 6)], C.grey);
    fitGlyphs(m.coat, 'front', .03, LOGO.slice(0, 4), hu + .1, hv - .15, 2.5, C.grey);
    const {text: name, ...badge} = LINK_WORDS.name, {text: words, ...frame} = LINK_WORDS.ports;
    write(m.coat, 'front', .03, name, badge, C.grey);
    write(m.coat, 'front', .03, words, frame, C.grey);
    for (const [p0, p1, q0, q1] of LINK.ports) {
      const inner = rectPts(p0 + 1.7, p1 - 1.7, q0 + 1.4, q1 - 1.4, 1.3);
      raised(m.plastic, 'front', 0, rectPts(p0, p1, q0, q1, 1.6), .5, C.port, [inner]);
      sunk(m.plastic, 'front', inner, 4, C.black, C.black, .5);
      flatOn(m.metal, 'front', -1.2, rectPts(p0 + 2.6, p1 - 2.6, (q0 + q1) / 2 - .35, (q0 + q1) / 2 + .35), [], lin(0x3a3c3f));
    }
    {
      const [cu, cv, len, wid] = LINK.usbc, r = wid / 2, shell = [...arcPts(cu, cv + len / 2 - r, r, 0, Math.PI, 8), ...arcPts(cu, cv - len / 2 + r, r, Math.PI, TAU, 8)];
      const inside = [...arcPts(cu, cv + len / 2 - r, r - .35, 0, Math.PI, 8), ...arcPts(cu, cv - len / 2 + r, r - .35, Math.PI, TAU, 8)];
      flatOn(m.metal, 'front', .04, shell, [inside], C.steel);
      sunk(m.plastic, 'front', inside, 4, C.black, C.black);
      flatOn(m.plastic, 'front', -1.5, rectPts(cu - .35, cu + .35, cv - len / 2 + 1.6, cv + len / 2 - 1.6), [], lin(0x18191b));
    }
    {
      const [t0, t1, s0, s1] = LINK.tach, inner = rectPts(t0 + 1.2, t1 - 1.2, s0 + 1.2, s1 - 1.2);
      raised(m.plastic, 'front', 0, rectPts(t0, t1, s0, s1, .4), .5, C.port, [inner]);
      sunk(m.plastic, 'front', inner, 3, C.black, C.black, .5);
      for (const v of [(s0 + s1) / 2 + 1.25, (s0 + s1) / 2 - 1.25]) flatOn(m.metal, 'front', -1.5, rectPts(t0 + 2.6, t0 + 3.3, v - .32, v + .32), [], C.steel);
    }
    flatOn(m.coat, 'front', .03, rectPts(...LINK.tag, .5), [], C.tag);
    for (const [u, v] of LINK.screws) crossHead('front', u, v, 2.75);
    // The HIGH VOLTAGE sticker over the tab's right screw: a black disc,
    // HIGH VOLTAGE • DANGER • round it in white, the bolt in the middle.
    flatOn(m.label, 'front', .62, circlePts(DANGER.u, DANGER.v, DANGER.r, 32), [], C.ink);
    const {foot, tall} = DANGER, mid = foot + tall / 2, rad = Math.PI / 180;
    for (const [text, from, to] of DANGER.words) {
      const line = textStrokes(text, {u: 0, v: tall / 2, cap: tall, weight: .19, width: (from - to) * rad * mid});
      ink(m.label, 'front', .63, bendStrokes(line, DANGER.u, DANGER.v, foot, mid, (from + to) / 2 * rad), C.white);
    }
    for (const a of DANGER.dots) flatOn(m.label, 'front', .63, circlePts(DANGER.u + mid * Math.cos(a * rad), DANGER.v + mid * Math.sin(a * rad), .24, 8), [], C.white);
    // The bolt, traced on the photograph about the sticker's middle.
    const bolt = [[.2, 1.75], [.4, 1.75], [.45, 1.45], [.55, .55], [1.35, .5], [1.33, -1.25], [1.22, -1.65], [.1, -1.95], [.05, -1.45], [.2, -.6], [-.55, -.55],
      [-.2, .65]].map(([a, b]) => [DANGER.u + a, DANGER.v + b]);
    flatOn(m.label, 'front', .64, bolt, [], C.white);
  }

  // ---- inside: dark walls facing in, so the grilles show no daylight through the box ----------------------------------
  {
    const box = new T.BoxGeometry(2 * L - 1.6, 2 * H - 1.6, 2 * W - 1.6).toNonIndexed(), p = box.attributes.position.array;
    for (let i = 0; i < p.length; i += 9) for (let k = 0; k < 3; k++) [p[i + 3 + k], p[i + 6 + k]] = [p[i + 6 + k], p[i + 3 + k]];
    box.computeVertexNormals(); put(m.plastic, box, C.cavity);
  }

  for (const [mat, parts] of batches) {
    const mesh = new T.Mesh(mergeGeometries(T, parts), mat);
    mesh.name = `HX1200i SHIFT · ${mat.name}`;
    root.add(mesh);
  }
  root.traverse(o => {if (o.isMesh) {o.castShadow = !o.material.alphaMap; o.receiveShadow = true;}});
  // Every word is drawn here, so nothing is left for a page to print.
  return {root, fan, rotor, sockets: Object.freeze(sockets), ports: linkPorts(), markings: Object.freeze([]), lights: Object.freeze([])};
}

// The cut-out a socket's housing sits in: its body and the latch's notch, as one outline (u, v).
function socketOutline({box: [u0, u1, v0, v1], latch: [l0, l1, w0, w1], up}) {
  return up
    ? [[u0, v0], [u1, v0], [u1, w0], [l1, w0], [l1, w1], [u1, w1], [u1, v1], [u0, v1]]
    : [[u0, v0], [u1, v0], [u1, v1], [l1, v1], [l1, w1], [l0, w1], [l0, v1], [u0, v1]];
}
// The vent's plane on the back: its rectangle, the corner the top chamfer takes cut off.
function ventPlane() {
  const [u0, u1, v0, v1] = VENT.rect, chamfer = u => H - CH.top[1] + (W - Math.abs(u)) * CH.top[1] / CH.top[0];
  const pts = [[u0, v0], [u1, v0]];
  for (const u of [u1, u0]) {
    if (chamfer(u) >= v1) pts.push([u, v1]);
    else {const cut = Math.sign(u) * (W - (v1 - H + CH.top[1]) * CH.top[0] / CH.top[1]); pts.push(...(u > 0 ? [[u, chamfer(u)], [cut, v1]] : [[cut, v1], [u, chamfer(u)]]));}
  }
  return pts;
}
// The ports a cable plugs into, in the supply's frame: where the plug goes in and which way.
function linkPorts() {
  const at = (u, v) => Object.freeze([L, v, -u]);
  const [a, b] = LINK.ports.map(([p0, p1, q0, q1]) => at((p0 + p1) / 2, (q0 + q1) / 2));
  const opening = INLET.opening.reduce(([su, sv], [u, v]) => [su + u / INLET.opening.length, sv + v / INLET.opening.length], [0, 0]);
  return Object.freeze([
    Object.freeze({name: 'iCUE LINK 1', kind: 'icue-link', position: a, outward: Object.freeze([1, 0, 0])}),
    Object.freeze({name: 'iCUE LINK 2', kind: 'icue-link', position: b, outward: Object.freeze([1, 0, 0])}),
    Object.freeze({name: 'USB-C', kind: 'usb-c', position: at(LINK.usbc[0], LINK.usbc[1]), outward: Object.freeze([1, 0, 0])}),
    Object.freeze({name: 'Fan speed', kind: 'tach', position: at((LINK.tach[0] + LINK.tach[1]) / 2, (LINK.tach[2] + LINK.tach[3]) / 2), outward: Object.freeze([1, 0, 0])}),
    Object.freeze({name: 'AC inlet', kind: 'iec-c14', position: Object.freeze([-L, +opening[1].toFixed(3), +opening[0].toFixed(3)]), outward: Object.freeze([-1, 0, 0])}),
  ]);
}
