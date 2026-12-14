/**
 * An LG UltraGear evo GX9 39GX950B (EDID "LG ULTRAGEAR+"), a 39-inch
 * curved 5K2K OLED, on the mouse pad's back edge. Units: millimetres. Its own
 * frame (root's local frame): +X its right as the owner faces the screen, +Y
 * up, +Z toward the owner (the screen faces +Z); x = 0 is the screen's centre
 * line, y = 0 the surface its foot stands on, z = 0 the middle of the glass.
 *
 * Sources, LG's own unless named:
 * - The product pages (lg.com/us/monitors/lg-39gx950b-b-gaming-monitor,
 *   lg.com/uk/monitors/ultragear-evo/39gx950b-b/): 921.4 × 605.4 (stand up) or
 *   495.4 (down) × 322.8 mm with the stand, 921.4 × 405.0 × 118.7 mm without;
 *   1500R; 5120 × 2160 at 0.1776 mm (a 909.31 × 383.62 mm picture, 38.86 in);
 *   165 Hz (330 Hz at 2560 × 1080 in its dual mode); one DisplayPort 2.1, two
 *   HDMI 2.1, one USB-C, two USB-A, a 4-pole headphone jack, a DC adapter;
 *   two 7 W speakers; 100 × 100 mm wall mount.
 * - The owner's manual (ENG_US, 2026-02-25, LG's support site): 110.0 mm of
 *   height travel (p. 10), tilt −8° to 15° and swivel 30° each way (p. 11);
 *   p. 9 draws the joystick low on the back of the housing, under the stand,
 *   and the [Dual-Mode] button under the front edge; p. 6 the Kensington slot
 *   at the owner's right of the stand; p. 4 says the plastic carries a glitter.
 * - LG's gallery renders (lg.com/us, 2000 px), each laid over this model drawn
 *   from a camera fitted to it (the head's corners, the foot's corners; every
 *   fit within two pixels), so their perspective is the model's own:
 *   side view (gallery 15): camera 15.2 m to the side, 0.51 m up, 3.0 px/mm;
 *   the foot's depth and 3 mm edge, the column, its sloped top and swept-out
 *   back, the arm, hinge block, slider and latch tab and their heights, the
 *   back's depth up the middle (26 mm at the top edge, 33 mm 56 mm down, the
 *   housing's 46.2) and the stand's release knob on the housing (a 1.3 mm nub
 *   in the outline, 134 mm above the head's bottom).
 *   Back view (gallery 16): camera 4.78 m behind, 0.43 m up, 2.15 px/mm at
 *   the housing: the hexagon housing, its bevel, the seam, the column's width
 *   and its arched top, the cable hole, the UG mark (58.3 × 55.3 mm, its
 *   middle 307 mm above the head's bottom), the VESA plate's top edge (a
 *   120 mm plate, 267 mm up) and the dotted UltraGear down the column (146 mm
 *   long, 229 to 375 mm up).
 *   Front view (gallery 01): camera 1.89 m in front, 0.37 m up, 2.10 px/mm at
 *   the ends: the borders, the column's width, the foot, the cable hole; its
 *   on-screen UG mark and UltraGear wordmark are the outlines traced for the
 *   marks (white on the picture, so their edges are sharp).
 *   Port close-up (gallery 14): the port order and spacing (5.41 px/mm at the
 *   plate), the two perforated port plates, the lip with its three clip
 *   notches over them, the label, the joystick in its hexagon bezel, the
 *   [Dual-Mode] button, the slanted speaker slots and the Kensington slot.
 *   Top view (in TFTCentral's review, LG's render, 1200 px, cropped through
 *   the foot, so no camera fits it there and the foot is not taken from it):
 *   the vents (2 mm slots 3.85 mm apart, in groups with 18 mm gaps), the arm,
 *   the column's top with LG's logo (17 mm wide) and its back bowed out in
 *   the middle (9 mm 56 mm out, so about 15 mm at its sides), the UltraGear on
 *   the foot (32 mm long, 5.2 mm high, 8.6 mm from the front edge, its right
 *   end 6.6 mm in from the corner).
 *   The cable hole from the back and front views together: 63 × 21 mm, its
 *   middle 136 mm up (the two views agree within a millimetre).
 * - Reviews' photos of the real one (PC Gamer's, TechRadar's, RTINGS'): the
 *   port bay, open from the seam down between the lower part's side walls
 *   (7.3 mm wide in LG's back view), the silver perforated plates under the
 *   lip facing back and down (1.45 mm holes 2.9 mm apart), the label wall;
 *   the column's curved back and its rounded bottom corners (about 9 mm, also
 *   in LG's foot close-up); the light bar unlit (a pale ribbed light guide in
 *   its channel, ribs about 3.5 mm apart); the black plastic edge round the
 *   glass.
 * - TFTCentral's review: a 1.5 mm plastic edge round the glass; about 8.5 mm
 *   of border at the top, about 12 mm at the sides and bottom (the bottom
 *   here is LG's 405.0 mm less the picture and the top: 12.88 mm; the sides
 *   come out of LG's width at 13.6 mm).
 * - The DisplayPort connector: 16.1 × 4.76 mm, 8.88 mm mating depth, one
 *   corner cut at 45° (DisplayPort 1.1a, as drawn to scale in Wikimedia
 *   Commons' "DisplayPort Connector.svg").
 * - LG's own logo (lg.com's lg_logo.svg) for the logo on the column's top.
 *
 * NOT from a source: the stand's height (the middle of its travel), tilt and
 * swivel (none) are not known; where it stands (MONITOR_POSE) is placed from
 * the mouse pad's pose; the back's depth near its bottom edge and behind
 * the housing; inside the port bay, the lip's 8 mm, the plates' 45° and 20 mm
 * and the label wall (only their look from behind and below is seen); the
 * ports' sizes beyond the connectors' standards; the joystick's and the
 * button's sizes and the speaker slots' size and pitch; the knob's size from
 * the close-up's scale; how deep each mark is raised or sunk; the plug's
 * moulding and the cable's route and size (a real one's cable has not been
 * seen). Not drawn: the power adapter's cable (its route is not known), the
 * label's print, the clip notches, the slot in the column's front the slider
 * runs in, the glitter in the plastic.
 * LG's 322.8 mm depth with the stand is not the drawn depth: LG's own side
 * and front views show the foot 248 mm deep with the screen's ends over its
 * front edge (the fitted side camera puts the foot's front and rear edges
 * within a pixel of it; the front camera, fitted to the head alone, puts the
 * whole outline within a pixel), so the foot is drawn from them.
 * LG's back and side renders show the port bay closed (a cover the reviewed
 * ones do not have; it is not in the box); the bay is drawn open, as the
 * photos show it, so below the seam the drawing is shallower than those two.
 * The light bar round the housing is drawn off.
 * Pure geometry: no DOM, network or hardware access.
 */
import { mergeGeometries, roundedRectShape } from './case-model.js';
import { seat } from './case-antenna.js';
import { PAD_DIMENSIONS, PAD_POSE, padToCase, onPad } from './case-mousepad.js';

// ---- LG's numbers ------------------------------------------------------------
const UP = 605.4, DOWN = 495.4, WIDTH = 921.4, HEAD_HEIGHT = 405.0, HEAD_DEPTH = 118.7;
// As it stands: the middle of the stand's travel (its real height is not known).
const TOP = (UP + DOWN) / 2, LOWERED = UP - TOP;
export const MONITOR_DIMENSIONS = Object.freeze({width: WIDTH, depth: 322.8, height: TOP,
  // What is drawn front to back: LG's own drawings put 248 mm there (see the header).
  drawnDepth: 248});
const R = 1500, HALF = WIDTH / 2, PITCH = .1776;
const zFront = x => R - Math.sqrt(R * R - x * x);
const Z_ENDS = zFront(HALF);                    // 72.53: the ends stand this far in front of the middle
const ARC = R * Math.asin(HALF / R);           // 468.27: half the front, along the curve
const HEAD_TOP = TOP, HEAD_BOTTOM = TOP - HEAD_HEIGHT;
// The picture on the glass, its borders (the top from TFTCentral, the bottom the rest) and the plastic edge.
const PIC_W = 5120 * PITCH, PIC_H = 2160 * PITCH, EDGE = 1.5;
const PIC_BOTTOM = HEAD_BOTTOM + (HEAD_HEIGHT - PIC_H - 8.5), PIC_TOP = PIC_BOTTOM + PIC_H;
export const MONITOR_SCREEN = Object.freeze({width: PIC_W, height: PIC_H, radius: R, pixels: Object.freeze([5120, 2160]),
  pitch: PITCH, bottom: PIC_BOTTOM, top: PIC_TOP, segments: 48});

// ---- where it stands ------------------------------------------------------------------
// The foot's rear edge is z = FOOT.back (its front 2 mm ahead of the screen's
// ends, the side view). It stands on the pad's top, centred on its width, its
// foot's rear edge on the pad's back edge, facing the pad's front.
const FOOT = {back: Z_ENDS - 246, thickness: 3};
const POSE_LOCAL = [0, PAD_DIMENSIONS.height, -PAD_DIMENSIONS.depth / 2 - FOOT.back];
export const MONITOR_POSE = Object.freeze({position: Object.freeze(padToCase(POSE_LOCAL)), rotationY: PAD_POSE.rotationY});

export const MONITOR_INFO = Object.freeze({
  model: 'LG UltraGear evo GX9 39GX950B',
  kind: 'Monitor · LG',
  about: 'A 39-inch curved (1500R) tandem OLED gaming monitor: 5120 × 2160 at up to 165 Hz, or 2560 × 1080 at 330 Hz in its dual mode. Its stand adjusts for height, tilt and swivel.',
  stats: Object.freeze(['39-inch curved OLED, 1500R', '5K2K · 5120 × 2160', '165 Hz']),
});

// Its card's status, from the stream's `screen` reading and the sentence the
// page composes about its socket.
const SCENE_NAME = /^[a-z][a-z0-9 -]{0,23}$/i;
export function monitorStatus(screen, where) {
  const place = typeof where === 'string' && where ? where : 'Its socket on the PC is not known yet';
  if (!screen || typeof screen !== 'object' || typeof screen.lit !== 'boolean') return {state: 'unknown', text: 'Checking', where: 'Waiting for the PC\'s report'};
  if (!screen.lit) return {state: 'unknown', text: 'Asleep', where: place};
  if (screen.saver === true) {
    const name = typeof screen.scene === 'string' && SCENE_NAME.test(screen.scene) ? `${screen.scene} ` : '';
    return {state: 'connected', text: `Playing the ${name}screen saver`, where: place};
  }
  return {state: 'connected', text: 'On', where: place};
}

// ---- the head --------------------------------------------------------------------------
// The back's depth behind the glass, along z: 7.5 mm at the ends, 43.5 mm up
// the middle (the top view's widths, fitted), thinning toward the top edge as
// the side view shows (26 mm at its top, 33 mm 56 mm down) and, estimated,
// toward the bottom edge.
const T_END = 7.5, T_BULGE = 36;
const vTop = s => s >= 263 ? 1 : .5 + .5 * (1 - (1 - s / 263) ** 2);
const vBottom = s => s >= 100 ? 1 : .5 + .5 * (1 - (1 - s / 100) ** 2);
function backDepth(x, y) {
  const v = Math.min(vTop(Math.max(0, HEAD_TOP - y)), vBottom(Math.max(0, y - HEAD_BOTTOM)));
  return T_END + T_BULGE * Math.max(0, 1 - (x / HALF) ** 2) * v;
}
// The hexagon housing of the light bar on the back: its face is LG's 118.7 mm
// behind the ends (46.17 mm behind the glass), following the curve. Its
// outline, mm above the head's bottom edge: the lower part from the bottom
// (±120.7) to the seam (±132.1 at 78.7), the widest point (±144.9 at 131.3)
// and the top (±78.3 at 342.8); the light bar's channel round its upper part
// is 7.9 mm wide at the sides and 10.2 mm at the top.
const HOUSING_T = HEAD_DEPTH - Z_ENDS;
const H = {bottom: 120.7, seam: [132.1, 78.7], wide: [144.9, 131.3], top: [78.3, 342.8], bevel: 7.9, topBevel: 10.2};
const smin = (a, b, k) => {const h = Math.max(k - Math.abs(a - b), 0) / k; return Math.min(a, b) - h * h * k / 4;};
function housingHigh(x) {
  const a = Math.abs(x), side = H.wide[1] + (H.wide[0] - a) * (H.top[1] - H.wide[1]) / (H.wide[0] - H.top[0]);
  return smin(H.top[1], side, 24);
}
// The lower part's outer edge, half its width at a height s above the head's bottom.
const outerAt = s => H.bottom + s * (H.seam[0] - H.bottom) / H.seam[1];
// The port bay under the seam (the reviews' photos and LG's close-up): open to
// the back between the lower part's side walls (7.3 mm wide, LG's back view);
// a lip 8 mm under the seam; behind it the ledge (6 mm deep, estimated) and the
// two port plates facing back and down at 45° (20 mm, estimated), split by a
// rib; under them the label wall down to the bottom, leaning a little back.
const BAY = {wall: 7.3, lip: 8, ledge: 6, plate: 20, tilt: Math.PI / 4, rib: 6};
const LIP = H.seam[1] - BAY.lip;                        // 70.7: the lip's lower edge
const openAt = s => outerAt(s) - BAY.wall;            // half the opening's width at a height s
const OPEN_TOP = openAt(LIP), OPEN_BOTTOM = openAt(0);  // 123.6 and 113.4
// The face's lower edge: the lip over the opening, the seam over the side walls, then the bevel's sides.
function housingLow(x) {
  const a = Math.abs(x);
  if (a < OPEN_TOP) return LIP;
  if (a <= H.seam[0]) return H.seam[1];
  return H.seam[1] + (a - H.seam[0]) * (H.wide[1] - H.seam[1]) / (H.wide[0] - H.seam[0]);
}
// The plates, in the y–z plane: OUT their outward normal, PLATE_UP up along them.
const OUT = Object.freeze([0, -Math.sin(BAY.tilt), -Math.cos(BAY.tilt)]), PLATE_UP = [0, Math.cos(BAY.tilt), -Math.sin(BAY.tilt)];
// A point on the plates: s mm down from their top edge, as [height above the head's bottom, mm forward of the face].
const onPlate = s => [LIP - s * Math.cos(BAY.tilt), BAY.ledge + s * Math.sin(BAY.tilt)];
const PLATE_LOW = onPlate(BAY.plate);
// The label wall's foot meets the head's bottom where the back's fillet starts (3 mm).
const wallFoot = x => HOUSING_T - backDepth(x, HEAD_BOTTOM) + 3;
// The ports on the plates, x from the middle (+ is the owner's right), along
// the plates' middle: from the owner's right, HDMI 1, HDMI 2, DisplayPort |
// USB-C, two USB-A one over the other, the headphone jack, the DC input.
const PORTS = {hdmi1: 76.1, hdmi2: 52.3, dp: 28.2, usbc: -17.6, usba: -41.6, phone: -61.7, dc: -79.1};
const PORT_ROW = onPlate(BAY.plate / 2);
const DP_AT = Object.freeze([PORTS.dp, HEAD_BOTTOM + PORT_ROW[0], zFront(PORTS.dp) - HOUSING_T + PORT_ROW[1]]);

// ---- the stand ---------------------------------------------------------------------------
// From the side view (depths behind the ends, heights with the stand up, less
// LOWERED here) and the top view (widths): the hinge block on the housing, the
// arm with its rounded end, the slider into the column, the column (its top
// rising toward the back, its back curving out in the middle and sweeping out
// over the last 84 mm, a 63 × 21 mm cable hole through it) and the 3 mm metal plate.
const d = depth => Z_ENDS - depth;
const STAND = {
  hinge: {width: 70.7, near: d(117), far: d(139), nearY: [370.7, 434.5], farY: [382.3, 424.2]},
  arm: {width: 67.5, round: d(143.6), back: d(178), y: [383.0, 424.2]},
  slider: {width: 47, front: d(176), back: d(200), y: [385.0, 422.8]},
  // The latch tab under the slider (its width is not seen in any view: the slider's).
  tab: {width: 47, front: d(162), back: d(189), y: [380.3, 384]},
  // round: the top corners' radius, foot: the bottom corners', bulge: how far
  // the back's middle stands out behind its sides (the top view), arch: how
  // much the top drops toward its sides besides (the back view).
  column: {width: 141, front: d(197.8), back: d(230.1), top: [435.8, 444.1], round: 9, foot: 9, bulge: 15, arch: 2, flare: [84, 6.6], corner: 2.5},
  hole: {width: 63, height: 21, y: 136},
};
const COLUMN_R = ((STAND.column.width / 2) ** 2 + STAND.column.bulge ** 2) / (2 * STAND.column.bulge);
// How far in front of the back's middle the column's back is at x (its curve in plan).
const columnSag = x => COLUMN_R - Math.sqrt(Math.max(0, COLUMN_R * COLUMN_R - x * x));
// The plate's outline, [x, mm forward of its rear edge], corners rounded by r:
// the rear edge, the chamfers out to the widest point, the sides in to the front.
const FOOT_OUTLINE = [[51.3, 0, 17], [155.5, 68.6, 10], [98.3, 248, 7], [-98.3, 248, 7], [-155.5, 68.6, 10], [-51.3, 0, 17]];
export const MONITOR_STAND = Object.freeze({
  foot: Object.freeze({back: FOOT.back, front: FOOT.back + 248, thickness: FOOT.thickness, outline: Object.freeze(FOOT_OUTLINE.map(([x, u]) => Object.freeze([x, FOOT.back + u])))}),
  column: Object.freeze({half: STAND.column.width / 2, front: STAND.column.front, back: STAND.column.back, top: STAND.column.top[0],
    flare: STAND.column.back - STAND.column.flare[1], bulge: STAND.column.bulge}),
  hole: Object.freeze({...STAND.hole}),
});

// ---- the marks --------------------------------------------------------------------------
// Where each sits (mm; heights above the head's bottom edge, or above the
// surface for the stand's): LG's back, top and foot views.
export const MONITOR_MARKS = Object.freeze({
  // The UG mark on the housing's face, raised.
  logo: Object.freeze({width: 58.3, height: 55.3, middle: 307.4, raised: .8}),
  // UltraGear in dots down the column's back, the letters' tops toward the owner's left (the right of someone behind it).
  column: Object.freeze({length: 146, from: 229, to: 375, pitch: 1.8, dot: .95}),
  // UltraGear on the foot's front right, reading to the owner's right.
  foot: Object.freeze({length: 32, left: 59.7, fromFront: 8.6}),
  // LG's logo on the column's top, the letters' tops toward the back.
  top: Object.freeze({width: 17}),
  // The VESA plate on the housing round the hinge block, and the stand's release knob under it.
  vesa: Object.freeze({width: 120, height: 120, middle: 206.6, radius: 9, raised: .6}),
  knob: Object.freeze({diameter: 11.6, height: 133.6, raised: 2}),
});
// The UG mark on the housing, as seen from behind: [outline, ...holes] of flat x, y pairs in mm, y up, centred.
const UG_MARK = [
  [[29,27.65,28.03,26.92,27.8,26.51,6.33,6.29,4.68,4.29,3.28,1.9,2.31,-0.46,1.86,-2.17,1.62,-3.82,1.55,-27.61,2.35,-27.07,13.87,-16.08,15.36,-14.37,
    17.06,-12.09,18.35,-9.68,19.03,-8.15,19.83,-5.83,24.06,9.71,10.54,-2.98,10.62,-3.15,14.63,-3.16,14.78,-3.3,14.59,-4.06,13.63,-6.83,11.71,-10.4,
    9.88,-12.81,7.33,-15.45,7.11,-15.42,7.06,-14.98,7.06,-6.03,7.25,-4.06,7.59,-2.46,8.03,-1.13,9.01,0.88,10.78,3.32,22.9,14.85,24.02,16,25.47,17.84,
    26.27,19.19,27.2,21.14,28.9,27.08,29.15,27.4]],
  [[-29.15,27.57,-26.84,18.78,-23.94,8.46,-23.91,7.74,-23.7,7.46,-23.61,6.82,-23.28,6.01,-19.92,-6.19,-18.55,-9.68,-16.79,-12.72,-15.5,-14.46,-14.22,
    -15.94,-2.85,-26.82,-1.82,-27.65,-1.85,-3.78,-2.46,-0.73,-3.41,1.72,-4.07,3,-5.79,5.53,-7.12,6.82,-7.3,6.82,-7.4,6.17,-7.29,4.01,-7.26,-15.3,-7.36,
    -15.49,-7.52,-15.49,-9.15,-13.89,-10.89,-11.87,-12.18,-10.03,-13.31,-7.99,-14.27,-5.75,-14.94,-3.62,-17.31,5.09,-17.51,6.17,-17.96,7.46,-20.28,
    16.04,-20.76,17.54,-21.41,18.94,-22.37,20.58,-23.65,22.27]]
];
// The UltraGear wordmark: x along the line from 0 to its length, y up from the baseline, in cap heights.
const ULTRAGEAR = [
  [[3.59,0.99,3.48,0.97,3.38,0.92,3.31,0.86,3.24,0.76,3.19,0.63,3.18,0.53,3.19,0.38,3.22,0.3,3.24,0.24,3.31,0.14,3.42,0.06,3.48,0.04,3.56,0.02,3.62,
    0.01,3.99,0.01,4,0.02,3.99,0.55,3.65,0.55,3.64,0.55,3.58,0.43,3.59,0.43,3.82,0.43,3.83,0.42,3.84,0.41,3.84,0.16,3.84,0.15,3.82,0.14,3.6,0.15,3.5,
    0.18,3.46,0.21,3.42,0.25,3.39,0.29,3.36,0.35,3.35,0.44,3.35,0.59,3.38,0.7,3.43,0.77,3.48,0.81,3.54,0.84,3.58,0.85,3.66,0.86,3.89,0.86,3.95,0.98,
    3.95,0.99]],
  [[0,1.02,0.01,0.3,0.02,0.21,0.06,0.13,0.1,0.08,0.16,0.05,0.27,0.03,0.61,0.03,0.66,0.04,0.72,0.08,0.76,0.12,0.79,0.18,0.81,0.22,0.8,1.01,0.68,1.01,
    0.65,1.01,0.64,1.01,0.65,0.46,0.64,0.41,0.65,0.37,0.65,0.28,0.64,0.22,0.61,0.19,0.55,0.16,0.32,0.16,0.25,0.17,0.22,0.18,0.19,0.22,0.17,0.26,0.16,
    1.01,0.12,1.02]],
  [[2.51,0.73,2.49,0.7,2.44,0.61,2.45,0.6,2.77,0.6,2.83,0.59,2.86,0.58,2.88,0.55,2.89,0.5,2.89,0.45,2.87,0.43,2.58,0.44,2.52,0.43,2.45,0.39,2.41,0.33,
    2.38,0.25,2.39,0.2,2.39,0.15,2.43,0.09,2.45,0.06,2.49,0.04,2.56,0.01,3.04,0.01,3.04,0.53,3.03,0.58,2.99,0.64,2.94,0.69,2.88,0.72,2.8,0.73], [2.88,
    0.32,2.89,0.3,2.89,0.15,2.88,0.13,2.61,0.14,2.58,0.15,2.56,0.17,2.54,0.2,2.54,0.25,2.56,0.29,2.61,0.32]],
  [[4.39,0.74,4.33,0.73,4.26,0.69,4.18,0.63,4.13,0.55,4.11,0.47,4.1,0.41,4.1,0.35,4.11,0.27,4.14,0.2,4.17,0.14,4.21,0.09,4.28,0.05,4.33,0.03,4.38,0.01,
    4.42,0.01,4.69,0.01,4.75,0.14,4.41,0.14,4.35,0.16,4.32,0.18,4.27,0.25,4.26,0.29,4.26,0.3,4.27,0.3,4.79,0.3,4.8,0.31,4.8,0.4,4.78,0.49,4.76,0.56,
    4.73,0.61,4.71,0.64,4.65,0.69,4.55,0.73,4.48,0.74], [4.43,0.61,4.51,0.61,4.55,0.6,4.58,0.58,4.6,0.55,4.62,0.51,4.64,0.46,4.64,0.43,4.62,0.43,4.26,
    0.43,4.25,0.45,4.26,0.47,4.27,0.5,4.29,0.55,4.35,0.6,4.39,0.61]],
  [[5.02,0.72,5,0.72,4.95,0.61,4.95,0.6,5.26,0.6,5.32,0.59,5.35,0.58,5.38,0.54,5.38,0.46,5.38,0.44,5.37,0.44,5.06,0.43,4.99,0.41,4.96,0.39,4.94,0.37,
    4.91,0.34,4.89,0.27,4.89,0.18,4.9,0.14,4.93,0.09,4.98,0.04,5.04,0.02,5.12,0.01,5.53,0.02,5.53,0.05,5.52,0.52,5.51,0.59,5.48,0.64,5.44,0.68,5.35,
    0.72,5.25,0.72], [5.38,0.32,5.38,0.3,5.39,0.15,5.38,0.14,5.36,0.13,5.12,0.14,5.08,0.14,5.05,0.18,5.04,0.21,5.04,0.25,5.05,0.27,5.07,0.3,5.08,0.31,
    5.11,0.32]],
  [[1.4,0.96,1.4,0.95,1.4,0.24,1.41,0.19,1.42,0.15,1.44,0.1,1.46,0.08,1.49,0.05,1.54,0.03,1.62,0.02,1.78,0.02,1.82,0.08,1.85,0.14,1.63,0.15,1.59,0.16,
    1.57,0.2,1.56,0.23,1.55,0.59,1.57,0.61,1.78,0.61,1.84,0.73,1.56,0.74,1.55,0.76,1.55,0.96]],
  [[1.01,1.01,1.01,1,1.02,0.14,1.03,0.1,1.05,0.07,1.08,0.05,1.1,0.03,1.13,0.02,1.25,0.02,1.32,0.14,1.21,0.15,1.18,0.17,1.17,0.18,1.16,1,1.15,1.01]],
  [[2.14,0.73,2.08,0.72,2.05,0.7,2.02,0.68,1.97,0.62,1.94,0.57,1.93,0.47,1.94,0.04,1.94,0.01,2.09,0.02,2.09,0.49,2.09,0.52,2.1,0.55,2.12,0.57,2.17,0.6,
    2.31,0.6,2.37,0.72,2.38,0.72,2.37,0.73]],
  [[5.89,0.73,5.83,0.71,5.77,0.68,5.73,0.65,5.71,0.62,5.69,0.56,5.68,0.5,5.68,0.06,5.69,0.01,5.81,0.02,5.83,0.02,5.83,0.47,5.83,0.52,5.84,0.55,5.87,
    0.58,5.9,0.59,6.05,0.6,6.11,0.72,6.1,0.73]]
];
// LG's logo, the face (its light parts) and the letters, in mm, y up, centred.
const LG_LOGO = [
  [[6.48,-0.58,7.43,-0.58,7.43,-1.47,7.33,-1.5,7.2,-1.53,7.06,-1.56,6.91,-1.58,6.75,-1.6,6.59,-1.6,6.12,-1.56,5.76,-1.42,5.5,-1.2,5.32,-0.88,5.22,
    -0.48,5.19,0.02,5.22,0.51,5.32,0.91,5.49,1.24,5.75,1.48,6.1,1.62,6.57,1.67,6.84,1.66,7.08,1.61,7.28,1.54,7.46,1.43,7.62,1.3,7.76,1.14,8.48,1.81,
    8.24,2.09,7.95,2.31,7.62,2.46,7.27,2.56,6.91,2.62,6.55,2.64,5.8,2.56,5.18,2.34,4.69,1.98,4.34,1.47,4.13,0.82,4.06,0.03,4.12,-0.75,4.32,-1.41,4.66,
    -1.92,5.14,-2.29,5.76,-2.52,6.54,-2.59,6.93,-2.58,7.3,-2.53,7.66,-2.46,7.98,-2.36,8.26,-2.24,8.5,-2.1,8.5,0.37,6.48,0.37,6.48,-0.58]],
  [[1.51,-1.53,1.51,2.56,0.34,2.56,0.34,-2.52,3.92,-2.52,3.92,-1.53,1.51,-1.53]],
  [[-2.36,-0.12,-2.36,-0.13,-2.49,-0.88,-2.8,-1.55,-3.26,-2.12,-3.84,-2.55,-4.52,-2.83,-5.28,-2.93,-6.06,-2.83,-6.76,-2.53,-7.35,-2.07,-7.81,-1.48,
    -8.1,-0.78,-8.21,0,-8.1,0.78,-7.81,1.48,-7.35,2.07,-6.76,2.53,-6.06,2.83,-5.28,2.93,-5.26,2.93,-5.24,2.93,-5.21,2.93,-5.19,2.93,-5.17,2.93,-5.14,
    2.93,-5.14,3.22,-5.17,3.22,-5.19,3.22,-5.21,3.23,-5.24,3.23,-5.26,3.23,-5.28,3.23,-6.14,3.11,-6.91,2.79,-7.56,2.28,-8.06,1.63,-8.39,0.86,-8.5,0,
    -8.39,-0.86,-8.06,-1.63,-7.56,-2.28,-6.91,-2.79,-6.14,-3.11,-5.28,-3.23,-4.43,-3.11,-3.66,-2.79,-3.01,-2.28,-2.5,-1.63,-2.18,-0.86,-2.06,0,-2.06,
    0.03,-2.07,0.06,-2.07,0.09,-2.07,0.12,-2.07,0.14,-2.07,0.17,-4.34,0.17,-4.34,-0.12,-2.36,-0.12]],
  [[-4.35,-1.36,-5.14,-1.36,-5.14,1.66,-5.44,1.66,-5.44,-1.65,-5.14,-1.65,-5.14,-1.65,-4.35,-1.65,-4.35,-1.36]],
  [[-6.48,0.77,-6.44,0.77,-6.39,0.78,-6.35,0.79,-6.31,0.8,-6.27,0.82,-6.23,0.84,-6.2,0.87,-6.16,0.9,-6.14,0.93,-6.11,0.97,-6.09,1.01,-6.07,1.05,-6.05,
    1.09,-6.04,1.13,-6.04,1.18,-6.03,1.22,-6.04,1.27,-6.04,1.31,-6.05,1.35,-6.07,1.4,-6.09,1.44,-6.11,1.47,-6.14,1.51,-6.17,1.54,-6.2,1.57,-6.24,1.6,
    -6.27,1.62,-6.31,1.64,-6.35,1.65,-6.4,1.67,-6.44,1.67,-6.49,1.67,-6.53,1.67,-6.57,1.67,-6.62,1.65,-6.66,1.64,-6.7,1.62,-6.73,1.6,-6.77,1.57,-6.8,
    1.54,-6.83,1.51,-6.86,1.47,-6.88,1.43,-6.9,1.39,-6.91,1.35,-6.93,1.31,-6.93,1.27,-6.93,1.22,-6.93,1.19,-6.93,1.16,-6.93,1.13,-6.92,1.1,-6.91,1.07,
    -6.9,1.05,-6.89,1.02,-6.87,0.99,-6.86,0.97,-6.84,0.94,-6.82,0.92,-6.8,0.9,-6.78,0.88,-6.76,0.86,-6.73,0.84,-6.71,0.83,-6.68,0.81,-6.65,0.8,-6.63,
    0.79,-6.6,0.78,-6.57,0.78,-6.54,0.77,-6.51,0.77,-6.48,0.77]]
];
const ULTRAGEAR_LENGTH = Math.max(...ULTRAGEAR.flatMap(([outline]) => outline.filter((_, i) => i % 2 === 0)));

// ---- small builders ------------------------------------------------------------------
function grid(T, rows, {flip = false, uv = null, skip = null} = {}) {
  const m = rows[0].length, positions = rows.flat(2), index = [];
  for (let i = 0; i < rows.length - 1; i++) for (let j = 0; j < m - 1; j++) {
    if (skip && skip(i, j)) continue;
    const a = i * m + j, b = a + m;
    index.push(...(flip ? [a, b + 1, b, a, a + 1, b + 1] : [a, b, b + 1, a, b + 1, a + 1]));
  }
  const geometry = new T.BufferGeometry();
  geometry.setAttribute('position', new T.Float32BufferAttribute(positions, 3));
  if (uv) geometry.setAttribute('uv', new T.Float32BufferAttribute(uv.flat(2), 2));
  geometry.setIndex(index); geometry.computeVertexNormals();
  return geometry;
}
// A piece of the glass's curve: columns at arc lengths `s`, rows at heights `y`; it faces the owner.
const onCurve = s => [R * Math.sin(s / R), R - R * Math.cos(s / R)];
function curvePatch(T, s, y, uv = null) {
  return grid(T, y.map(yy => s.map(ss => {const [x, z] = onCurve(ss); return [x, yy, z];})), {uv, flip: true});
}
// A flat part on a face: `n` its outward normal, `up` its up direction.
function onFace(T, geometry, center, n, up) {
  const N = new T.Vector3(...n), V = new T.Vector3(...up), U = new T.Vector3().crossVectors(V, N);
  return geometry.applyMatrix4(new T.Matrix4().makeBasis(U, V, N).setPosition(...center));
}
// A flat polygon from points in order (fanned from its first point, so convex ones only), facing the side `toward`.
function polygon(T, points, toward) {
  const g = new T.BufferGeometry(), index = [];
  for (let k = 1; k < points.length - 1; k++) index.push(0, k, k + 1);
  g.setAttribute('position', new T.Float32BufferAttribute(points.flat(), 3)); g.setIndex(index); g.computeVertexNormals();
  const n = g.attributes.normal;
  if (n.getX(0) * toward[0] + n.getY(0) * toward[1] + n.getZ(0) * toward[2] < 0) {g.setIndex(index.map((_, i) => index[i - i % 3 + 2 - i % 3])); g.computeVertexNormals();}
  return g;
}
const rounded = (T, w, h, r) => roundedRectShape(T, new T.Shape(), 0, 0, w, h, r);
const stadium = (T, w, h) => {
  const s = new T.Shape(), r = h / 2, c = w / 2 - r;
  s.moveTo(-c, -r); s.lineTo(c, -r); s.absarc(c, 0, r, -Math.PI / 2, Math.PI / 2, false); s.lineTo(-c, r); s.absarc(-c, 0, r, Math.PI / 2, Math.PI * 1.5, false);
  return s;
};
// Shapes from a mark's outlines ([outline, ...holes] of flat pairs), each point through `map`.
function markShapes(T, data, map = (x, y) => [x, y]) {
  const path = (flat, P) => {const pts = []; for (let k = 0; k < flat.length; k += 2) pts.push(new T.Vector2(...map(flat[k], flat[k + 1]))); return new P(pts);};
  return data.map(([outer, ...holes]) => {const s = path(outer, T.Shape); s.holes.push(...holes.map(h => path(h, T.Path))); return s;});
}
// Whether a point lies in a mark's ink (inside an outline and in none of its holes).
function inMark(data, x, y) {
  const inside = flat => {
    let c = false;
    for (let i = 0, j = flat.length - 2; i < flat.length; j = i, i += 2) {
      const [xi, yi, xj, yj] = [flat[i], flat[i + 1], flat[j], flat[j + 1]];
      if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) c = !c;
    }
    return c;
  };
  return data.some(([outer, ...holes]) => inside(outer) && !holes.some(inside));
}
// Where the column's dots are ([x, y] on its back): the wordmark sampled on the
// dots' grid, worked out once. Along the line is down the column; up the
// letters is toward -x (the owner's left).
let COLUMN_DOTS = null;
function columnDots() {
  if (COLUMN_DOTS) return COLUMN_DOTS;
  const {length, from, to, pitch} = MONITOR_MARKS.column, cap = length / ULTRAGEAR_LENGTH, dots = [];
  for (let y = from; y <= to; y += pitch) for (let x = -cap * .6; x <= cap * .6; x += pitch) if (inMark(ULTRAGEAR, (to - y) / cap, .5 - x / cap)) dots.push([x, y]);
  return (COLUMN_DOTS = dots);
}
// A polygon with rounded corners, [x, y, r] in order, as a Shape's points.
function roundedPolygon(points, steps = 6) {
  const out = [], n = points.length;
  points.forEach(([x, y, r], i) => {
    const [px, py] = points[(i + n - 1) % n], [nx, ny] = points[(i + 1) % n];
    const a = Math.hypot(px - x, py - y), b = Math.hypot(nx - x, ny - y);
    const ux = (px - x) / a, uy = (py - y) / a, vx = (nx - x) / b, vy = (ny - y) / b;
    const angle = Math.acos(Math.max(-1, Math.min(1, ux * vx + uy * vy))), t = r / Math.tan(angle / 2);
    const p0 = [x + ux * t, y + uy * t], p1 = [x + vx * t, y + vy * t];
    // The arc's centre lies along the bisector, r / sin(angle / 2) from the corner.
    const bx = ux + vx, by = uy + vy, bl = Math.hypot(bx, by), k = r / Math.sin(angle / 2), cx = x + bx / bl * k, cy = y + by / bl * k;
    let a0 = Math.atan2(p0[1] - cy, p0[0] - cx), a1 = Math.atan2(p1[1] - cy, p1[0] - cx);
    while (a1 - a0 > Math.PI) a1 -= 2 * Math.PI;
    while (a0 - a1 > Math.PI) a1 += 2 * Math.PI;
    for (let k2 = 0; k2 <= steps; k2++) {const t2 = a0 + (a1 - a0) * k2 / steps; out.push([cx + r * Math.cos(t2), cy + r * Math.sin(t2)]);}
  });
  return out;
}
// A non-indexed geometry with the triangles `pick` chooses split in four, `levels`
// times over (every shared edge is split at its middle, so no cracks open).
function subdivided(T, geometry, pick, levels) {
  const p = geometry.attributes.position, out = [];
  let tris = [];
  for (let i = 0; i < p.count; i += 3) {
    const t = [0, 1, 2].map(k => [p.getX(i + k), p.getY(i + k), p.getZ(i + k)]);
    (pick(...t) ? tris : out).push(t);
  }
  const mid = (a, b) => [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2];
  for (let l = 0; l < levels; l++) tris = tris.flatMap(([a, b, c]) => {const ab = mid(a, b), bc = mid(b, c), ca = mid(c, a); return [[a, ab, ca], [ab, b, bc], [ca, bc, c], [ab, bc, ca]];});
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.Float32BufferAttribute([...out, ...tris].flat(2), 3));
  geometry.dispose();
  return g;
}
// The DisplayPort outline, w × h with one corner cut at 45° (the lower left as drawn).
function dpOutline(T, w, h, cut, r = .25) {
  const s = new T.Shape(), x = w / 2, y = h / 2;
  s.moveTo(-x + cut, -y); s.lineTo(x - r, -y); s.quadraticCurveTo(x, -y, x, -y + r); s.lineTo(x, y - r); s.quadraticCurveTo(x, y, x - r, y);
  s.lineTo(-x + r, y); s.quadraticCurveTo(-x, y, -x, y - r); s.lineTo(-x, -y + cut); s.closePath();
  return s;
}

// ---- the plug --------------------------------------------------------------------------------
// A full-size DisplayPort plug drawn along +Z out of its socket: the steel
// shell in the socket (the connector's 16.1 × 4.76 mm, 8.9 mm deep), the
// moulded body with its latch button on top and the boot. The moulding is a
// typical cable's (20.5 × 9 × 22 mm and a 12 mm boot), not a measured one: the
// cable leaves the boot PLUG_REACH mm from the socket.
const PLUG_REACH = 34.4;
function dpPlugParts(T) {
  const shell = new T.ExtrudeGeometry(dpOutline(T, 16.1, 4.76, 1.35), {depth: 8.9, bevelEnabled: false, curveSegments: 2});
  shell.translate(0, 0, -8.9);
  const block = new T.ExtrudeGeometry(rounded(T, 19.3, 7.8, 2), {depth: 20.8, bevelEnabled: true, bevelSize: .6, bevelThickness: .6, bevelSegments: 2, curveSegments: 4});
  block.translate(0, 0, 1);
  const latch = new T.BoxGeometry(8, 1, 7); latch.translate(0, 4.9, 8);
  const boot = new T.CylinderGeometry(3.3, 4.3, 12, 16); boot.rotateX(Math.PI / 2); boot.translate(0, 0, 22.4 + 6);
  return {shell: [shell], body: [block, latch, boot]};
}
export function dpPlug(T, body, steel) {
  const plug = new T.Group(); plug.name = 'DisplayPort plug';
  const parts = dpPlugParts(T);
  plug.add(new T.Mesh(mergeGeometries(T, parts.shell.map(geometry => ({geometry}))), steel), new T.Mesh(mergeGeometries(T, parts.body.map(geometry => ({geometry}))), body));
  plug.traverse(o => {if (o.isMesh) o.castShadow = o.receiveShadow = true;});
  return plug;
}

// ---- small generated pictures ------------------------------------------------------
// Each is at most 16 × 16 texels, repeated across its part.
function dataTexture(T, w, h, texel, {srgb = false, clampV = false} = {}) {
  const data = new Uint8Array(w * h * 4);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) data.set(texel((x + .5) / w, (y + .5) / h), (y * w + x) * 4);
  const texture = new T.DataTexture(data, w, h, T.RGBAFormat);
  Object.assign(texture, {wrapS: T.RepeatWrapping, wrapT: clampV ? T.ClampToEdgeWrapping : T.RepeatWrapping, magFilter: T.LinearFilter,
    minFilter: T.LinearMipmapLinearFilter, generateMipmaps: true, needsUpdate: true});
  if (srgb) texture.colorSpace = T.SRGBColorSpace;
  return texture;
}
// The vents along the top: slots 2 mm wide, 3.85 mm apart, in groups 101 mm
// long with 18 mm between them (the top view), across the middle of the top's
// depth. The speaker slots under the bottom edge use the same picture, slanted.
const VENT = {pitch: 3.85, width: 2, length: 8.5, gaps: [58.5, 177.5, 296.5, 415.5], gap: 18, reach: 452};
const ventTexture = T => dataTexture(T, 16, 8, (u, v) => [255, Math.abs(u - .5) < VENT.width / VENT.pitch / 2 && Math.abs(v - .5) < .44 ? 255 : 0, 255, 255], {clampV: true});
// The light bar's guide, unlit: pale cells parted by dark ribs (about 3.5 mm apart, the reviews' photos).
const RIB = 3.5;
const ribTexture = T => dataTexture(T, 8, 4, u => u < .2 ? [52, 50, 56, 255] : [150, 148, 156, 255], {srgb: true});
// The port plates' perforation: 1.45 mm holes 2.9 mm apart, every other row
// offset (PC Gamer's photo from below, at the HDMI socket's 14 mm).
const HOLES = 4.1;
const holeTexture = T => dataTexture(T, 16, 16, (u, v) => {
  const near = (cu, cv) => Math.hypot(((u - cu + 1.5) % 1) - .5, ((v - cv + 1.5) % 1) - .5) < .177;
  return near(.25, .25) || near(.75, .75) ? [40, 42, 46, 255] : [255, 255, 255, 255];
}, {srgb: true});
// Where the perforation picture is plain (between its holes): the foot's print reads it there.
const PLAIN_UV = [.5, .02];

export function createCaseMonitor(T) {
  const root = new T.Group(); root.name = MONITOR_INFO.model;
  root.userData = {units: 'mm', dimensions: MONITOR_DIMENSIONS,
    accuracy: 'Traced from LG\'s renders and spec and reviews\' photos; the stand\'s height, tilt and swivel and its place on the pad are estimates'};
  root.position.fromArray(MONITOR_POSE.position); root.rotation.y = MONITOR_POSE.rotationY * Math.PI / 180;
  const material = (name, options) => {const m = new T.MeshStandardMaterial(options); m.name = name; return m;};
  const decal = (name, options, units) => material(name, {...options, polygonOffset: true, polygonOffsetFactor: units, polygonOffsetUnits: units});
  const m = {
    body: material('Satin dark plastic', {color: 0x2b2830, roughness: .48, metalness: .12}),
    // The black under the glass, and the black plastic edge round it.
    border: material('Glass border', {color: 0x0c0c0e, roughness: .22, metalness: 0}),
    bar: material('Light bar (off)', {color: 0xffffff, map: ribTexture(T), roughness: .35, metalness: 0}),
    // The foot's sandblasted steel, and the UG mark's metallic finish.
    foot: material('Dark metal', {color: 0x3a3741, roughness: .42, metalness: .55}),
    plate: material('Port plate', {color: 0xb4b9be, map: holeTexture(T), roughness: .45, metalness: .5}),
    steel: decal('Steel', {color: 0x9aa2a8, roughness: .35, metalness: .85}, -3),
    hole: decal('Opening', {color: 0x030304, roughness: 1, metalness: 0}, -2),
    blue: decal('USB 3 blue', {color: 0x1e5bd0, roughness: .5, metalness: 0}, -4),
  };
  const vents = material('Vents', {color: 0x040405, roughness: 1, metalness: 0, alphaMap: ventTexture(T), transparent: true, depthWrite: false,
    polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2});
  // The DisplayPort cable: black, about 6 mm.
  const cableMaterial = material('Black cable', {color: 0x111214, roughness: .62, metalness: 0});
  const batches = new Map(), put = (mat, geometry) => {if (!batches.has(mat)) batches.set(mat, []); batches.get(mat).push({geometry});};

  // ---- the glass: the picture, its black border and the black plastic edge, on one curve ----
  {
    const n = MONITOR_SCREEN.segments, pic = Array.from({length: n + 1}, (_, i) => -PIC_W / 2 + PIC_W * i / n);
    const inner = ARC - EDGE, outer = ARC;
    // The border's top and bottom share the picture's columns, so no edge splits.
    const across = [-inner, ...pic, inner], wide = [-outer, ...across, outer];
    put(m.border, curvePatch(T, across, [PIC_TOP, HEAD_TOP - EDGE]));
    put(m.border, curvePatch(T, across, [HEAD_BOTTOM + EDGE, PIC_BOTTOM]));
    for (const side of [-1, 1]) {
      const s = side < 0 ? [-inner, -PIC_W / 2] : [PIC_W / 2, inner];
      put(m.border, curvePatch(T, s, [PIC_BOTTOM, PIC_TOP]));
      const e = side < 0 ? [-outer, -inner] : [inner, outer];
      put(m.border, curvePatch(T, e, [HEAD_BOTTOM + EDGE, HEAD_TOP - EDGE]));
    }
    put(m.border, curvePatch(T, wide, [HEAD_TOP - EDGE, HEAD_TOP]));
    put(m.border, curvePatch(T, wide, [HEAD_BOTTOM, HEAD_BOTTOM + EDGE]));
  }
  // The picture: u along the curve from the owner's left, v up.
  const screen = (() => {
    const n = MONITOR_SCREEN.segments, s = Array.from({length: n + 1}, (_, i) => -PIC_W / 2 + PIC_W * i / n), y = [PIC_BOTTOM, PIC_TOP];
    const uv = y.map((_, j) => s.map((__, i) => [i / n, j]));
    const mesh = new T.Mesh(curvePatch(T, s, y, uv), material('Picture (placeholder)', {color: 0x020203, roughness: .12, metalness: 0}));
    mesh.name = 'Monitor · Picture'; mesh.receiveShadow = true;
    return mesh;
  })();

  // ---- the back: sections at fixed x from end to end, each from the top edge
  // at the glass over the top, down the back and along the bottom to the glass;
  // behind the port bay the back is left open (the bay's own walls close it) ----
  {
    const span = Math.asin(HALF / R), base = Array.from({length: 65}, (_, i) => R * Math.sin(-span + 2 * span * i / 64));
    base[0] = -HALF; base[64] = HALF;
    // Extra sections at the bay's sides, so its opening is cut close.
    const bayEdges = [OPEN_BOTTOM, (OPEN_BOTTOM + OPEN_TOP) / 2, OPEN_TOP].flatMap(a => [-a, a]);
    const xs = [...new Set([...base, ...bayEdges].map(v => +v.toFixed(3)))].sort((a, b) => a - b), nx = xs.length - 1;
    // Rows down the back, closer near the edges; the lip's and the seam's heights among them, so the bay is cut on them.
    const ny = 22, cosine = Array.from({length: ny - 1}, (_, k) => HEAD_BOTTOM + HEAD_HEIGHT * (1 - Math.cos(Math.PI * (k + 1) / ny)) / 2);
    const heights = [...new Set([...cosine, HEAD_BOTTOM + LIP, HEAD_BOTTOM + H.seam[1]].map(v => +v.toFixed(3)))].sort((a, b) => b - a);
    const section = x => {
      const zf = zFront(x), tTop = backDepth(x, HEAD_TOP), tBottom = backDepth(x, HEAD_BOTTOM), f = Math.min(3, tTop / 3);
      const points = [[HEAD_TOP, 0]];
      for (const k of [.5, 1]) points.push([HEAD_TOP, (tTop - f) * k]);
      for (let a = 1; a <= 3; a++) {const t = a / 4 * Math.PI / 2; points.push([HEAD_TOP - f + f * Math.cos(t), tTop - f + f * Math.sin(t)]);}
      for (const y of heights) points.push([y, backDepth(x, y)]);
      for (let a = 3; a >= 1; a--) {const t = a / 4 * Math.PI / 2; points.push([HEAD_BOTTOM + f - f * Math.cos(t), tBottom - f + f * Math.sin(t)]);}
      for (const k of [1, .5]) points.push([HEAD_BOTTOM, (tBottom - f) * k]);
      points.push([HEAD_BOTTOM, 0]);
      return points.map(([y, t]) => [x, y, zf - t]);
    };
    const rows = xs.map(section);
    // Rows run along x; flip so the outside faces out.
    const columns = rows[0].map((_, k) => rows.map(row => row[k]));
    // A quad of the back is left out when its middle is in the bay's opening, above the head's bottom.
    const inBay = (i, j) => {
      const q = [columns[i][j], columns[i][j + 1], columns[i + 1][j], columns[i + 1][j + 1]];
      const x = q.reduce((a, p) => a + p[0], 0) / 4, s = q.reduce((a, p) => a + p[1], 0) / 4 - HEAD_BOTTOM;
      return s > .3 && s < H.seam[1] && Math.abs(x) < openAt(Math.min(s, LIP));
    };
    put(m.body, grid(T, columns, {flip: true, skip: inBay}));
    // The end faces, flat, as fans from the middle of each section.
    for (const [row, side] of [[rows[0], -1], [rows[nx], 1]]) {
      const c = row.reduce((a, p) => [a[0] + p[0], a[1] + p[1], a[2] + p[2]], [0, 0, 0]).map(v => v / row.length);
      const positions = [...c, ...row.flat()], index = [];
      for (let k = 1; k < row.length; k++) index.push(...(side > 0 ? [0, k + 1, k] : [0, k, k + 1]));
      index.push(...(side > 0 ? [0, 1, row.length] : [0, row.length, 1]));
      const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(positions, 3)); g.setIndex(index); g.computeVertexNormals();
      put(m.body, g);
    }
  }

  // ---- the hexagon housing, the light bar's channel, the port bay and what is on them ----
  {
    const zf = zFront, face = x => zf(x) - HOUSING_T, skin = (x, y) => zf(x) - backDepth(x, y) + .4;
    // A point s mm above the head's bottom and t mm forward of the face, at x.
    const at = (x, s, t) => [x, HEAD_BOTTOM + s, face(x) + t];
    // Columns across the face; at the opening's edges the face's lower edge steps, so those columns are doubled.
    const base = Array.from({length: 65}, (_, i) => -H.wide[0] + 2 * H.wide[0] * i / 64);
    const marks = [-H.seam[0], H.seam[0], -H.top[0], H.top[0], 0];
    const xs = [...new Set([...base, ...marks].map(v => +v.toFixed(3)))].sort((a, b) => a - b).filter(x => Math.abs(Math.abs(x) - OPEN_TOP) > .5);
    const columns = [];
    for (const x of xs) {
      if (x > -OPEN_TOP && columns.length && columns.at(-1).x < -OPEN_TOP) columns.push({x: -OPEN_TOP, low: H.seam[1]}, {x: -OPEN_TOP, low: LIP});
      if (x > OPEN_TOP && columns.at(-1).x < OPEN_TOP) columns.push({x: OPEN_TOP, low: LIP}, {x: OPEN_TOP, low: H.seam[1]});
      columns.push({x, low: housingLow(x)});
    }
    columns.forEach(c => {c.high = housingHigh(c.x);});
    const nr = 10, positions = [], index = [];
    columns.forEach(({x, low, high}) => {for (let r = 0; r <= nr; r++) positions.push(x, HEAD_BOTTOM + low + (high - low) * r / nr, face(x));});
    for (let j = 0; j < columns.length - 1; j++) {
      if (columns[j + 1].x - columns[j].x < 1e-6) continue;
      for (let r = 0; r < nr; r++) {const a = j * (nr + 1) + r, b = a + nr + 1; index.push(a, a + 1, b + 1, a, b + 1, b);}
    }
    const back = new T.BufferGeometry(); back.setAttribute('position', new T.Float32BufferAttribute(positions, 3)); back.setIndex(index); back.computeVertexNormals();
    put(m.body, back);
    // The lower part's side walls on the face, from the seam down beside the opening.
    for (const side of [-1, 1]) {
      const p = [[OPEN_TOP, LIP], [OPEN_TOP, H.seam[1]], [H.seam[0], H.seam[1]], [H.bottom, 0], [OPEN_BOTTOM, 0]].map(([a, s]) => at(side * a, s, 0));
      put(m.body, polygon(T, p, [0, 0, -1]));
    }

    // The light bar's channel: the face's edge from the seam on the right, over the top, to the seam on the left.
    const right = xs.filter(x => x >= H.seam[0] && x <= H.wide[0]).map(x => [x, housingLow(x)]);
    const top = xs.filter(x => Math.abs(x) <= H.wide[0]).reverse().map(x => [x, housingHigh(x)]);
    const left = xs.filter(x => x <= -H.seam[0] && x >= -H.wide[0]).map(x => [x, housingLow(x)]);
    const chain = [...right, ...top.slice(1), ...left.slice(1)];
    const inner = [], outer = [], ribs = [];
    let run = 0;
    chain.forEach(([x, y], i) => {
      const [ax, ay] = chain[Math.max(0, i - 1)], [bx, by] = chain[Math.min(chain.length - 1, i + 1)];
      let nx = by - ay, ny = -(bx - ax); const l = Math.hypot(nx, ny) || 1; nx /= l; ny /= l;
      // Outward: away from the face's middle.
      if (nx * x + ny * (y - 200) < 0) {nx = -nx; ny = -ny;}
      const w = H.bevel + (H.topBevel - H.bevel) * Math.abs(ny), ox = x + nx * w, oy = y + ny * w;
      if (i) run += Math.hypot(x - chain[i - 1][0], y - chain[i - 1][1]);
      inner.push([x, HEAD_BOTTOM + y, face(x)]); outer.push([ox, HEAD_BOTTOM + oy, skin(ox, HEAD_BOTTOM + oy)]); ribs.push(run / RIB);
    });
    put(m.bar, grid(T, [inner, outer], {flip: true, uv: [ribs.map(u => [u, 0]), ribs.map(u => [u, 1])]}));
    // The lower part's outer sides, below the channel: walls from the face into the back.
    for (const side of [-1, 1]) {
      const wall = Array.from({length: 9}, (_, k) => H.bottom + (H.seam[0] - H.bottom) * k / 8).map(a => [side * a, (a - H.bottom) * H.seam[1] / (H.seam[0] - H.bottom)]);
      if (side < 0) wall.reverse();
      put(m.body, grid(T, [wall.map(([x, y]) => [x, HEAD_BOTTOM + y, face(x)]), wall.map(([x, y]) => [x, HEAD_BOTTOM + y, skin(x, HEAD_BOTTOM + y)])], {flip: side > 0}));
    }
    // The seam where the channel ends, just proud of the face.
    put(m.hole, (() => {
      const xs2 = Array.from({length: 33}, (_, i) => -H.seam[0] + 2 * H.seam[0] * i / 32);
      return grid(T, [xs2.map(x => [x, HEAD_BOTTOM + H.seam[1] - .35, face(x) - .05]), xs2.map(x => [x, HEAD_BOTTOM + H.seam[1] + .35, face(x) - .05])]);
    })());
    // Under the side walls: from the back's lower edge to the face.
    {
      const span = (x0, x1, n) => Array.from({length: n + 1}, (_, i) => x0 + (x1 - x0) * i / n);
      for (const xs3 of [span(-H.bottom, -OPEN_BOTTOM, 2), span(OPEN_BOTTOM, H.bottom, 2)])
        put(m.body, grid(T, [xs3.map(x => [x, HEAD_BOTTOM, skin(x, HEAD_BOTTOM) - .4]), xs3.map(x => [x, HEAD_BOTTOM, face(x)])]));
    }
    // The bay: the ledge behind the lip, the plates, the label wall and its two sides.
    {
      const n = 32, across = (s, k) => Array.from({length: n + 1}, (_, i) => -openAt(s) + 2 * openAt(s) * i / n);
      const row = (s, t) => across(s).map(x => at(x, s, typeof t === 'function' ? t(x) : t));
      put(m.body, grid(T, [row(LIP, 0), row(LIP, BAY.ledge)], {flip: true}));
      const plateTop = row(LIP, BAY.ledge), plateLow = row(...PLATE_LOW);
      put(m.plate, grid(T, [plateTop, plateLow], {flip: true,
        uv: [plateTop.map(p => [p[0] / HOLES, 0]), plateLow.map(p => [p[0] / HOLES, BAY.plate / HOLES])]}));
      put(m.body, grid(T, [plateLow, row(0, wallFoot)], {flip: true}));
      for (const side of [-1, 1]) {
        const p = [[LIP, 0], [LIP, BAY.ledge], PLATE_LOW, [0, wallFoot(side * OPEN_BOTTOM)], [0, 0]].map(([s, t]) => at(side * openAt(s), s, t));
        put(m.body, polygon(T, p, [-side, 0, 0]));
      }
      // The rib between the two plates, standing 1 mm off them.
      const rib = new T.BoxGeometry(BAY.rib, BAY.plate, 1);
      put(m.body, onFace(T, rib, at(0, ...onPlate(BAY.plate / 2)).map((v, i) => v + OUT[i] * .5), OUT, PLATE_UP));
    }
    // The ports on the plates (along their middle, facing back and down).
    const port = x => {const p = at(x, ...PORT_ROW); return p.map((v, i) => v + OUT[i] * .05);};
    const frame = (w, h, r, hole) => {const s = rounded(T, w, h, r); s.holes.push(hole); return s;};
    const shapeOn = (shape, x, dy = 0, segments = 4) => {
      const c = port(x); c[1] += dy * PLATE_UP[1]; c[2] += dy * PLATE_UP[2];
      return onFace(T, new T.ShapeGeometry(shape, segments), c, OUT, PLATE_UP);
    };
    for (const x of [PORTS.hdmi1, PORTS.hdmi2]) {
      put(m.steel, shapeOn(frame(15.2, 6, .8, rounded(T, 14, 4.5, .6)), x));
      put(m.hole, shapeOn(rounded(T, 14, 4.5, .6), x));
    }
    put(m.steel, shapeOn(frame(18.4, 6.4, .8, dpOutline(T, 16.1, 4.76, 1.35)), PORTS.dp));
    put(m.steel, shapeOn(frame(9.2, 3.4, 1.7, stadium(T, 8.34, 2.56)), PORTS.usbc));
    put(m.hole, shapeOn(stadium(T, 8.34, 2.56), PORTS.usbc));
    for (const dy of [-3.6, 3.6]) {
      put(m.steel, shapeOn(frame(13.8, 6.4, .9, rounded(T, 12.4, 5, .5)), PORTS.usba, dy));
      put(m.hole, shapeOn(rounded(T, 12.4, 5, .5), PORTS.usba, dy));
      put(m.blue, shapeOn(rounded(T, 10.8, 1.8, .2), PORTS.usba, dy + 1));
    }
    for (const [x, r0, r1] of [[PORTS.phone, 3.1, 4.2], [PORTS.dc, 4.4, 6]]) {
      put(m.steel, onFace(T, new T.RingGeometry(r0, r1, 24), port(x), OUT, PLATE_UP));
      put(m.hole, onFace(T, new T.CircleGeometry(r0, 24), port(x), OUT, PLATE_UP));
    }
    // The joystick low on the label wall, in its hexagon bezel, pointing back.
    {
      const s = 9, t = wallFoot(0) + (PLATE_LOW[1] - wallFoot(0)) * s / PLATE_LOW[0], c = at(0, s, t);
      const lean = Math.atan2(wallFoot(0) - PLATE_LOW[1], PLATE_LOW[0]), n = [0, -Math.sin(lean), -Math.cos(lean)], up = [0, Math.cos(lean), -Math.sin(lean)];
      const bezel = new T.CylinderGeometry(7.5, 7.5, 1.2, 6); bezel.rotateX(Math.PI / 2); bezel.translate(0, 0, .6);
      const nub = new T.CylinderGeometry(3.6, 4, 4.5, 16); nub.rotateX(Math.PI / 2); nub.translate(0, 0, 2.25);
      for (const g of [bezel, nub]) put(m.body, onFace(T, g, c, n, up));
    }
    // The UG mark on the face, raised and following its curve; seen from behind, so drawn mirrored.
    {
      const {raised, middle} = MONITOR_MARKS.logo;
      const g = new T.ExtrudeGeometry(markShapes(T, UG_MARK), {depth: raised, bevelEnabled: false, curveSegments: 1});
      const p = g.attributes.position;
      for (let i = 0; i < p.count; i++) {const x = -p.getX(i); p.setXYZ(i, x, HEAD_BOTTOM + middle + p.getY(i), face(x) - p.getZ(i));}
      g.computeVertexNormals(); put(m.foot, g);
    }
    // The VESA plate round the hinge block, a little proud, and the stand's release knob under it.
    {
      const {width, height, middle, radius, raised} = MONITOR_MARKS.vesa;
      const g = new T.ExtrudeGeometry(rounded(T, width, height, radius), {depth: raised, bevelEnabled: false, curveSegments: 6});
      const p = g.attributes.position;
      for (let i = 0; i < p.count; i++) {const x = -p.getX(i); p.setXYZ(i, x, HEAD_BOTTOM + middle + p.getY(i), face(x) - p.getZ(i));}
      g.computeVertexNormals(); put(m.body, g);
      const ring = rounded(T, width + 1.6, height + 1.6, radius + .8); ring.holes.push(rounded(T, width, height, radius));
      const gap = new T.ShapeGeometry(ring, 6), q = gap.attributes.position;
      for (let i = 0; i < q.count; i++) {const x = -q.getX(i); q.setXYZ(i, x, HEAD_BOTTOM + middle + q.getY(i), face(x) - .03);}
      gap.computeVertexNormals(); put(m.hole, gap);
      const k = MONITOR_MARKS.knob, knob = new T.CylinderGeometry(k.diameter / 2, k.diameter / 2, k.raised, 20);
      knob.rotateX(Math.PI / 2); knob.translate(0, HEAD_BOTTOM + k.height, face(0) - k.raised / 2 + .2); put(m.body, knob);
    }
    // The vents along the top, in their groups.
    const edges = [-VENT.reach, ...[...VENT.gaps].reverse().flatMap(g => [-g - VENT.gap / 2, -g + VENT.gap / 2]),
      ...VENT.gaps.flatMap(g => [g - VENT.gap / 2, g + VENT.gap / 2]), VENT.reach];
    for (let k = 0; k < edges.length; k += 2) {
      const [x0, x1] = [edges[k], edges[k + 1]], n = Math.max(2, Math.ceil((x1 - x0) / 12));
      const xs5 = Array.from({length: n + 1}, (_, i) => x0 + (x1 - x0) * i / n);
      const rows = [0, 1].map(v => xs5.map(x => {
        const t = backDepth(x, HEAD_TOP), length = Math.min(VENT.length, .62 * t), z = zf(x) - .45 * t + (v - .5) * length;
        return [x, HEAD_TOP + .02, z];
      }));
      const uv = [0, 1].map(v => xs5.map(x => [(x - x0) / VENT.pitch, v]));
      put(vents, grid(T, rows, {uv}));
    }
    // Under the bottom edge: the two speakers' slanted slots, from beside the
    // bay to 357 mm out (LG's front and close-up views); the Kensington slot at
    // the owner's right of the bay; the [Dual-Mode] button by the front edge.
    for (const side of [-1, 1]) {
      const n = 24, xs6 = Array.from({length: n + 1}, (_, i) => side * (150 + 207 * i / n));
      const band = x => [4, Math.max(8, Math.min(14, backDepth(x, HEAD_BOTTOM) - 3.5))];
      const rows = [0, 1].map(v => xs6.map(x => [x, HEAD_BOTTOM - .02, zf(x) - band(x)[v]]));
      // Slanted 45°: the picture's slots run along v, sheared across u by the depth.
      const uv = [0, 1].map(v => xs6.map(x => [(x + side * band(x)[v]) / VENT.pitch, v]));
      put(vents, grid(T, rows, {uv, flip: side < 0}));
    }
    {
      const slot = new T.PlaneGeometry(7, 3); slot.rotateX(Math.PI / 2); slot.translate(143, HEAD_BOTTOM - .03, zf(143) - 17); put(m.hole, slot);
      const boss = new T.ExtrudeGeometry(rounded(T, 16, 7, 2.5), {depth: .6, bevelEnabled: false, curveSegments: 3});
      const button = new T.ExtrudeGeometry(stadium(T, 10, 3.6), {depth: 1.2, bevelEnabled: false, curveSegments: 4});
      for (const g of [boss, button]) {g.rotateX(Math.PI / 2); g.translate(35, HEAD_BOTTOM, zf(35) - 7.5); put(m.body, g);}
    }
  }

  // ---- the stand ----
  {
    const {hinge, arm, slider, column, hole} = STAND, lower = y => y - LOWERED;
    // A profile in the y–z plane [z, y], drawn across x over `width`.
    const across = (points, width) => {
      const shape = new T.Shape(points.map(([z, y]) => new T.Vector2(-z, y)));
      const g = new T.ExtrudeGeometry(shape, {depth: width, bevelEnabled: false, curveSegments: 12});
      return g.applyMatrix4(new T.Matrix4().makeBasis(new T.Vector3(0, 0, -1), new T.Vector3(0, 1, 0), new T.Vector3(1, 0, 0)).setPosition(-width / 2, 0, 0));
    };
    put(m.body, across([[hinge.near, lower(hinge.nearY[0])], [hinge.far, lower(hinge.farY[0])], [hinge.far, lower(hinge.farY[1])], [hinge.near, lower(hinge.nearY[1])]], hinge.width));
    {
      const r = (arm.y[1] - arm.y[0]) / 2, cy = lower(arm.y[0]) + r, points = [];
      for (let k = 0; k <= 12; k++) {const a = -Math.PI / 2 + Math.PI * k / 12; points.push([arm.round + r * Math.cos(a), cy - r * Math.sin(a)]);}
      points.push([arm.back, cy - r], [arm.back, cy + r]);
      put(m.body, across(points, arm.width));
    }
    for (const part of [slider, STAND.tab]) {
      const g = new T.BoxGeometry(part.width, part.y[1] - part.y[0], part.front - part.back);
      g.translate(0, lower((part.y[0] + part.y[1]) / 2), (part.front + part.back) / 2); put(m.body, g);
    }
    // The column: its front outline (with the hole and its rounded corners, the
    // front and back views) drawn back through its depth, then its back bent to
    // the curve the top view shows and its top sloped toward the front.
    {
      const b = column.corner, half = column.width / 2 - b, y0 = FOOT.thickness - 1 + b, y1 = column.top[1] - b;
      const r = column.round - b, rf = column.foot - b, sides = [y0 + rf, 12, 20, 32, 48, 66, 84, 120, 200, 300, 400, y1 - r];
      const arc = (cx, cy, rr, a0, a1) => Array.from({length: 7}, (_, k) => {const a = a0 + (a1 - a0) * k / 6; return new T.Vector2(cx + rr * Math.cos(a), cy + rr * Math.sin(a));});
      // Points between the ends of a straight run (it bends with the back, so it needs them).
      const between = (x0, x1, n) => Array.from({length: n - 1}, (_, k) => x0 + (x1 - x0) * (k + 1) / n);
      const outline = [
        ...arc(half - rf, y0 + rf, rf, -Math.PI / 2, 0).slice(0, -1),
        ...sides.map(y => new T.Vector2(half, y)),
        ...arc(half - r, y1 - r, r, 0, Math.PI / 2).slice(1),
        ...between(half - r, -half + r, 16).map(x => new T.Vector2(x, y1)),
        ...arc(-half + r, y1 - r, r, Math.PI / 2, Math.PI).slice(0, -1),
        ...[...sides].reverse().map(y => new T.Vector2(-half, y)),
        ...arc(-half + rf, y0 + rf, rf, Math.PI, Math.PI * 1.5).slice(1),
        ...between(-half + rf, half - rf, 16).map(x => new T.Vector2(x, y0)),
      ];
      const shape = new T.Shape(outline);
      // The hole, a stadium, clockwise.
      const hw = hole.width / 2 + b, hr = hole.height / 2 + b, hc = hw - hr, holePoints = [];
      for (const x of [-hc, ...between(-hc, hc, 8), hc]) holePoints.push([x, -hr]);
      for (let k = 1; k < 10; k++) {const a = -Math.PI / 2 + Math.PI * k / 10; holePoints.push([hc + hr * Math.cos(a), hr * Math.sin(a)]);}
      for (const x of [hc, ...between(hc, -hc, 8), -hc]) holePoints.push([x, hr]);
      for (let k = 1; k < 10; k++) {const a = Math.PI / 2 + Math.PI * k / 10; holePoints.push([-hc + hr * Math.cos(a), hr * Math.sin(a)]);}
      shape.holes.push(new T.Path(holePoints.reverse().map(([x, y]) => new T.Vector2(x, y + hole.y))));
      const depth = column.front - column.back - 2 * b;
      const g = subdivided(T, new T.ExtrudeGeometry(shape, {depth, bevelEnabled: true, bevelSize: b, bevelThickness: b, bevelSegments: 2, curveSegments: 10}),
        // The back's face (its cap, at z = -b), so it can bend.
        (a, b2, c) => Math.max(a[2], b2[2], c[2]) < .01 - b, 2);
      g.translate(0, 0, column.back + b);
      const p = g.attributes.position, full = column.front - column.back, rise = column.top[1] - column.top[0], backFace = [];
      for (let i = 0; i < p.count; i++) {
        const x = p.getX(i), y = p.getY(i);
        if (p.getZ(i) < column.back + .01) backFace.push(i);
        // The back's curve: the middle keeps its depth, the sides stand `bulge` mm further forward.
        const z = column.front - (column.front - p.getZ(i)) * (full - columnSag(x)) / full;
        p.setZ(i, z);
        // The top falls toward the front and a little toward the sides.
        if (y > 430) p.setY(i, y - rise * Math.min(1, Math.max(0, (z - column.back) / full)) - column.arch * (x / 54) ** 2);
      }
      g.computeVertexNormals();
      // The back is one smooth curve: its normals from the curve, not from its many small facets.
      const normal = g.attributes.normal;
      for (const i of backFace) {const x = p.getX(i), k = x / Math.sqrt(COLUMN_R * COLUMN_R - x * x), l = Math.hypot(k, 1); normal.setXYZ(i, k / l, 0, -1 / l);}
      put(m.body, g);
      // The back sweeps out over the last 84 mm into the foot: a fillet behind it, on the back's curve.
      const [flareHeight, flare] = column.flare, sweep = [];
      for (let k = 0; k <= 10; k++) {const y = flareHeight * (1 - k / 10); sweep.push([column.back - flare * (1 - y / flareHeight) ** 2, Math.max(FOOT.thickness - 1, y)]);}
      sweep.push([column.back + 1, FOOT.thickness - 1], [column.back + 1, flareHeight]);
      const fillet = across(sweep, column.width - 2 * column.foot), q = fillet.attributes.position;
      for (let i = 0; i < q.count; i++) q.setZ(i, q.getZ(i) + columnSag(q.getX(i)));
      fillet.computeVertexNormals(); put(m.body, fillet);
    }
    // UltraGear in dots down the column's back, as seen from behind: the line
    // reads downward, the letters' tops toward the owner's left.
    {
      // Each dot a small square facing back, all in one geometry.
      const h = MONITOR_MARKS.column.dot / 2, positions = [];
      for (const [x, y] of columnDots()) {
        const z = column.back + columnSag(x) - .06;
        positions.push(x + h, y - h, z, x - h, y - h, z, x - h, y + h, z, x + h, y - h, z, x - h, y + h, z, x + h, y + h, z);
      }
      const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(positions, 3)); put(m.hole, g);
    }
    // LG's logo on the column's top, the letters' tops toward the back.
    {
      const zMid = (column.front + column.back) / 2, rise = column.top[1] - column.top[0];
      const g = new T.ShapeGeometry(markShapes(T, LG_LOGO, (x, y) => [x * MONITOR_MARKS.top.width / 17, y * MONITOR_MARKS.top.width / 17]), 2);
      g.rotateX(-Math.PI / 2);
      const p = g.attributes.position;
      for (let i = 0; i < p.count; i++) {
        const z = zMid + p.getZ(i);
        const x = p.getX(i);
        p.setXYZ(i, x, column.top[1] - rise * (z - column.back) / (column.front - column.back) - column.arch * (x / 54) ** 2 + .06, z);
      }
      g.computeVertexNormals(); put(m.hole, g);
    }
    // The metal plate, with UltraGear printed on its front right.
    {
      const outline = roundedPolygon(FOOT_OUTLINE.map(([x, u, r]) => [x, -(FOOT.back + u), r]));
      const e = .6, g = new T.ExtrudeGeometry(new T.Shape(outline.map(([x, y]) => new T.Vector2(x, y))),
        {depth: FOOT.thickness - 2 * e, bevelEnabled: true, bevelSize: e, bevelOffset: -e, bevelThickness: e, bevelSegments: 2});
      g.rotateX(-Math.PI / 2); g.translate(0, e, 0);
      put(m.foot, g);
      const {length, left, fromFront} = MONITOR_MARKS.foot, cap = length / ULTRAGEAR_LENGTH;
      const print = new T.ShapeGeometry(markShapes(T, ULTRAGEAR, (x, y) => [x * cap, y * cap]), 2);
      print.rotateX(-Math.PI / 2); print.translate(left, FOOT.thickness + .2, FOOT.back + 248 - fromFront);
      const uv = print.attributes.uv; for (let i = 0; i < uv.count; i++) uv.setXY(i, ...PLAIN_UV);
      put(m.plate, print);
    }
  }

  // ---- the plug in the DisplayPort input, always seated ----
  {
    const parts = dpPlugParts(T), place = new T.Matrix4().compose(new T.Vector3(...DP_AT),
      new T.Quaternion().setFromUnitVectors(new T.Vector3(0, 0, 1), new T.Vector3(...OUT)), new T.Vector3(1, 1, 1));
    for (const g of parts.shell) put(m.steel, g.applyMatrix4(place));
    for (const g of parts.body) put(cableMaterial, g.applyMatrix4(place));
  }

  for (const [mat, parts] of batches) {
    const mesh = new T.Mesh(mergeGeometries(T, parts), mat);
    mesh.name = `Monitor · ${mat.name}`; mesh.receiveShadow = true;
    mesh.castShadow = mat === m.body || mat === m.foot;
    root.add(mesh);
  }
  root.add(screen);

  const cable = new T.Group(); cable.name = 'Monitor cable';
  const inputs = Object.freeze({dp: Object.freeze({position: DP_AT, outward: OUT})});
  return {root, cable, cableMaterial, steel: m.steel, screen, inputs};
}

// Where its picture is, for whoever asks where the screens stand (case-lights.js,
// screenPlaces): {of: the picture's mesh, grid: rows of points in that mesh's own frame,
// from the picture's top row to its bottom row, each from the owner's left to their right,
// a point at each step of the curve the picture is drawn on; pixels: the real screen's}.
// Only read: nothing of the drawing changes.
export function monitorScreenGrid(view) {
  const n = MONITOR_SCREEN.segments, s = Array.from({length: n + 1}, (_, i) => -PIC_W / 2 + PIC_W * i / n);
  return {of: view.screen, round: false, pixels: [...MONITOR_SCREEN.pixels],
    grid: [PIC_TOP, PIC_BOTTOM].map(y => s.map(ss => {const [x, z] = onCurve(ss); return [x, y, z];}))};
}

// ---- the cable ----------------------------------------------------------------------------
// The DisplayPort cable from the plug in the monitor to a plug in `socket`
// (its opening's centre and outward direction, case mm), or with no known
// socket along the desk and under the case. Out of the plug it runs back
// through the stand's cable hole, drops behind the foot to the desk, runs
// along the desk behind the pad and round its right end (clear of the pad's
// and the mouse's own cables), then to the case. The route is an estimate:
// not seen on a real desk. Rebuilt only when the socket changes.
const CABLE = 3;
export function setMonitorCable(T, view, socket) {
  const key = socket ? JSON.stringify([socket.position, socket.outward]) : 'floor';
  if (view.cable.userData.key === key) return;
  view.cable.userData.key = key;
  for (const child of [...view.cable.children]) {child.traverse(o => {if (o.isMesh) o.geometry.dispose();}); view.cable.remove(child);}
  view.root.updateMatrixWorld(true);
  const toWorld = p => view.root.localToWorld(new T.Vector3(...p)), toLocal = v => view.root.worldToLocal(v.clone());
  const desk = -PAD_DIMENSIONS.height + CABLE + .15, V = (...p) => new T.Vector3(...p);
  const {dp} = view.inputs, out = V(...dp.outward), tail = V(...dp.position).addScaledVector(out, PLUG_REACH);
  const hole = STAND.hole, column = STAND.column, footBack = FOOT.back;
  // Back out of the plug, through the hole, down behind the foot, along the desk behind the pad and round its right end.
  const start = [tail, tail.clone().addScaledVector(out, 8), V(6, hole.y - 1, column.front + 15), V(1, hole.y - 1, (column.front + column.back) / 2),
    V(0, hole.y - 4, column.back - 10), V(4, 70, footBack - 16), V(10, desk, footBack - 33),
    V(250, desk, footBack - 56), V(480, desk, footBack - 100), V(700, desk, footBack - 106), V(750, desk, footBack - 5), V(765, desk, 0), V(790, desk, 220)];
  let points;
  if (!socket) {
    // Along the desk to the case's rear and under it, between its legs.
    points = [...start, toLocal(V(-480, desk + PAD_DIMENSIONS.height, -10)), toLocal(V(-330, desk + PAD_DIMENSIONS.height, -40)),
      toLocal(V(-200, desk + PAD_DIMENSIONS.height, -50)), toLocal(V(-120, desk + PAD_DIMENSIONS.height, -60))];
  } else {
    view.cable.add(seat(T, dpPlug(T, view.cableMaterial, view.steel), socket.position, socket.outward));
    // Out of the socket's plug level for a little, then hanging down to the desk.
    const o = V(...socket.outward).normalize(), end = V(...socket.position).addScaledVector(o, PLUG_REACH), h = end.y;
    const hang = [end, end.clone().addScaledVector(o, 12), end.clone().addScaledVector(o, 34).setY(h * .72), end.clone().addScaledVector(o, 58).setY(h * .3),
      end.clone().addScaledVector(o, 86).setY(CABLE + .15)].map(toLocal);
    const land = hang.at(-1), last = start.at(-1);
    points = [...start, last.clone().lerp(land, .5).setY(desk), land.clone().lerp(last, .2).setY(desk), ...hang.reverse()];
  }
  // It lies on the desk, on the pad where it crosses it and on the foot where
  // it crosses that, never through any of them.
  const floor = p => {
    const w = toWorld([p.x, p.y, p.z]);
    let y = -PAD_DIMENSIONS.height;
    if (onPad(w.x, w.z, CABLE)) y = 0;
    if (onFoot(p.x, p.z, CABLE)) y = FOOT.thickness;
    return y + CABLE + .15;
  };
  const local = new T.CatmullRomCurve3(points, false, 'centripetal').getPoints(260).map(p => p.setY(Math.max(floor(p), p.y)));
  const path = new T.CatmullRomCurve3(local.map(p => toWorld([p.x, p.y, p.z])));
  const tube = new T.Mesh(new T.TubeGeometry(path, 260, CABLE, 8), view.cableMaterial);
  tube.name = 'Cable'; tube.castShadow = tube.receiveShadow = true; view.cable.add(tube);
}
// Whether a point (the monitor's own x, z) lies over the foot, grown by `margin`.
const FOOT_POLY = roundedPolygon(FOOT_OUTLINE.map(([x, u, r]) => [x, FOOT.back + u, r]), 3);
function onFoot(x, z, margin = 0) {
  let inside = false, best = Infinity;
  for (let i = 0, j = FOOT_POLY.length - 1; i < FOOT_POLY.length; j = i++) {
    const [xi, zi] = FOOT_POLY[i], [xj, zj] = FOOT_POLY[j];
    if ((zi > z) !== (zj > z) && x < (xj - xi) * (z - zi) / (zj - zi) + xi) inside = !inside;
    const dx = xj - xi, dz = zj - zi, t = Math.max(0, Math.min(1, ((x - xi) * dx + (z - zi) * dz) / (dx * dx + dz * dz || 1)));
    best = Math.min(best, Math.hypot(x - xi - t * dx, z - zi - t * dz));
  }
  return inside || best <= margin;
}
export { onFoot as onMonitorFoot };
