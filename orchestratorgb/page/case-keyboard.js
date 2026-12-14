/**
 * A Corsair GALLEON 100 SD keyboard, with the Stream Deck built into
 * its right end, on the mouse pad in front of the monitor. Units: millimetres.
 * Its own frame (root's local frame): +X the owner's right, +Y up, +Z toward
 * the owner; x = 0 is the middle of its width, y = 0 the surface it lies on,
 * z = 0 the middle of its depth.
 *
 * Sources:
 * - Corsair's own top view (the product gallery's first picture, 2,560 px with
 *   a clear background), measured by script at the official width of 448 mm
 *   (4.953 px/mm; the screen strip it shows comes out as the 5-inch panel it is,
 *   so the scale holds to about half a percent). Everything in plan is from it:
 *   the outline and its corners, the bevel round the top and how it narrows
 *   round the dials, the nine wells the keys stand in, every key's place (the F
 *   row is a quarter key above the number row with three equal gaps, the
 *   navigation keys 0.37 of a key right of the main block, the pitch 19.2 mm:
 *   NOT the standard layout the lights' own map assumes), the bar's slot, the
 *   deck's glass, its screen, its twelve keys and its two dials. Also: the
 *   caps' tops (11.8 mm across, from 5.9 mm in front of a
 *   key's middle to 8.75 behind it); every legend, measured to the picture's
 *   pixel (0.2 mm): what it says, its size, its place and its letters' shapes,
 *   and each laid back over the picture at its scale (their ink and the
 *   picture's overlap by 0.88 on average, intersection over union); the FN
 *   marks' widths and places on the caps'
 *   fronts; the bar's print, traced as outlines (its left half; the right one
 *   is its mirror, as on the picture to 0.1 mm), and the CORSAIR letters'
 *   places and sizes.
 * - Corsair's online manual: what the FN shortcuts are ("printed icons"), and
 *   its picture of the keyboard for the marks' shapes; Tom's Hardware's and
 *   TechRadar's photos of the real caps for the legends' and marks' shapes and
 *   for which of them light (the tops do, the fronts' marks do not).
 * - Corsair's manual and specifications: 448 x 159 x 42 mm, aluminium top case,
 *   plastic bottom case, shine-through keycaps, one 5-inch 720 x 1280 screen
 *   behind the deck's keys and its strip.
 * - Heights are the weak part; no side drawing exists. The case is 17.8 mm at
 *   its front and 21.8 mm at its thickest without caps (Tom's Hardware's ruler);
 *   cap heights are a Cherry-like profile by row; the dials are drawn 20 mm
 *   over the glass, between the about 17 of review photos and the 21 that
 *   Corsair's 42 mm overall would need. Those, the wells' depth and the
 *   bevel's drop are estimates.
 * Estimates: the FN marks' heights on the fronts (from their widths, the
 * picture's foreshortening and the photos), the letters' stroke ends. Not
 * drawn: the feet, the small //GALLEON print on the left bevel. The sockets
 * in the back and the cable are at the end of this file. The palm rest Corsair
 * puts in the box is drawn by case-palm-rest.js in this
 * keyboard's own frame; the page adds it to this root, against the front edge.
 *
 * What it shows is the stream's lights and nothing else: the 87 keys and the
 * seven blocks of the top bar (light `keyboard`), the deck's twelve key colours
 * (`deck-keys`) and its two dial rings (`deck-rings`). A deck key shows the
 * picture the app itself drew for it, when the page hands one over (`faces`: a
 * small still of the app's own drawing, never anything read back from the
 * deck), and otherwise the colour the stream carries for it; the screen's strip
 * likewise shows the app's own picture of it (`strip`) or stays dark. It never
 * shows which keys are pressed, nor the lock lights: the app cannot see typing
 * and must not (docs/HARDWARE.md), and neither may this page, from any source.
 *
 * The deck's keys are clear, soft caps over the screen: raised, domed cushions
 * (seen by eye on a real one).
 *
 * A key's light is seen twice, as on the real thing: through its legend, and on
 * the sides of its cap, where the LED under it (on the owner's side of the
 * switch) lights the well, strongest on the cap's front. The FN marks on the
 * caps' fronts are white print the light does not come through.
 *
 * No DOM here (the tests build it headless). The legends and the FN marks are
 * printed by the page from the shapes made here (no font: Corsair's lettering
 * is drawn as lines and shapes): createCaseKeyboard takes a `print` function
 * for KEYBOARD_PRINT, and the page's own textures for the deck's key pictures
 * (KEYBOARD_FACES) and its screen (KEYBOARD_STRIP).
 */
import { kneeScale } from './case-fans.js';
import { PAD_DIMENSIONS, PAD_POSE, padToCase, caseToPad, onPad } from './case-mousepad.js';
import { usbCPlug, seat } from './case-antenna.js';
import { BUILD } from './case-build.js';

// Corsair's figures: 448 x 159 x 42 mm, the 42 with the dials.
export const KEYBOARD_DIMENSIONS = Object.freeze({width: 448, depth: 159, height: 42});
// Its own USB hub, straight in the root port; the keyboard (2b0c) and the deck
// (2b18) are behind it.
export const KEYBOARD_USB = Object.freeze({vendor: '1b1c', product: '2b19'});

// ---- where it lies --------------------------------------------------------------------
// Its middle is on the pad's centre line (the monitor's), square to the pad.
// How far forward is this PC's own, said in its build (orchestratorgb/pc/build.py,
// `distances`): its front edge FRONT_GAP in from the pad's front edge. With the
// palm rest on its front (case-palm-rest.js), 94 is the least that lays the
// rest wholly on the cloth, inside the stitched rim.
const FRONT_GAP = BUILD.distances.keyboard;
const POSE_LOCAL = [0, PAD_DIMENSIONS.height, PAD_DIMENSIONS.depth / 2 - FRONT_GAP - KEYBOARD_DIMENSIONS.depth / 2];
export const KEYBOARD_POSE = Object.freeze({position: Object.freeze(padToCase(POSE_LOCAL)), rotationY: PAD_POSE.rotationY});

export const KEYBOARD_INFO = Object.freeze({
  model: 'Corsair GALLEON 100 SD',
  kind: 'Keyboard with a Stream Deck · Corsair',
  about: 'A mechanical keyboard with an Elgato Stream Deck built into its right end in place of a number pad: twelve picture keys, two dials and a screen. Every key, and the light bar along its top edge, is lit.',
});

// Its card's status, from the stream's `usb` reading and the socket it was
// placed in: whether the PC sees it, and where.
export function keyboardStatus(reading, socket) {
  if (!Array.isArray(reading?.devices)) return {state: 'unknown', text: 'Checking', where: 'Waiting for the PC\'s USB report'};
  if (!reading.devices.some(d => d?.vendor === KEYBOARD_USB.vendor && d?.product === KEYBOARD_USB.product))
    return {state: 'missing', text: 'Not plugged in', where: 'The PC does not see it on USB'};
  return {state: 'connected', text: 'Connected', where: socket ? `In ${socket.name}` : 'In a USB port not mapped yet'};
}

// ---- the plan, as measured ----------------------------------------------------------------
// Sheet millimetres: x from the case's left end, y from its front edge away from
// the owner, h above the top face. W by D is the outline in Corsair's top view.
const W = 448, D = 158.31;
const FRONT_H = 17.8, BACK_H = 21.8;            // the top face over the desk, front and back
const TILT = Math.atan2(BACK_H - FRONT_H, D), COS = Math.cos(TILT), SIN = Math.sin(TILT);
// A sheet point in the keyboard's frame: the top face rises toward the back.
const top = (x, y, h = 0) => [x - W / 2, FRONT_H + h * COS + y * SIN, D / 2 + h * SIN - y * COS];

const CORNER = 6.5;                             // the outline's corners (6.4 front, 6.7 back)
const BEVEL = 6.5, BEVEL_TIGHT = 2.3;           // the bevel round the top in plan; round the dials
const BEVEL_DROP = 3;                           // and how far it falls (estimate)
const LIP = 2.43;                               // the plastic bottom case shows this far ahead of the top case
const SEAM = 9.5;                               // where the top case ends on the sides, over the desk (estimate)
// The flat top bulges out round the dials: the bevel narrows along the back from
// x 359.9 to 377.05 and up the right side from y 114.79 to 128.92.
const SHOULDER = {x: [359.89, 377.05], y: [114.79, 128.92]};

const PITCH_X = 19.2, PITCH_Y = 19.18;          // the key pitch in Corsair's picture (the standard is 19.05)
const FIELD_X = 11.21;                          // the main block's left edge
// Each row: [its centre line y, [name, width in keys] ...], null for a gap.
const NAV = [null, .371], THIRD = [null, 2 / 3];
const ROWS = [
  [122.52, [['Esc', 1], THIRD, ['F1', 1], ['F2', 1], ['F3', 1], ['F4', 1], THIRD, ['F5', 1], ['F6', 1], ['F7', 1], ['F8', 1], THIRD,
    ['F9', 1], ['F10', 1], ['F11', 1], ['F12', 1], NAV, ['PrintScreen', 1], ['ScrollLock', 1], ['Pause', 1]]],
  [98.46, [['`', 1], ['1', 1], ['2', 1], ['3', 1], ['4', 1], ['5', 1], ['6', 1], ['7', 1], ['8', 1], ['9', 1], ['0', 1], ['-', 1], ['=', 1],
    ['Backspace', 2], NAV, ['Insert', 1], ['Home', 1], ['PageUp', 1]]],
  [79.28, [['Tab', 1.5], ['Q', 1], ['W', 1], ['E', 1], ['R', 1], ['T', 1], ['Y', 1], ['U', 1], ['I', 1], ['O', 1], ['P', 1], ['[', 1], [']', 1],
    ['\\', 1.5], NAV, ['Delete', 1], ['End', 1], ['PageDown', 1]]],
  [60.1, [['CapsLock', 1.75], ['A', 1], ['S', 1], ['D', 1], ['F', 1], ['G', 1], ['H', 1], ['J', 1], ['K', 1], ['L', 1], [';', 1], ['\'', 1],
    ['Enter', 2.25]]],
  [40.91, [['LShift', 2.25], ['Z', 1], ['X', 1], ['C', 1], ['V', 1], ['B', 1], ['N', 1], ['M', 1], [',', 1], ['.', 1], ['/', 1], ['RShift', 2.75],
    [null, 1.371], ['Up', 1]]],
  [21.73, [['LCtrl', 1.25], ['LWin', 1.25], ['LAlt', 1.25], ['Space', 6.25], ['RAlt', 1.25], ['Fn', 1.25], ['Menu', 1.25], ['Super', 1.25],
    NAV, ['Left', 1], ['Down', 1], ['Right', 1]]],
];
// Every key: its name, its cell's centre and size, its row (0 the F row).
const KEYS = ROWS.flatMap(([y, row], r) => {
  let u = 0; const out = [];
  for (const [name, w] of row) { if (name) out.push({name, x: FIELD_X + (u + w / 2) * PITCH_X, y, w: w * PITCH_X, d: PITCH_Y, row: r}); u += w; }
  return out;
});
// The keys' names in this module's own order: texel i of view.light is key i.
export const KEYBOARD_KEYS = Object.freeze(KEYS.map(k => k.name));
// The top bar's blocks, left to right: the layout's `bar` names their slots.
export const KEYBOARD_BAR = 7;

// The wells cut in the top: [x0, y0, x1, y1]; the arrows' is a T.
const WELLS = [[10.3, 111.66, 31.7, 133.26], [42.2, 111.86, 121.14, 133.06], [132.04, 112.06, 210.58, 132.86],
  [221.48, 112.17, 300.02, 132.86], [305.27, 111.86, 364.63, 132.86], [10.09, 10.91, 299.62, 108.83], [305.27, 68.66, 364.43, 108.43]];
const ARROWS = [[305.27, 11.32], [364.43, 11.32], [364.43, 32.1], [344.84, 32.1], [344.84, 51.29], [324.45, 51.29], [324.45, 32.1], [305.27, 32.1]];
const WELL_DEPTH = 3.5;                         // estimate, from a photo with a cap off
const SLOT = [10.7, 140.27, 364.39, 146.25], SLOT_DEPTH = .6;       // the bar

// A cap: its skirt a little inside its cell, its top smaller and set back, the
// rows sculpted like a Cherry profile: [top's height at its front, at its back].
// The top's size and place in plan are measured on Corsair's top view: 11.8 mm
// across, from 5.9 mm in front of the key's middle to 8.75 behind it (its back
// wall nearly upright), as the reviews' top-down photo of the real caps shows
// too (11.9 by 14.4).
const CAP = {gap: .4, bottom: .4, side: 3.3, front: 3.29, back: .44, round: 1.3, topRound: 2};
const ROW_TOP = [[8.4, 9.8], [8.4, 9.8], [7.3, 8], [6.9, 6.7], [8.3, 7.3], [8.3, 7.3]];
// A key's cap in sheet millimetres: its foot (x0 to x1, y0 to y1), its top (tx0 to
// tx1, ty0 to ty1) and the top's height at its front and at its back (hf, hb).
function capOf(key) {
  const x0 = key.x - key.w / 2 + CAP.gap, x1 = key.x + key.w / 2 - CAP.gap, y0 = key.y - key.d / 2 + CAP.gap, y1 = key.y + key.d / 2 - CAP.gap;
  const tx0 = x0 + CAP.side, tx1 = x1 - CAP.side, ty0 = y0 + CAP.front, ty1 = y1 - CAP.back, [hf, hb] = ROW_TOP[key.row];
  return {x0, x1, y0, y1, tx0, tx1, ty0, ty1, hf, hb};
}

// The deck: the glass window with the S in its right edge, the screen's strip,
// the keys' centres (rows from the back), the dials' centres.
const GLASS = {x0: 370.1, x1: 437.09, wide: 441.31, y0: 11.52, y1: 150.89, round: 3.5, drop: 1};
const STRIP = [372.5, 93.49, 434.49, 126.6];
const DECK_X = [384.48, 403.82, 423.3], DECK_Y = [81.88, 62.46, 43.01, 23.59];
// A deck key's cap, a cushion: rings from the glass up, [height, half its width,
// how square it is (2 a circle, more a rounder square)], closing in a low dome.
const PILLOW = [[0, 8.3, 5], [.7, 8.55, 5], [1.8, 8.6, 4.7], [2.9, 8.4, 4.3], [3.8, 7.9, 3.9], [4.5, 7.05, 3.5], [5, 5.8, 3.1],
  [5.3, 4.1, 2.7], [5.45, 2.1, 2.3]];
const PILLOW_TOP = 5.5, PILLOW_AROUND = 32, PILLOW_HALF = 8.4;
// The deck's pictures, made by the page from the app's own stills and handed to
// createCaseKeyboard as textures: `faces`, the twelve keys in a grid, key k
// (row-major from the back-left, as the stream's deck-keys) at column k % 3 and
// row k / 3 from the picture's TOP, each cell `cell` pixels square, a key's
// picture upright as the owner sees it (its top toward the dials); `strip`, the
// screen, its top toward the dials too.
export const KEYBOARD_FACES = Object.freeze({columns: 3, rows: 4, cell: 80});
export const KEYBOARD_STRIP = Object.freeze({width: 240, height: 128});
const DIALS = [[387.71, 139.5], [420.09, 139.42]];
const DIAL = {ring: 9, body: 8, topR: 7.05, collar: 1.4, height: 20};

// ---- what the page prints ---------------------------------------------------------------
// The legends as they are on the caps, read off Corsair's own top view (the picture the
// plan is traced from, 4.953 px/mm), its manual's picture of the keyboard and the close-ups of the
// real caps in Tom's Hardware's and TechRadar's reviews:
// - Every top legend is one line on the back part of its cap's top, centred across the cap, the
//   middle of its height 3.65 mm in front of the top's back edge (3.25 in the F row).
// - The lettering is Corsair's keycap capitals: round ends, one weight, narrow like DIN, a barred
//   I, a stadium O and 0, a 1 without a foot. A key's single letter is 3.84 mm tall in a 0.74 mm
//   stroke; a word (ESC, F1, HOME, SHIFT ...) 2.83 mm in 0.6; the number row's digits 3.23 mm in
//   0.7 with the shifted sign beside them in the same line (not above), and the other pairs
//   (;: ,< ...) letter-tall in 0.7. Measured to the picture's pixel, 0.2 mm.
// - Signs instead of words: a long arrow on Backspace, a short bar on the space bar, chevrons on
//   the arrows, Windows' four panes, the menu key's framed lines and Copilot's logo right of it.
// - The FN layer's marks (Corsair's manual: "printed icons") are on the caps' fronts in white and
//   are not lit, as the reviews' photos of the lit keyboard show: game mode, profiles, dimmer and
//   brighter on F1 to F4; stop, previous, play/pause and next on F5 to F8; mute, quieter and
//   louder on F9 to F11; Windows lock, macro recording, FlashTap and the wallpapers on the
//   Windows key, M, the right Shift and the left and right arrows. F12 has none.
// The page prints them (printLegends in case-view.js) from the shapes made here, in pixels: no
// font of the device's own is used, so they print alike everywhere.

// A piece of an ellipse's centre line as flat x, y, from a0 to a1 degrees (anticlockwise when a1 > a0).
function arc(cx, cy, rx, ry, a0, a1) {
  const n = Math.max(2, Math.ceil(Math.abs(a1 - a0) / 7.5)), out = [];
  for (let i = 0; i <= n; i++) { const a = (a0 + (a1 - a0) * i / n) * Math.PI / 180; out.push(cx + rx * Math.cos(a), cy + ry * Math.sin(a)); }
  return out;
}
const ring = (cx, cy, rx, ry = rx) => arc(cx, cy, rx, ry, 90, 450);
const stadium = (x, y, w, h) => [...arc(x + w / 2, y + h - w / 2, w / 2, w / 2, 0, 180), ...arc(x + w / 2, y + w / 2, w / 2, w / 2, 180, 360), x + w, y + h - w / 2];
const mirror = (lines, w) => lines.map(l => l.map((v, k) => (k % 2 ? v : w - v)));
// The lettering's centre lines in its cap height (y up from the baseline): `w` the width the lines
// span, `s` the lines, `d` dots (a round dot 1.35 strokes across), `f` shapes filled as they are,
// `k` a heavier stroke than the size's. Its stroke goes round the lines.
const UPPER_S = [...arc(.31, .745, .30, .255, 38, 270), ...arc(.31, .255, .31, .255, 90, -142)];
const BRACE = [.30, 1, ...arc(.30, .86, .14, .14, 90, 180), .16, .62, ...arc(0, .62, .16, .12, 0, -90), ...arc(0, .38, .16, .12, 90, 0),
  .16, .14, ...arc(.30, .14, .14, .14, 180, 270)];
const GLYPHS = {
  A: {w: .80, s: [[0, 0, .40, 1, .80, 0], [.125, .31, .675, .31]]},
  B: {w: .625, s: [[0, 0, 0, 1, .33, 1, ...arc(.33, .765, .235, .235, 90, -90), 0, .53], [0, .53, .36, .53, ...arc(.36, .265, .265, .265, 90, -90), 0, 0]]},
  C: {w: .70, s: [[...arc(.35, .65, .35, .35, 40, 180), ...arc(.35, .35, .35, .35, 180, 320)]]},
  D: {w: .66, s: [[0, 0, 0, 1, .30, 1, ...arc(.30, .64, .36, .36, 90, 0), ...arc(.30, .36, .36, .36, 0, -90), 0, 0]]},
  E: {w: .52, s: [[.52, 1, 0, 1, 0, 0, .52, 0], [0, .52, .46, .52]]},
  F: {w: .52, s: [[.52, 1, 0, 1, 0, 0], [0, .52, .46, .52]]},
  G: {w: .70, s: [[...arc(.35, .65, .35, .35, 40, 180), ...arc(.35, .35, .35, .35, 180, 360), .70, .47, .40, .47]]},
  H: {w: .66, s: [[0, 0, 0, 1], [.66, 0, .66, 1], [0, .52, .66, .52]]},
  I: {w: .45, s: [[.225, 0, .225, 1], [0, 1, .45, 1], [0, 0, .45, 0]]},
  J: {w: .58, s: [[.58, 1, .58, .29, ...arc(.29, .29, .29, .29, 0, -185)]]},
  K: {w: .62, s: [[0, 0, 0, 1], [.62, 1, 0, .38], [.21, .58, .64, 0]]},
  L: {w: .47, s: [[0, 1, 0, 0, .47, 0]]},
  M: {w: .84, s: [[0, 0, 0, 1, .42, .32, .84, 1, .84, 0]]},
  N: {w: .66, s: [[0, 0, 0, 1, .66, 0, .66, 1]]},
  O: {w: .72, s: [stadium(0, 0, .72, 1)]},
  P: {w: .62, s: [[0, 0, 0, 1, .355, 1, ...arc(.355, .735, .265, .265, 90, -90), 0, .47]]},
  Q: {w: .72, s: [stadium(0, 0, .72, 1), [.45, .24, .74, 0]]},
  R: {w: .62, s: [[0, 0, 0, 1, .345, 1, ...arc(.345, .75, .25, .25, 90, -90), 0, .50], [.33, .50, .62, 0]]},
  S: {w: .62, s: [UPPER_S]},
  T: {w: .66, s: [[0, 1, .66, 1], [.33, 1, .33, 0]]},
  U: {w: .66, s: [[0, 1, 0, .33, ...arc(.33, .33, .33, .33, 180, 360), .66, 1]]},
  V: {w: .74, s: [[0, 1, .37, 0, .74, 1]]},
  W: {w: 1.18, s: [[0, 1, .28, 0, .59, .92, .90, 0, 1.18, 1]]},
  X: {w: .72, s: [[0, 1, .72, 0], [0, 0, .72, 1]]},
  Y: {w: .72, s: [[0, 1, .36, .47, .72, 1], [.36, .47, .36, 0]]},
  Z: {w: .70, s: [[.02, 1, .70, 1, 0, 0, .70, 0]]},
  0: {w: .58, s: [stadium(0, 0, .58, 1)]},
  1: {w: .28, s: [[0, .80, .28, 1, .28, 0]]},
  2: {w: .62, s: [[...arc(.30, .70, .30, .30, 155, -25), 0, 0, .62, 0]]},
  3: {w: .60, s: [[.04, 1, .56, 1, .25, .585, ...arc(.29, .30, .31, .30, 98, -155)]]},
  4: {w: .66, s: [[.38, 1, 0, .30, .66, .30], [.50, .62, .50, 0]]},
  5: {w: .60, s: [[.58, 1, .06, 1, .03, .56, ...arc(.30, .33, .30, .33, 140, -145)]]},
  6: {w: .62, s: [[.48, 1, .015, .406, ...arc(.31, .31, .31, .31, 162, 522)]]},
  7: {w: .60, s: [[0, 1, .60, 1, .15, 0]]},
  8: {w: .60, s: [ring(.30, .76, .25, .24), ring(.30, .27, .30, .27)]},
  9: {w: .62, s: [[.14, 0, .605, .594, ...arc(.31, .69, .31, .31, -18, 342)]]},
  '!': {w: 0, s: [], f: [[...arc(0, .93, .158, .158, 0, 180), ...arc(0, .40, .107, .107, 180, 360)]], d: [[0, .03]]},
  '@': {w: 1.32, s: [[.85, .74, .85, .42, ...arc(1.0825, .42, .2325, .2325, 180, 360), ...arc(.66, .50, .66, .66, -7, 320)], ring(.60, .50, .25)], k: .92},
  '#': {w: .92, s: [[.33, 1, .19, 0], [.73, 1, .59, 0], [0, .66, .92, .66], [0, .33, .92, .33]]},
  '$': {w: .55, s: [UPPER_S.map((v, k) => (k % 2 ? v : .275 + (v - .31) * .88)), [.275, 1.08, .275, .92], [.275, .08, .275, -.08]]},
  '%': {w: 1.40, s: [ring(.22, .78, .22), [.40, 0, 1.0, 1], ring(1.18, .22, .22)]},
  '^': {w: .61, s: [[0, .47, .305, 1, .61, .47]]},
  '&': {w: .74, s: [[.74, 0, .18, .60, ...arc(.33, .80, .18, .20, 230, -30), .13, .42, ...arc(.28, .25, .28, .25, 145, 330), .70, .38]]},
  '*': {w: .46, s: [[.23, .77, .23, .31], [.03, .655, .43, .425], [.03, .425, .43, .655]]},
  '(': {w: .30, s: [arc(.567, .5, .567, .567, 118, 242)]},
  ')': {w: .30, s: [arc(-.267, .5, .567, .567, 62, -62)]},
  '-': {w: .45, s: [[0, .74, .45, .74]], k: 1.1},
  _: {w: .69, s: [[0, .27, .69, .27]], k: 1.1},
  '=': {w: .61, s: [[0, .70, .61, .70], [0, .30, .61, .30]], k: 1.1},
  '+': {w: .53, s: [[0, .50, .53, .50], [.265, .235, .265, .765]], k: 1.1},
  '`': {w: .14, s: [[0, .92, .14, .70]]},
  '~': {w: .69, s: [[...arc(.1725, .79, .1725, .09, 180, 0), ...arc(.5175, .79, .1725, .09, 180, 360)]]},
  '[': {w: .16, s: [[.16, 1, 0, 1, 0, 0, .16, 0]]},
  ']': {w: .16, s: [[0, 1, .16, 1, .16, 0, 0, 0]]},
  '{': {w: .30, s: [BRACE]},
  '}': {w: .30, s: mirror([BRACE], .30)},
  '\\': {w: .28, s: [[0, 1, .28, .065]]},
  '|': {w: 0, s: [[0, 1, 0, .065]]},
  ';': {w: .10, s: [[.10, .30, 0, -.07]], d: [[.08, .76]]},
  ':': {w: 0, s: [], d: [[0, .76], [0, .24]]},
  '\'': {w: .09, s: [[.09, .80, 0, .45]]},
  '"': {w: .42, s: [[.09, .80, 0, .45], [.42, .80, .33, .45]]},
  ',': {w: .155, s: [[.155, .22, 0, -.19]]},
  '.': {w: 0, s: [], d: [[0, .14]]},
  '<': {w: .48, s: [[.48, .805, 0, .50, .48, .195]]},
  '>': {w: .48, s: [[0, .805, .48, .50, 0, .195]]},
  '/': {w: .35, s: [[0, .068, .35, 1]]},
  '?': {w: .42, s: [[...arc(.21, .76, .21, .18, 160, -40), .21, .48, .21, .34]], d: [[.21, .07]]},
};
// Sizes, [cap height, stroke] in mm, as measured.
const LETTER = [3.84, .74], WORD = [2.83, .6], DIGIT = [3.23, .7], MARK = [3.84, .7];
const DOT = 1.35;

// A legend's art in mm from its middle (y toward the cap's back, or up a cap's front): `lines`
// (each with its stroke `w`), `fills` and `holes` (closed shapes, white and cut out again).
const art = () => ({lines: [], fills: [], holes: []});
const shift = (flat, dx, dy) => flat.map((v, k) => v + (k % 2 ? dy : dx));
const circle = (cx, cy, r) => arc(cx, cy, r, r, 0, 360).slice(0, -2);
function bounds({lines, fills, holes}) {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  const take = (flat, pad) => { for (let k = 0; k + 1 < flat.length; k += 2) { x0 = Math.min(x0, flat[k] - pad); x1 = Math.max(x1, flat[k] + pad); y0 = Math.min(y0, flat[k + 1] - pad); y1 = Math.max(y1, flat[k + 1] + pad); } };
  lines.forEach(l => take(l.p, l.w / 2)); fills.forEach(f => take(f, 0)); holes.forEach(h => take(h, 0));
  return {x0, y0, x1, y1};
}
function moved(a, dx, dy) {
  return {lines: a.lines.map(l => ({p: shift(l.p, dx, dy), w: l.w})), fills: a.fills.map(f => shift(f, dx, dy)), holes: a.holes.map(h => shift(h, dx, dy))};
}
const joined = (...arts) => ({lines: arts.flatMap(a => a.lines), fills: arts.flatMap(a => a.fills), holes: arts.flatMap(a => a.holes)});
// One character at a size, its centre lines' left end at x 0 and its cap height centred on y 0.
function glyph(ch, [height, weight]) {
  const g = GLYPHS[ch], u = height - weight, base = -u / 2, out = art(), at = l => l.map((v, k) => (k % 2 ? base + v * u : v * u));
  for (const l of g.s) out.lines.push({p: at(l), w: weight * (g.k ?? 1)});
  for (const f of g.f ?? []) out.fills.push(at(f));
  for (const [x, y] of g.d ?? []) out.fills.push(circle(x * u, base + y * u, DOT * weight / 2));
  return out;
}
const centred = a => { const b = bounds(a); return moved(a, -(b.x0 + b.x1) / 2, 0); };
// A word (or one letter), centred across: each letter's middle where Corsair's picture has it (`at`,
// mm from the word's middle, as its own letters are spaced and kerned), or else 0.2 mm apart.
function lettered(text, size, at) {
  let x = 0; const parts = [];
  [...text].forEach((ch, n) => {
    const g = glyph(ch, size), b = bounds(g);
    if (at) parts.push(moved(g, at[n] - (b.x0 + b.x1) / 2, 0));
    else { parts.push(moved(g, x - b.x0, 0)); x += b.x1 - b.x0 + .2; }
  });
  return centred(joined(...parts));
}
// A key's two signs in one line, `apart` mm between their middles, centred across as a pair.
function pair(a, b, size, apart) {
  const ga = glyph(a, size), gb = glyph(b, size), ba = bounds(ga), bb = bounds(gb);
  return centred(joined(moved(ga, -apart / 2 - (ba.x0 + ba.x1) / 2, 0), moved(gb, apart / 2 - (bb.x0 + bb.x1) / 2, 0)));
}
// Lines of one stroke, and filled shapes, as art.
const drawn = (w, ...lines) => ({lines: lines.map(p => ({p, w})), fills: [], holes: []});
const filled = (...fills) => ({lines: [], fills, holes: []});
const closed = flat => [...flat, flat[0], flat[1]];
const roundBox = (x0, y0, x1, y1, r) => [...arc(x1 - r, y1 - r, r, r, 0, 90), ...arc(x0 + r, y1 - r, r, r, 90, 180), ...arc(x0 + r, y0 + r, r, r, 180, 270),
  ...arc(x1 - r, y0 + r, r, r, 270, 360)];
const panes = (size, gap, r) => { const s = (size - gap) / 2; return [[-size / 2, gap / 2], [gap / 2, gap / 2], [-size / 2, -size / 2], [gap / 2, -size / 2]].map(([x, y]) => roundBox(x, y, x + s, y + s, r)); };
// Copilot's logo, traced off Corsair's picture of the key (its outline and its three cuts), mm.
const COPILOT = [-1.11, 2.16, -1.59, 1.79, -1.97, 1.04, -2.32, -.37, -2.17, -.98, -1.89, -1.23, -1.28, -1.37, -.94, -2.01, -.53, -2.29, 1.44, -2.33,
  1.79, -2.23, 2.21, -1.81, 2.59, -.83, 2.81, .16, 2.78, .57, 2.63, .89, 2.35, 1.12, 1.72, 1.24, 1.42, 1.9, 1.11, 2.15];
const COPILOT_CUTS = [[.46, .74, .14, .49, -.2, -.70, -.12, -.86, .18, -.86, .34, -.67, .70, .61, .65, .71],
  [-.53, -1.28, .03, -1.31, .10, -1.41, .08, -1.58, -.19, -1.86, -.40, -1.87, -.64, -1.63, -.72, -1.43, -.69, -1.33],
  [.66, 1.70, .91, 1.70, 1.11, 1.52, 1.16, 1.22, .86, 1.16, .38, 1.20, .44, 1.50]];
// Smoother corners for a traced outline: each corner cut twice.
function smoothed(flat, rounds = 2) {
  let p = flat;
  for (let r = 0; r < rounds; r++) {
    const q = [], n = p.length / 2;
    for (let i = 0; i < n; i++) {
      const ax = p[2 * i], ay = p[2 * i + 1], bx = p[(2 * i + 2) % p.length], by = p[(2 * i + 3) % p.length];
      q.push(ax * .75 + bx * .25, ay * .75 + by * .25, ax * .25 + bx * .75, ay * .25 + by * .75);
    }
    p = q;
  }
  return p;
}
const chevron = (w, h, weight, turn = 0) => {
  const pts = [[-w / 2, -h / 2], [0, h / 2], [w / 2, -h / 2]].map(([x, y]) => (turn ? [turn * y, -turn * x] : [x, y]));
  return drawn(weight, pts.flat());
};
// The signs on the caps' tops, centred on their legend line as Corsair's picture puts them.
const SIGNS = {
  Backspace: () => drawn(.65, [-3.93 + .95, 1.05, -3.93, .1, -3.93 + .95, -.85], [-3.93, .1, 3.93, .1]),
  Space: () => drawn(.58, [-3.86, -.05, 3.86, -.05]),
  Up: () => chevron(1.98, .99, .6),
  Down: () => chevron(1.98, -.99, .6),
  Left: () => chevron(1.98, .99, .6, -1),
  Right: () => chevron(1.98, .99, .6, 1),
  LWin: () => moved(filled(...panes(4.44, .36, .18)), 0, -.36),
  Menu: () => moved(joined(drawn(.75, closed(roundBox(-1.84, -1.875, 1.84, 1.875, .35))), drawn(.55, [-.725, .86, .725, .86], [-.725, 0, .725, 0], [-.725, -.82, .725, -.82])), 0, -.16),
  Super: () => moved({lines: [], fills: [smoothed(COPILOT)], holes: COPILOT_CUTS.map(c => smoothed(c, 1))}, -.245, 0),
};
// What each key's top shows: a sign, a pair, a word or a letter.
const WORDS = {Esc: 'ESC', PrintScreen: 'PRTSC', ScrollLock: 'SCRLK', Pause: 'PAUSE', Insert: 'INS', Home: 'HOME', PageUp: 'PGUP', Tab: 'TAB',
  Delete: 'DEL', End: 'END', PageDown: 'PGDN', CapsLock: 'CAPS', Enter: 'ENTER', LShift: 'SHIFT', RShift: 'SHIFT', LCtrl: 'CTRL', LAlt: 'ALT',
  RAlt: 'ALT', Fn: 'FN'};
// Where each letter of a word stands on Corsair's picture: its middle, mm from the word's middle.
const SHIFT_AT = [-4.24, -1.92, .15, 2.07, 4.24], ALT_AT = [-1.82, .40, 2.02];
const WORD_AT = {Esc: [-2.23, -.2, 2.02], PrintScreen: [-4.24, -2.13, -.11, 1.92, 4.14], ScrollLock: [-4.24, -2.02, .1, 2.12, 4.14],
  Pause: [-4.14, -2.22, 0, 2.23, 4.24], Insert: [-2.32, -.2, 2.12], Home: [-3.54, -1.22, 1.31, 3.74], PageUp: [-3.54, -1.22, 1.22, 3.44],
  Tab: [-2.22, -.1, 2.33], Delete: [-1.92, .21, 2.02], End: [-2.32, -.2, 2.22], PageDown: [-3.43, -1.21, 1.21, 3.43],
  CapsLock: [-3.53, -1.11, 1.42, 3.53], Enter: [-4.44, -2.42, 0, 2.02, 4.24], LShift: SHIFT_AT, RShift: SHIFT_AT, LCtrl: [-3.13, -.81, 1.32, 3.33],
  LAlt: ALT_AT, RAlt: ALT_AT};
// The pairs, and how far apart their two signs' middles stand on Corsair's picture (mm).
const PAIRS = {'`': ['`~', DIGIT, 3.13], 1: ['1!', DIGIT, 3.14], 2: ['2@', DIGIT, 3.94], 3: ['3#', DIGIT, 3.43], 4: ['4$', DIGIT, 3.23],
  5: ['5%', DIGIT, 3.74], 6: ['6^', DIGIT, 3.13], 7: ['7&', DIGIT, 3.33], 8: ['8*', DIGIT, 3.03], 9: ['9(', DIGIT, 3.03], 0: ['0)', DIGIT, 3.12],
  '-': ['-_', DIGIT, 3.34], '=': ['=+', DIGIT, 3.13], '[': ['[{', MARK, 3.04], ']': [']}', MARK, 3.14], '\\': ['\\|', MARK, 2.93],
  ';': [';:', MARK, 2.55], '\'': ['\'"', MARK, 2.92], ',': [',<', MARK, 2.93], '.': ['.>', MARK, 2.83], '/': ['/?', MARK, 2.73]};
function topArt(name) {
  if (SIGNS[name]) return SIGNS[name]();
  if (PAIRS[name]) { const [chars, size, apart] = PAIRS[name]; return pair(chars[0], chars[1], size, apart); }
  if (WORDS[name] || /^F\d+$/.test(name)) return lettered(WORDS[name] ?? name, WORD, WORD_AT[name]);
  return lettered(name, LETTER);
}
// The FN layer's marks on the caps' fronts, mm on the face, x right and y up it, at the sizes they
// are: their widths measured on Corsair's top view (a front face is seen there foreshortened to
// about 0.4 of its height; the stop mark, a square, shows that), their shapes off the manual's
// picture and Tom's Hardware's photos. Stroke 0.22 mm.
const FN = .22;
const speaker = () => filled([-1, -.3, -.62, -.3, -.15, -.72, -.15, .72, -.62, .3, -1, .3]);
const sunrise = (reach, w) => joined(drawn(FN, [-w / 2, -.5, w / 2, -.5]), drawn(FN, ...[25, 62, 90, 118, 155].map(a => {
  const c = Math.cos(a * Math.PI / 180), s = Math.sin(a * Math.PI / 180);
  return [c * .55, -.5 + s * .55, c * reach, -.5 + s * reach];
})));
const wallpaper = turn => {
  const box = joined(drawn(FN, closed(roundBox(-1.35, -.8, 2.15, .8, .3))), drawn(.26, [-1, .3, -.75, .3], [-1, -.3, -.75, -.3],
    [-.4, .3, 1.75, .3], [-.4, -.3, 1.75, -.3]), filled([-2.2, 0, -1.6, .45, -1.6, -.45]));
  return turn > 0 ? {...box, lines: box.lines.map(l => ({p: mirror([l.p], 0)[0], w: l.w})), fills: box.fills.map(f => mirror([f], 0)[0])} : box;
};
const SIDES = {
  F1: () => joined(drawn(FN, arc(0, -.05, .75, .75, 215, -35)), drawn(.24, [0, -.05, .45, .4]), filled(circle(0, -.05, .17))),
  F2: () => drawn(FN, closed(roundBox(-1.3, -.85, 1.3, .35, .2)), [-.9, .72, .9, .72]),
  F3: () => sunrise(.8, 1.6),
  F4: () => sunrise(1.05, 1.9),
  F5: () => filled(roundBox(-.75, -.75, .75, .75, .1)),
  F6: () => joined(drawn(.3, [-.9, -.6, -.9, .6]), filled([-.6, 0, 1.05, .75, 1.05, -.75])),
  F7: () => joined(filled([-1.3, .75, -1.3, -.75, .05, 0]), drawn(.3, [.55, -.6, .55, .6], [1.0, -.6, 1.0, .6])),
  F8: () => joined(filled([-1.05, .75, -1.05, -.75, .6, 0]), drawn(.3, [.9, -.6, .9, .6])),
  F9: () => joined(speaker(), drawn(FN, [.25, -.38, .95, .38], [.25, .38, .95, -.38])),
  F10: () => joined(speaker(), drawn(FN, arc(-.15, 0, .6, .6, -45, 45))),
  F11: () => joined(speaker(), drawn(FN, arc(-.15, 0, .6, .6, -45, 45), arc(-.15, 0, 1.0, 1.0, -42, 42))),
  LWin: () => joined(drawn(FN, [-.5, .25, ...arc(0, .7, .5, .5, 180, 0), .5, .25], closed(roundBox(-1.05, -1.25, 1.05, .25, .22))),
    filled(...panes(.9, .12, .05).map(q => shift(q, 0, -.5)))),
  M: () => joined(drawn(FN, closed(roundBox(-1.35, -.95, 1.35, .95, .35))), filled(circle(0, 0, .5))),
  RShift: () => joined(drawn(.3, [-1.55, .75, -2.1, 0, -1.55, -.75], [-2.1, 0, -1.3, 0], [1.55, .75, 2.1, 0, 1.55, -.75], [2.1, 0, 1.3, 0]),
    filled(circle(-.4, 0, .2), circle(.4, 0, .2))),
  Left: () => wallpaper(-1),
  Right: () => wallpaper(1),
};
// A front mark's middle on its cap's front, as a share of the way from the foot to the top's
// front edge: where Corsair's top view has it (the F row's stand higher).
const SIDE_AT = [.73, .62, .62, .62, .62, .62];

// The print: one cell a top legend in the keys' order, then one a front mark, `columns` across,
// rows from the top, each `width` by `height` pixels; a top cell holds 13 by 6.5 mm at 16 px/mm,
// a front one 6.5 by 3.25 at 32. A cell's shapes are in pixels from its top-left, y down:
// `fills`, `strokes` (round ends and joins, `weights[k]` pixels wide), `holes`. print(KEYBOARD_PRINT)
// returns a texture, white on black.
const CELL = [208, 104], TOP_SCALE = 16, SIDE_SCALE = 32, PRINT_COLUMNS = 8;
const TOP_ART = KEYS.map(k => topArt(k.name)), SIDE_KEYS = KEYS.filter(k => SIDES[k.name]), SIDE_ART = SIDE_KEYS.map(k => SIDES[k.name]());
const SIDE_INDEX = new Map(SIDE_KEYS.map((k, i) => [k.name, i]));
const px = (flat, scale) => flat.map((v, k) => (k % 2 ? CELL[1] / 2 - v * scale : CELL[0] / 2 + v * scale));
const cellOf = (name, face, a, scale) => Object.freeze({name, face, fills: a.fills.map(f => px(f, scale)), strokes: a.lines.map(l => px(l.p, scale)),
  weights: a.lines.map(l => l.w * scale), holes: a.holes.map(h => px(h, scale))});
const CELLS = [...KEYS.map((k, i) => cellOf(k.name, 'top', TOP_ART[i], TOP_SCALE)), ...SIDE_KEYS.map((k, i) => cellOf(k.name, 'front', SIDE_ART[i], SIDE_SCALE))];
export const KEYBOARD_PRINT = Object.freeze({columns: PRINT_COLUMNS, rows: Math.ceil(CELLS.length / PRINT_COLUMNS), width: CELL[0], height: CELL[1],
  cells: Object.freeze(CELLS)});
// Where a point of cell `index`'s art (mm from its middle) is in the print, as uv.
function printUv(index, scale, x, y) {
  const {columns, rows} = KEYBOARD_PRINT, col = index % columns, row = Math.floor(index / columns);
  return [(col * CELL[0] + CELL[0] / 2 + x * scale) / (columns * CELL[0]), 1 - (row * CELL[1] + CELL[1] / 2 - y * scale) / (rows * CELL[1])];
}
// The legend line: how far in front of the cap top's back edge the middle of a legend's height
// stands (mm), the F row first.
const LEGEND_LINE = [3.25, 3.65, 3.65, 3.65, 3.65, 3.65];

// ---- the light ----------------------------------------------------------------------------
// LED values are drawn as screen colours, like the fans', the stand's and the
// pad's: the sRGB curve, then the display knee (case-fans.js), hue kept.
const LINEAR = Float32Array.from({length: 256}, (_, i) => { const c = i / 255; return c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4; });
const encode = v => Math.round(255 * Math.min(1, Math.max(0, v <= .0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - .055)));
const LEGEND_GAIN = 3.4;                        // a lit legend: over the glow threshold, as the fans' loops are
const SKIRT_GAIN = 1.25;                        // the light on a cap's sides, strongest at its foot
const SKIRT = {front: 1, side: .3, back: .2};   // (its front most, where the LED is),
const SKIRT_REACH = .62;                        // gone this far up the side
const BAR_GAIN = 3.4, DECK_GAIN = 1.35, FACE_GAIN = 1.05, STRIP_GAIN = 1, RING_GAIN = 3.2, LCD_ON = .035;
const BAR_TEXELS = 64, RING_TEXELS = 32, RING_LEDS = 4;
// The bar: each block shows its own colour across its middle and blends into
// the next over BAR_BLEND of a block either side of their boundary (a
// photograph of a test frame on a real one, tools/kbview.py).
const BAR_BLEND = .2;
const smooth = p => { p = Math.min(1, Math.max(0, p)); return p * p * (3 - 2 * p); };
const BAR_PLAN = Array.from({length: BAR_TEXELS}, (_, i) => {
  const s = (i + .5) / BAR_TEXELS * KEYBOARD_BAR;
  return Array.from({length: KEYBOARD_BAR}, (_, j) => (j === 0 ? 1 : smooth((s - j + BAR_BLEND) / (2 * BAR_BLEND)))
    * (j === KEYBOARD_BAR - 1 ? 1 : 1 - smooth((s - j - 1 + BAR_BLEND) / (2 * BAR_BLEND))));
});
// A dial's ring: four LEDs under one diffusing collar, at the top, left, bottom
// and right as the owner sees the knob (the stream's order, seen by eye on a
// real one), each fading into its neighbours round the ring. Texel t runs
// clockwise from the top.
const RING_AT = [0, .75, .5, .25];
const RING_PLAN = Array.from({length: RING_TEXELS}, (_, i) => {
  const a = (i + .5) / RING_TEXELS;
  const w = RING_AT.map(at => { const d = Math.abs(((a - at + .5) % 1 + 1) % 1 - .5); return Math.cos(Math.PI * Math.min(.5, d * 2)) ** 1.5; });
  const sum = w.reduce((x, y) => x + y, 0) || 1;
  return w.map(x => x / sum);
});

function lightTexture(T, width, height, filter) {
  const data = new Uint8Array(width * height * 4);
  for (let i = 3; i < data.length; i += 4) data[i] = 255;
  const texture = new T.DataTexture(data, width, height, T.RGBAFormat, T.UnsignedByteType);
  Object.assign(texture, {colorSpace: T.SRGBColorSpace, magFilter: filter, minFilter: filter, needsUpdate: true});
  return {data, texture};
}

const isRgb = c => Array.isArray(c) && c.length === 3 && c.every(v => Number.isInteger(v) && v >= 0 && v <= 255);
const isLive = (source, count) => source?.status === 'ok' && Array.isArray(source.colors) && source.colors.length === count && source.colors.every(isRgb);
// One texel: weighted LED colours as linear light, through the knee.
function texel(data, at, colors, weights) {
  let r = 0, g = 0, b = 0;
  for (let i = 0; i < colors.length; i++) {
    const w = weights ? weights[i] : 1, c = colors[i];
    if (!w || !c) continue;
    r += LINEAR[c[0]] * w; g += LINEAR[c[1]] * w; b += LINEAR[c[2]] * w;
  }
  const k = kneeScale(Math.max(r, g, b));
  data[at] = encode(r * k); data[at + 1] = encode(g * k); data[at + 2] = encode(b * k);
}

// ---- shapes ---------------------------------------------------------------------------------
// Triangles gathered for one material: positions, and what its material reads
// (uv: a light's texel; uv1: the print's cell; color: a linear tint).
const soup = () => ({position: [], uv: [], uv1: [], color: []});
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const UP = [0, 1, 0];
// One triangle, turned to face `facing`; `more` holds per-corner uv, uv1, color.
function tri(s, a, b, c, facing, more = {}) {
  const flip = dot(cross(sub(b, a), sub(c, a)), facing) < 0, order = flip ? [0, 2, 1] : [0, 1, 2], corners = [a, b, c];
  for (const i of order) {
    s.position.push(...corners[i]);
    for (const key of ['uv', 'uv1', 'color']) if (more[key]) s[key].push(...more[key][i]);
  }
}
function quad(s, a, b, c, d, facing, more = {}) {
  const pick = (key, i, j, k) => more[key] && [more[key][i], more[key][j], more[key][k]];
  tri(s, a, b, c, facing, {uv: pick('uv', 0, 1, 2), uv1: pick('uv1', 0, 1, 2), color: pick('color', 0, 1, 2)});
  tri(s, a, c, d, facing, {uv: pick('uv', 0, 2, 3), uv1: pick('uv1', 0, 2, 3), color: pick('color', 0, 2, 3)});
}
const same = (value, n = 4) => Array.from({length: n}, () => value);
// A closed loop of sheet points as a wall between two heights, facing out of
// the loop or into it.
function wall(s, loop, h0, h1, inward, color, at = top) {
  const cx = loop.reduce((n, p) => n + p[0], 0) / loop.length, cy = loop.reduce((n, p) => n + p[1], 0) / loop.length;
  loop.forEach((p, i) => {
    const q = loop[(i + 1) % loop.length], mid = [(p[0] + q[0]) / 2 - cx, (p[1] + q[1]) / 2 - cy];
    // the edge's own outward direction, by which side of it the loop's middle lies
    let n = [q[1] - p[1], -(q[0] - p[0])]; if (n[0] * mid[0] + n[1] * mid[1] < 0) n = [-n[0], -n[1]];
    const facing = [inward ? -n[0] : n[0], 0, inward ? n[1] : -n[1]];
    quad(s, at(p[0], p[1], h0), at(q[0], q[1], h0), at(q[0], q[1], h1), at(p[0], p[1], h1), facing, {color: color && same(color)});
  });
}
// A rounded rectangle as a loop, anticlockwise from its front-left corner.
function roundRect(x0, y0, x1, y1, r, steps = 3) {
  const out = [], arc = (cx, cy, from) => { for (let i = 0; i <= steps; i++) { const a = (from + i / steps * 90) * Math.PI / 180; out.push([cx + r * Math.cos(a), cy + r * Math.sin(a)]); } };
  arc(x0 + r, y0 + r, 180); arc(x1 - r, y0 + r, 270); arc(x1 - r, y1 - r, 0); arc(x0 + r, y1 - r, 90);
  return out;
}
// A flat face from a convex loop, as a fan from its middle.
function fan(s, loop, h, color, at = top, more) {
  const cx = loop.reduce((n, p) => n + p[0], 0) / loop.length, cy = loop.reduce((n, p) => n + p[1], 0) / loop.length;
  const height = typeof h === 'function' ? h : () => h;
  loop.forEach((p, i) => {
    const q = loop[(i + 1) % loop.length];
    tri(s, at(cx, cy, height(cy)), at(p[0], p[1], height(p[1])), at(q[0], q[1], height(q[1])), UP, {color: color && same(color, 3), ...more});
  });
}
function toGeometry(T, s) {
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.BufferAttribute(new Float32Array(s.position), 3));
  for (const [name, size] of [['uv', 2], ['uv1', 2], ['color', 3]])
    if (s[name].length) g.setAttribute(name, new T.BufferAttribute(new Float32Array(s[name]), size));
  g.computeVertexNormals(); g.computeBoundingBox(); g.computeBoundingSphere();
  return g;
}
// A three.js shape (with holes) laid on the top face at height h; `uvOf` gives a
// sheet point its place in a picture.
function plate(T, s, outline, holes, h, color, uvOf) {
  const path = (points, into) => { points.forEach(([x, y], i) => (i ? into.lineTo(x, y) : into.moveTo(x, y))); into.closePath(); return into; };
  const shape = path(outline, new T.Shape());
  for (const hole of holes) shape.holes.push(path(hole, new T.Path()));
  const g = new T.ShapeGeometry(shape).toNonIndexed(), p = g.attributes.position;
  for (let i = 0; i < p.count; i += 3)
    tri(s, top(p.getX(i), p.getY(i), h), top(p.getX(i + 1), p.getY(i + 1), h), top(p.getX(i + 2), p.getY(i + 2), h), UP,
      {color: color && same(color, 3), uv: uvOf && [0, 1, 2].map(n => uvOf(p.getX(i + n), p.getY(i + n)))});
  g.dispose();
}
// The deck's twelve caps as one smooth shape: uv picks each key's colour, uv1
// its cell of the pictures.
function pillows(T) {
  const position = [], foot = [], uv = [], uv1 = [], index = [], spans = [];
  DECK_Y.forEach((cy, row) => DECK_X.forEach((cx, col) => {
    const k = row * 3 + col, first = position.length / 3, middle = top(cx, cy, -GLASS.drop + 2), from = index.length;
    const add = (x, y, h) => {
      position.push(...top(cx + x, cy + y, -GLASS.drop + h));
      foot.push(...top(cx + x, cy + y, -GLASS.drop));
      uv.push((k + .5) / 12, .5);
      uv1.push((col + (x + PILLOW_HALF) / (2 * PILLOW_HALF)) / 3, 1 - (row + 1 - (y + PILLOW_HALF) / (2 * PILLOW_HALF)) / 4);
    };
    for (const [h, half, square] of PILLOW) for (let j = 0; j < PILLOW_AROUND; j++) {
      const a = 2 * Math.PI * j / PILLOW_AROUND, c = Math.cos(a), s = Math.sin(a);
      add(half * Math.sign(c) * Math.abs(c) ** (2 / square), half * Math.sign(s) * Math.abs(s) ** (2 / square), h);
    }
    add(0, 0, PILLOW_TOP);
    const centre = first + PILLOW.length * PILLOW_AROUND, at = i => position.slice(i * 3, i * 3 + 3);
    // each triangle turned to face away from the cap's middle
    const face = (a, b, c) => {
      const pa = at(a), pb = at(b), pc = at(c), out = sub([(pa[0] + pb[0] + pc[0]) / 3, (pa[1] + pb[1] + pc[1]) / 3, (pa[2] + pb[2] + pc[2]) / 3], middle);
      index.push(...(dot(cross(sub(pb, pa), sub(pc, pa)), out) < 0 ? [a, c, b] : [a, b, c]));
    };
    for (let r = 0; r < PILLOW.length; r++) for (let j = 0; j < PILLOW_AROUND; j++) {
      const a = first + r * PILLOW_AROUND + j, b = first + r * PILLOW_AROUND + (j + 1) % PILLOW_AROUND;
      if (r + 1 < PILLOW.length) { face(a, b, b + PILLOW_AROUND); face(a, b + PILLOW_AROUND, a + PILLOW_AROUND); } else face(a, b, centre);
    }
    spans.push([from, index.length]);
  }));
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.BufferAttribute(new Float32Array(position), 3));
  g.setAttribute('uv', new T.BufferAttribute(new Float32Array(uv), 2));
  g.setAttribute('uv1', new T.BufferAttribute(new Float32Array(uv1), 2));
  g.setIndex(index); g.computeVertexNormals(); g.computeBoundingBox(); g.computeBoundingSphere();
  // rest: every point as it stands; foot: the spot on the glass under it; each: points a cap;
  // spans: each cap's stretch of the triangle list (no triangle joins two caps)
  return {geometry: g, rest: new Float32Array(position), foot: new Float32Array(foot), each: PILLOW.length * PILLOW_AROUND + 1,
    down: new Float32Array(12), spans, one: []};
}
// Cap `key` alone, for its normals: a view of its own points, normals and
// triangles in the whole shape's buffers (the same numbers, not a copy).
function capShape(T, caps, key) {
  const g = caps.geometry, first = key * caps.each, [from, to] = caps.spans[key];
  const view = name => new T.BufferAttribute(g.attributes[name].array.subarray(first * 3, (first + caps.each) * 3), 3);
  const one = new T.BufferGeometry();
  one.setAttribute('position', view('position')); one.setAttribute('normal', view('normal'));
  one.setIndex(Array.from(g.index.array.subarray(from, to), i => i - first));
  return one;
}

// The case's outline, anticlockwise from the front-left corner, with each
// point's outward direction; the straight runs in short steps, so the bevel can
// change width along them.
function outline() {
  const out = [], r = CORNER, step = 4;
  const run = (x0, y0, x1, y1, nx, ny) => { const n = Math.ceil(Math.hypot(x1 - x0, y1 - y0) / step); for (let i = 0; i < n; i++) out.push({x: x0 + (x1 - x0) * i / n, y: y0 + (y1 - y0) * i / n, nx, ny}); };
  const arc = (cx, cy, from) => { for (let i = 0; i < 6; i++) { const a = (from + i * 15) * Math.PI / 180; out.push({x: cx + r * Math.cos(a), y: cy + r * Math.sin(a), nx: Math.cos(a), ny: Math.sin(a)}); } };
  run(r, 0, W - r, 0, 0, -1); arc(W - r, r, 270); run(W, r, W, D - r, 1, 0); arc(W - r, D - r, 0);
  run(W - r, D, r, D, 0, 1); arc(r, D - r, 90); run(0, D - r, 0, r, -1, 0); arc(r, r, 180);
  return out;
}
// The deck's glass window: a rounded box whose right edge steps out beside the
// dials through an S.
function glassLoop() {
  const g = GLASS, r = g.round, out = [], arc = (cx, cy, from) => { for (let i = 0; i <= 3; i++) { const a = (from + i * 30) * Math.PI / 180; out.push([cx + r * Math.cos(a), cy + r * Math.sin(a)]); } };
  arc(g.x0 + r, g.y0 + r, 180); arc(g.x1 - r, g.y0 + r, 270);
  for (let i = 0; i <= 8; i++) { const y = SHOULDER.y[0] + (SHOULDER.y[1] - SHOULDER.y[0]) * i / 8; out.push([g.x1 + (g.wide - g.x1) * smooth(i / 8), y]); }
  arc(g.wide - r, g.y1 - r, 0); arc(g.x0 + r, g.y1 - r, 90);
  return out;
}

// The bar's printed marks, which are what its light shows through, traced off Corsair's top view
// (4.953 px/mm, at half the light above the slot's floor, the dense ends at 0.72 where half bridges
// their gaps): rows of Corsair's Y marks, two kinds in turn: one standing high with a dot over its
// arms, one low with a bar from the slot's back edge down into its arms. Thick and interlocked at
// both ends, they thin and part toward the middle, scatter up and down, then a small Y at the
// edge, a triangle and a dot either side of the CORSAIR letters. The print is the same either side
// of the slot's middle (the picture's marks mirror to 0.1 mm), so only its left half is kept:
// each mark an outline with any holes, flat x, y in mm from the slot's front-left corner.
const BAR_PRINT = [
  [[.3,1.02,.35,.83,.74,.44,1.37,.13,2.47,.09,3.11,.21,3.55,.62,3.76,1.02,3.68,3.09,3.81,3.52,4.36,3.93,5.94,4.79,6.14,5.11,6.06,5.41,6.23,5.61,6.19,5.73,5.95,5.91,5.55,5.9,5.31,5.68,3.22,4.5,1.76,5.32,1.27,5.76,.78,5.56,.33,5.13,.39,4.86,2.28,3.73,2.63,3.39,2.62,1.07,2.92,.55,2.65,.48,.84,1.5,.51,1.44]],
  [[2.67,5.33,2.94,4.91,3.41,4.83,3.7,5.09,3.81,5.44,4.12,5.68,3.7,5.91,2.97,5.91]],
  [[3.72,.38,3.98,.08,5.72,.09,6.01,.23,6.02,.63,6.16,.94,5.87,1.41,5.4,1.45,4.19,.79]],
  [[4.04,3.06,4.22,2.63,5.94,1.7,6.43,1.3,6.5,.44,6.76,.09,7.76,.18,7.8,.38,7.54,.62,7.64,.75,8.21,.34,8.37,.09,10.16,.09,10.59,.23,11.02,.62,11.23,1.02,11.15,3.09,11.28,3.49,11.84,3.92,13.43,4.78,13.61,5.08,13.64,5.74,13.39,5.91,13,5.9,12.81,5.65,12.25,5.43,10.65,4.5,9.23,5.34,8.57,5.91,7.84,5.75,7.54,5.91,6.76,5.91,6.45,5.6,6.43,4.53,6.43,3.26,6.76,2.67,7.32,2.71,7.54,3.09,7.55,4.85,7.64,5.01,8.45,4.44,9.98,3.62,10.09,3.46,10.06,3.28,9.91,3.28,9.55,3.59,9.21,3.6,7.01,2.32,4.71,3.62,4.42,3.59,4.16,3.42],[7.53,1.17,7.59,1.05,7.71,1.08,7.94,1.48,7.72,1.45],[8.01,1.55,8.56,1.42,10.12,.48,10.41,.53,10.09,1.05,10.14,2.66,10.03,2.91,9.73,2.62,8.4,1.88]],
  [[10.12,5.41,10.42,4.89,10.97,4.85,11.16,5.03,11.28,5.41,11.57,5.66,11.17,5.91,10.44,5.91]],
  [[11.2,.39,11.45,.09,13.22,.09,13.46,.25,13.64,.92,13.36,1.4,12.87,1.45,11.64,.79]],
  [[11.52,3.11,11.69,2.64,13.4,1.69,13.9,1.31,13.96,.46,14.23,.09,15.24,.17,15.28,.39,14.98,.59,15.11,.75,15.28,.7,15.84,.09,17.83,.13,18.04,.22,18.66,.84,18.72,2.35,18.65,3.16,18.76,3.48,19.31,3.92,20.89,4.76,21.12,5.13,21.04,5.43,21.11,5.69,20.89,5.9,20.49,5.9,20.27,5.66,18.14,4.51,16.49,5.47,16.07,5.9,15.72,5.9,15.39,5.75,14.98,5.91,14.23,5.91,13.95,5.62,13.89,3.26,14.22,2.69,14.65,2.67,15.02,3.04,14.98,4.9,15.06,5.05,15.26,4.99,15.66,4.59,17.01,3.89,17.51,3.53,17.64,3.14,17.59,1.04,17.87,.61,17.78,.46,16.03,1.42,15.51,1.55,17.44,2.84,17.45,3.19,17.04,3.6,16.71,3.59,16.31,3.41,14.48,2.33,12.2,3.62,11.88,3.6,11.64,3.42],[15.03,1.17,15.1,1.07,15.24,1.1,15.37,1.41,15.15,1.39]],
  [[17.6,5.33,17.9,4.9,18.43,4.88,19.05,5.68,18.67,5.91,17.94,5.91,17.66,5.59]],
  [[18.66,.36,18.92,.09,20.73,.09,20.95,.24,20.96,.6,21.12,.9,20.86,1.4,20.36,1.44,19.13,.79]],
  [[18.98,3.11,19.18,2.62,20.88,1.7,21.38,1.29,21.44,.42,21.75,.08,22.72,.18,22.77,.34,22.52,.64,22.58,1.33,24.46,2.45,24.99,3.01,25.09,2.71,25.08,.85,25.37,.52,25.88,.53,26.22,1.02,26.15,3.19,26.23,3.46,26.79,3.91,28.36,4.74,28.61,5.1,28.63,5.66,28.38,5.9,27.96,5.91,27.73,5.65,27.2,5.45,25.63,4.52,24.17,5.34,23.54,5.9,23.14,5.91,22.83,5.74,22.48,5.91,21.67,5.9,21.4,5.58,21.39,3.27,21.43,3.01,21.7,2.67,22.27,2.7,22.5,3.05,22.51,4.88,22.61,5.03,22.76,5,23.14,4.59,24.49,3.9,24.9,3.58,25.05,3.38,25.02,3.13,24.71,3.49,24.16,3.61,22,2.34,19.64,3.62,19.33,3.57]],
  [[25.06,5.36,25.37,4.88,25.87,4.83,26.52,5.66,26.16,5.91,25.38,5.9]],
  [[26.44,3.09,26.5,2.83,26.77,2.52,28.7,1.37,28.85,1.14,28.88,.44,29.15,.1,30.17,.1,30.27,.32,29.98,.64,30.06,1.29,32.17,2.57,32.42,3.06,32.21,3.49,31.67,3.64,29.86,2.65,30.02,3.26,29.97,5.38,30.18,5.47,30.41,4.82,32.13,3.87,32.65,3.38,32.64,.87,32.85,.62,33.17,.54,33.4,.66,33.62,.99,33.63,3.43,34.24,3.93,35.82,4.82,36.04,5.11,35.99,5.61,35.79,5.89,35.58,5.9,35.4,5.67,34.87,5.47,33.33,4.51,33.08,4.47,31.23,5.51,30.85,5.9,30.53,5.67,30,5.91,29.12,5.91,28.86,5.56,28.82,3.29,29.11,2.6,27.13,3.64,26.79,3.58],[29.24,2.56,29.44,2.4,29.75,2.6]],
  [[32.61,5.31,32.8,4.99,33.17,4.82,33.53,5.04,33.64,5.44,33.89,5.67,33.58,5.91,32.95,5.91,32.69,5.59]],
  [[33.96,3.14,34.02,2.83,34.26,2.61,36.31,1.36,36.41,.45,36.71,.08,37.63,.14,37.64,.35,37.38,.64,37.5,1.38,39.62,2.64,39.8,3.06,39.68,3.42,39.24,3.6,36.91,2.29,34.55,3.56,34.23,3.49]],
  [[36.39,3.29,36.4,3.04,36.65,2.73,36.96,2.67,37.29,2.84,37.41,3.34,37.35,5.31,37.48,5.48,37.68,5.48,37.69,5.11,37.87,4.81,39.47,3.91,40.03,3.46,40.12,3.01,40.04,1.02,40.29,.62,40.65,.52,41.02,.79,41.1,1.07,41.11,3.42,41.71,3.91,43.3,4.82,43.52,5.15,43.45,5.62,43.24,5.9,43.03,5.9,42.86,5.69,40.55,4.48,38.71,5.53,38.37,5.9,38.15,5.9,37.9,5.64,37.42,5.91,36.64,5.91,36.4,5.53]],
  [[40.07,5.36,40.22,5.02,40.65,4.81,41.01,5.03,41.15,5.42,41.38,5.67,41.08,5.91,40.4,5.91]],
  [[41.44,3.09,41.48,2.82,41.73,2.59,43.75,1.38,43.86,1.16,43.88,.42,44.09,.1,44.38,.08,45.09,.12,45.12,.35,44.89,.62,44.98,1.37,47.1,2.65,47.27,3.09,47.14,3.43,46.65,3.56,44.38,2.3,42.03,3.57,41.59,3.42]],
  [[43.84,4.45,43.85,3.07,44.04,2.78,44.33,2.66,44.71,2.78,44.91,3.05,44.85,5.28,44.98,5.48,45.19,5.44,45.19,5.08,45.35,4.8,47.31,3.67,47.59,3.16,47.57,.88,47.76,.62,48.06,.51,48.35,.62,48.59,1.02,48.55,3.19,48.67,3.51,49.18,3.91,50.73,4.78,50.97,5.02,51,5.2,50.84,5.77,50.54,5.91,50.35,5.69,49.43,5.25,48.3,4.53,47.99,4.48,46.19,5.53,45.84,5.9,45.63,5.9,45.35,5.63,44.89,5.91,44.13,5.91,43.86,5.56]],
  [[47.52,5.31,47.76,4.96,48.14,4.79,48.51,5.03,48.61,5.4,48.86,5.66,48.55,5.91,47.82,5.91]],
  [[48.9,3.09,48.95,2.82,49.2,2.59,51.23,1.36,51.35,1.1,51.37,.42,51.58,.09,52.38,.08,52.53,.1,52.61,.23,52.36,.62,52.47,1.37,54.57,2.65,54.74,3.11,54.6,3.44,54.12,3.56,51.85,2.3,49.5,3.57,49.04,3.41]],
  [[51.32,3.11,51.51,2.78,51.84,2.66,52.18,2.78,52.37,3.02,52.32,5.33,52.43,5.48,52.62,5.48,52.82,4.8,54.94,3.51,55.04,.87,55.29,.58,55.73,.56,55.99,.8,56.06,1.02,56.08,3.41,56.45,3.77,58.23,4.77,58.47,5.09,58.38,5.59,58.17,5.89,58.01,5.91,57.82,5.69,57.04,5.33,55.77,4.53,55.49,4.48,53.66,5.53,53.29,5.91,53.13,5.9,52.84,5.63,52.36,5.91,51.58,5.91,51.33,5.48]],
  [[55.03,5.31,55.16,5.01,55.44,4.81,55.63,4.8,55.99,5.05,56.09,5.42,56.3,5.68,56.02,5.91,55.34,5.91]],
  [[56.37,3.09,56.44,2.84,56.67,2.59,58.63,1.44,58.81,1.14,58.86,.41,59.06,.1,59.35,.08,59.95,.09,60.05,.18,59.83,.64,59.83,1.12,59.96,1.38,62.04,2.63,62.29,3.09,62,3.5,61.54,3.54,59.35,2.29,56.97,3.59,56.53,3.42]],
  [[58.8,5.43,58.81,3.04,59.04,2.74,59.4,2.65,59.68,2.8,59.85,3.05,59.83,5.33,60.17,5.66,59.83,5.91,59.05,5.91]],
  [[60.44,5.25,60.7,4.85,62.42,3.87,62.78,3.55,62.83,1.08,62.94,.81,63.16,.69,63.4,.82,63.51,1.08,63.58,3.56,63.94,3.89,65.66,4.86,65.91,5.23,65.73,5.51,65.4,5.5,63.19,4.3,62.93,4.36,60.99,5.5,60.66,5.53]],
  [[62.85,5.36,63.01,5.05,63.25,4.98,63.45,5.11,63.77,5.68,63.51,5.9,63.16,5.91]],
  [[64.22,3.06,64.52,2.69,66.45,1.52,66.6,1.32,66.66,.44,66.84,.11,67.3,.08,67.49,.21,67.26,.64,67.29,1.17,67.45,1.48,69.31,2.6,69.62,2.85,69.73,3.08,69.53,3.34,69.3,3.39,67.02,2.13,66.58,2.27,64.66,3.39,64.35,3.29]],
  [[66.62,5.38,66.64,3.07,66.77,2.87,66.98,2.81,67.29,3.06,67.3,5.34,67.59,5.66,67.27,5.91,66.9,5.91]],
  [[67.91,5.25,68.18,4.86,69.9,3.88,70.25,3.57,70.28,1.04,70.41,.8,70.63,.68,70.89,.82,71,1.04,71.05,3.56,71.41,3.88,73.13,4.86,73.38,5.25,73.19,5.51,72.87,5.5,70.66,4.3,70.4,4.36,68.46,5.5,68.13,5.53]],
  [[70.34,5.31,70.51,5.02,70.76,4.99,70.93,5.12,71.2,5.69,70.93,5.91,70.61,5.9]],
  [[71.69,3.06,72,2.68,73.91,1.53,74.1,1.27,74.11,.49,74.29,.13,74.77,.08,74.97,.23,74.75,.64,74.91,1.47,76.77,2.59,77.08,2.84,77.19,3.09,77,3.33,76.71,3.36,74.52,2.12,74.03,2.28,72.1,3.38,71.82,3.29]],
  [[74.08,5.33,74.12,3.05,74.49,2.8,74.67,2.92,74.8,3.22,74.77,5.33,75.04,5.67,74.74,5.9,74.34,5.9]],
  [[75.38,5.23,75.65,4.86,77.37,3.88,77.73,3.56,77.8,3.34,77.79,1.04,77.88,.8,78.08,.69,78.37,.82,78.45,1.07,78.43,3.26,78.54,3.57,78.88,3.88,80.6,4.86,80.85,5.23,80.66,5.51,80.34,5.5,78.13,4.27,75.93,5.5,75.61,5.52]],
  [[77.79,5.36,77.96,5.05,78.21,4.96,78.39,5.09,78.68,5.67,78.4,5.9,78.08,5.9]],
  [[79.17,3.09,79.47,2.68,81.44,1.49,81.59,1.17,81.58,.45,81.89,.08,82.31,.09,82.43,.19,82.24,.65,82.29,1.31,82.45,1.55,84.24,2.59,84.67,3.06,84.48,3.32,84.22,3.37,81.94,2.12,79.59,3.37,79.32,3.32]],
  [[81.56,5.38,81.56,3.2,81.73,2.87,81.92,2.81,82.19,2.99,82.27,3.22,82.26,5.38,82.49,5.68,82.18,5.9,81.84,5.91]],
  [[82.85,5.23,83.11,4.85,84.84,3.88,85.2,3.56,85.28,3.34,85.26,1.04,85.35,.81,85.6,.67,85.85,.8,85.94,1.04,85.99,3.56,86.36,3.88,88.07,4.86,88.32,5.23,88.18,5.48,87.88,5.51,85.59,4.27,83.4,5.49,83.06,5.51]],
  [[85.28,5.31,85.48,5,85.72,4.97,86.1,5.7,85.87,5.9,85.55,5.9]],
  [[86.65,3.04,86.94,2.68,88.89,1.5,89.03,1.31,89.08,.44,89.25,.11,89.71,.08,89.88,.21,89.69,.66,89.85,1.47,91.7,2.57,92.14,3.06,92.03,3.27,91.72,3.38,89.41,2.11,87.08,3.36,86.84,3.32]],
  [[89.05,5.36,89.07,3.11,89.23,2.87,89.43,2.8,89.72,3.14,89.71,5.33,89.96,5.67,89.65,5.9,89.31,5.9,89.08,5.6]],
  [[90.32,5.23,90.58,4.85,92.31,3.88,92.68,3.52,92.73,1.04,92.83,.79,93.07,.67,93.31,.79,93.41,1.04,93.46,3.56,93.83,3.87,95.55,4.85,95.82,5.23,95.65,5.48,95.41,5.53,93.09,4.27,90.74,5.52,90.48,5.48]],
  [[92.73,5.36,92.9,5.05,93.16,4.95,93.32,5.09,93.59,5.67,93.31,5.9,93.02,5.91]],
  [[94.12,3.04,94.41,2.68,96.36,1.5,96.54,1.19,96.54,.46,96.7,.12,97.18,.08,97.35,.21,97.16,.67,97.17,1.19,97.35,1.5,99.18,2.58,99.5,2.85,99.6,3.08,99.47,3.29,99.19,3.38,96.93,2.12,96.63,2.15,94.56,3.36,94.24,3.26]],
  [[96.51,5.33,96.52,3.21,96.64,2.92,96.9,2.8,97.2,3.16,97.17,5.31,97.41,5.67,97.1,5.91,96.76,5.9]],
  [[97.9,5.21,98.05,4.96,99.98,3.83,100.19,3.61,100.3,3.16,100.28,1.07,100.52,.84,100.67,.92,100.78,1.22,100.83,3.59,101.27,3.98,102.82,4.85,103.14,5.23,102.99,5.4,102.74,5.39,100.54,4.16,98.31,5.39,98.03,5.4]],
  [[100.31,5.33,100.42,5.13,100.64,5.12,100.92,5.55,100.9,5.68,100.7,5.89,100.55,5.9]],
  [[101.82,3.04,102.04,2.71,104,1.56,104.18,1.34,104.23,.41,104.38,.1,104.63,.08,104.81,.21,104.65,.66,104.67,1.19,104.8,1.51,105.32,1.9,106.87,2.77,107.04,3.06,106.95,3.23,106.74,3.26,104.67,2.07,104.37,2.01,102.15,3.24,101.92,3.23]],
  [[104.19,5.36,104.19,3.24,104.28,3,104.47,2.91,104.68,3.24,104.64,5.31,104.86,5.68,104.6,5.9,104.43,5.9,104.29,5.78]],
  [[105.49,5.21,105.61,4.97,107.46,3.91,107.8,3.57,107.84,1.24,107.97,.89,108.11,.81,108.33,1.09,108.32,3.19,108.41,3.58,108.75,3.92,110.51,4.91,110.75,5.21,110.66,5.34,110.33,5.39,108.11,4.18,107.35,4.51,105.85,5.41,105.59,5.39]],
  [[107.91,5.38,108.02,5.15,108.24,5.14,108.5,5.69,108.14,5.9]],
  [[109.19,3.04,109.54,2.67,111.44,1.51,111.59,1.13,111.62,.4,111.75,.1,111.92,.08,112.17,.19,112.05,.6,112.06,1.14,112.25,1.56,114.14,2.69,114.47,3.04,114.32,3.23,114.07,3.24,112.51,2.3,111.79,2.02,109.55,3.25,109.33,3.24]],
  [[111.56,5.43,111.6,3.24,111.66,3.02,111.84,2.94,111.99,3.03,112.06,3.26,112.05,5.33,112.22,5.65,111.98,5.89,111.82,5.91]],
  [[113.13,5.05,113.27,4.78,114.53,4.09,115.19,3.56,115.28,3.34,115.27,1.4,115.36,1.14,115.53,1.05,115.72,1.19,115.79,1.47,115.74,3.14,115.86,3.57,116.23,3.91,117.77,4.77,117.93,5.03,117.81,5.23,117.59,5.27,116.34,4.51,115.48,4.12,113.44,5.26,113.22,5.23]],
  [[115.38,5.61,115.58,5.41,115.89,5.63,115.6,5.86]],
  [[116.97,2.83,117.05,2.65,117.44,2.38,118.82,1.57,119,1.17,119,.44,119.21,.08,119.49,.09,119.57,.19,119.43,.64,119.47,1.18,119.64,1.56,121.22,2.5,121.45,2.81,121.37,2.98,121.11,3.01,119.56,2.1,119.21,2.02,118.87,2.1,117.34,3.01,117.08,2.99]],
  [[118.96,3.77,119.19,3.43,119.34,3.48,119.46,3.69,119.46,5.36,119.64,5.63,119.34,5.91,119.18,5.89,118.99,5.56]],
  [[120.9,.59,121.23,.09,121.96,.08,122.07,.17,121.99,.38,121.38,.72,121.06,.77]],
  [[120.92,4.85,121.05,4.58,122.22,3.91,122.63,3.56,122.72,3.34,122.71,1.65,122.9,1.47,123.11,1.6,123.18,1.83,123.16,3.36,123.28,3.58,123.47,3.81,124.81,4.59,124.94,4.83,124.81,5.01,124.57,5.01,122.95,4.12,121.2,5.06,121,5.02]],
  [[124.03,.28,124.14,.09,124.81,.09,124.94,.65,124.66,.81,124.1,.46]],
  [[124.8,2.53,124.9,2.35,126.2,1.56,126.37,1.32,126.37,.61,126.49,.23,126.58,.09,126.86,.08,126.99,.21,126.85,.61,126.97,1.45,127.3,1.75,128.29,2.3,128.47,2.58,128.39,2.78,128.18,2.82,126.68,2.02,126.32,2.11,125.11,2.81,124.9,2.76]],
  [[126.37,4.3,126.55,3.88,126.7,3.86,126.86,4.03,126.86,5.28,127.04,5.63,126.78,5.91,126.59,5.89,126.39,5.56]],
  [[128.67,4.37,128.76,4.19,130.01,3.34,130.11,1.88,130.34,1.67,130.57,1.87,130.57,2.97,130.69,3.33,131.9,4.16,132,4.35,131.9,4.53,131.63,4.53,130.37,3.9,130.14,3.93,129.06,4.55,128.76,4.51]],
  [[128.73,.36,128.88,.09,129.36,.09,129.48,.2,129.43,.32,129,.55,128.81,.51]],
  [[131.43,.29,131.55,.09,131.98,.09,132.09,.21,132.03,.42,131.78,.56,131.54,.47]],
  [[132.6,2.35,132.96,1.96,133.64,1.53,133.81,1.14,133.81,.43,133.96,.1,134.13,.08,134.3,.09,134.37,.21,134.27,.66,134.35,1.36,134.61,1.69,135.13,1.97,135.5,2.35,135.41,2.52,135.19,2.57,134.05,2,132.92,2.57,132.69,2.52]],
  [[133.77,4.68,133.95,4.28,134.26,4.41,134.28,5.33,134.42,5.61,134.15,5.91,133.99,5.89,133.81,5.58]],
  [[136.47,4.38,136.58,4.19,137.43,3.55,137.52,2.61,137.61,2.41,137.76,2.35,137.9,2.43,137.99,2.69,137.95,3.14,138.08,3.57,138.89,4.17,139.02,4.4,138.93,4.55,138.7,4.59,137.94,4.15,137.68,4.12,136.83,4.58,136.58,4.56]],
  [[140.39,2.38,140.49,2.19,141.12,1.69,141.24,.87,141.45,.68,141.69,.86,141.69,1.44,141.84,1.75,142.41,2.16,142.5,2.33,142.27,2.58,141.57,2.25,140.69,2.58,140.46,2.52]],
  [[144.27,4.15,144.83,3.57,144.98,2.87,145.15,2.76,145.35,2.88,145.5,3.59,146.03,4.15,145.79,4.36,145.16,4.13,144.55,4.37]],
  [[148.2,5.51,148.58,5.01,148.67,4.62,148.89,4.51,149.06,4.62,149.15,5.04,149.6,5.61,149.35,5.91,148.92,5.62,148.46,5.91,148.29,5.79]],
  [[152.1,3.79,152.37,3.22,152.53,3.12,152.72,3.23,153.04,3.77,152.95,3.93,152.75,3.98,152.28,3.97]],
  [[155.9,2.61,156.1,2.23,156.26,2.15,156.47,2.26,156.67,2.61,156.54,2.85,156.26,2.92,155.99,2.81]]
];
// The letters, Corsair's wordmark: a round geometric capital, its stroke 0.42 mm, the letters'
// centre lines 2.4 mm tall (2.82 with the stroke) and each where the picture has it (sheet x).
const WORDMARK = {stroke: .42, base: 142.37, height: 2.4, letters: [
  // C: a circle open on the right; O: a circle
  [arc(173.83, 143.57, 1.2, 1.2, 48, 312)],
  [ring(178.68, 143.57, 1.2)],
  ...[[182.93, 183.85, 184.53], [200.49, 201.45, 202.29]].map(([stem, bowl, leg]) =>
    [[stem, 142.37, stem, 144.77, bowl, 144.77, ...arc(bowl, 144.13, .64, .64, 90, -90), stem, 143.49], [bowl - .1, 143.49, leg, 142.37]]),
  [[...arc(188.37, 144.19, .78, .58, 25, 270), ...arc(188.37, 142.95, .8, .58, 90, -155)]],
  [[192.01, 142.37, 193.11, 144.77, 194.22, 142.37], [192.34, 143.1, 193.88, 143.1]],
  [[197.25, 142.37, 197.25, 144.77]],
]};
const BAR_MIDDLE = (SLOT[0] + SLOT[2]) / 2;
// A line of sheet points as a stroke `width` wide with round ends and joins, at height h: a
// strip a segment and a disc at every point.
function roundStrokes(s, points, width, h, uvOf) {
  const r = width / 2, at = (x, y) => top(x, y, h), uv = list => ({uv: list.map(([x, y]) => uvOf(x, y))});
  for (let i = 0; i + 1 < points.length; i += 2) {
    const [x, y] = [points[i], points[i + 1]], disc = Array.from({length: 10}, (_, k) => [x + r * Math.cos(k * Math.PI / 5), y + r * Math.sin(k * Math.PI / 5)]);
    disc.forEach((p, k) => { const q = disc[(k + 1) % 10]; tri(s, at(x, y), at(...p), at(...q), UP, uv([[x, y], p, q])); });
    if (i + 3 >= points.length) continue;
    const [bx, by] = [points[i + 2], points[i + 3]], len = Math.hypot(bx - x, by - y) || 1, nx = -(by - y) / len * r, ny = (bx - x) / len * r;
    const c = [[x - nx, y - ny], [bx - nx, by - ny], [bx + nx, by + ny], [x + nx, y + ny]];
    quad(s, ...c.map(p => at(...p)), UP, uv(c));
  }
}

// ---- its sockets ----------------------------------------------------------------------------
// In the back face (sheet section 8, from Corsair's manual and a review's
// photo): two USB-C side by side in a trapezoid recess low in the back, at
// the middle of the back edge (x about 215 to 245, give or take 10 mm), the
// cables leaving straight back; one more, the pass-through, near the deck end
// (x about 350 to 360). Sheet x, heights over the desk; the heights and the
// recess's shape are estimates.
const PORTS = {recess: {bottom: [209, 251], top: [214, 246], h: [1.6, 8.5]}, sockets: [222, 238], pass: 355, h: 5};
// Corsair ships two braided black cables, but the PC sees one hub
// (KEYBOARD_USB) with the keyboard and the deck behind it, so one cable is
// drawn: from the right-hand socket of the two (which of the two it is, is
// not known), its plug always seated there.
const CABLE_AT = PORTS.sockets[1];
// From the back face to the end of the plug's boot (usbCPlug's length).
export const KEYBOARD_PLUG_REACH = 28.3;
// The recess and the three openings, a hair proud of the back face so they
// need no cut in it: the recess dark, each opening a steel lip round a black hole.
function backPorts(T, parts) {
  const tone = hex => { const c = new T.Color(hex); return [c.r, c.g, c.b]; };
  const recess = tone(0x0b0b0c), hole = tone(0x040405), lip = tone(0x8d949a), OUT = [0, 0, -1];
  const at = (x, h, out) => [x - W / 2, h, -D / 2 - out];
  const {bottom, top: up, h: [h0, h1]} = PORTS.recess;
  quad(parts.plastic, at(bottom[0], h0, .3), at(bottom[1], h0, .3), at(up[1], h1, .3), at(up[0], h1, .3), OUT, {color: same(recess)});
  for (const x of [...PORTS.sockets, PORTS.pass]) {
    // A USB-C opening: 8.34 x 2.56 mm, its shell's lip about a quarter of a millimetre round it.
    const outer = roundRect(x - 4.45, PORTS.h - 1.53, x + 4.45, PORTS.h + 1.53, 1.5), inner = roundRect(x - 4.17, PORTS.h - 1.28, x + 4.17, PORTS.h + 1.28, 1.25);
    outer.forEach((p, i) => {
      const q = outer[(i + 1) % outer.length], a = inner[i], b = inner[(i + 1) % inner.length];
      quad(parts.metal, at(p[0], p[1], .6), at(q[0], q[1], .6), at(b[0], b[1], .6), at(a[0], a[1], .6), OUT, {color: same(lip)});
      tri(parts.plastic, at(x, PORTS.h, .5), at(a[0], a[1], .5), at(b[0], b[1], .5), OUT, {color: same(hole, 3)});
    });
  }
}

// ---- the model -----------------------------------------------------------------------------
export function createCaseKeyboard(T, {print, faces, strip} = {}) {
  const root = new T.Group(); root.name = 'GALLEON 100 SD';
  root.userData = {units: 'mm', dimensions: KEYBOARD_DIMENSIONS,
    accuracy: 'plan traced from Corsair\'s top view at the official width (about 0.5 %); heights from review measurements and photos, about 2 mm'};
  root.position.fromArray(KEYBOARD_POSE.position); root.rotation.y = KEYBOARD_POSE.rotationY * Math.PI / 180;
  const light = lightTexture(T, KEYS.length, 1, T.NearestFilter), bar = lightTexture(T, BAR_TEXELS, 1, T.LinearFilter);
  const deckKeys = lightTexture(T, 12, 1, T.NearestFilter), rings = lightTexture(T, RING_TEXELS, 2, T.LinearFilter);
  rings.texture.wrapS = T.RepeatWrapping;
  const legends = typeof print === 'function' ? print(KEYBOARD_PRINT) : null;
  if (legends) legends.channel = 1;               // read through the print's own coordinates, not the light's
  // which keys have a picture to show: one texel a key, laid out as `faces` is
  const shown = lightTexture(T, KEYBOARD_FACES.columns, KEYBOARD_FACES.rows, T.NearestFilter);
  shown.data.fill(0); shown.texture.colorSpace = T.NoColorSpace; shown.texture.channel = 1;
  if (faces) Object.assign(faces, {channel: 1, colorSpace: T.SRGBColorSpace});
  if (strip) strip.colorSpace = T.SRGBColorSpace;
  const tint = hex => { const c = new T.Color(hex); return [c.r, c.g, c.b]; };
  const C = {aluminium: tint(0x2c2c2f), plastic: tint(0x19191b), floor: tint(0x101012), capTop: tint(0x202022), capSide: tint(0x19191b),
    slot: tint(0x17161a), knob: tint(0x29292a), knobDark: tint(0x1f1f20), knobTop: tint(0x8a8a8e)};
  const m = {
    // the aluminium top case and the dials' knobs: anodised black, a satin metal
    metal: new T.MeshStandardMaterial({vertexColors: true, roughness: .42, metalness: .8}),
    // the bottom case, the wells' floors, the caps: matte black plastics
    plastic: new T.MeshStandardMaterial({vertexColors: true, roughness: .68, metalness: 0}),
    // a legend: milky where no light is behind it, the key's colour where there is
    legends: new T.MeshStandardMaterial({color: 0x77777c, roughness: .8, metalness: 0, emissive: 0xffffff, emissiveMap: light.texture,
      emissiveIntensity: LEGEND_GAIN, alphaMap: legends, transparent: Boolean(legends), depthWrite: false, polygonOffset: true,
      polygonOffsetFactor: -3, polygonOffsetUnits: -3}),
    // the FN layer's marks on the caps' fronts: white print, lit by the room and never by the keys
    sides: legends ? new T.MeshStandardMaterial({color: 0xb4b4b9, roughness: .7, metalness: 0, alphaMap: legends, transparent: true, depthWrite: false,
      polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -3}) : null,
    // the light on the caps' sides, added to them
    skirts: new T.MeshBasicMaterial({map: light.texture, vertexColors: true, color: new T.Color(SKIRT_GAIN, SKIRT_GAIN, SKIRT_GAIN),
      transparent: true, depthWrite: false, blending: T.AdditiveBlending, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2}),
    // the bar's printed marks and letters: faint when unlit
    bar: new T.MeshStandardMaterial({color: 0x34343a, roughness: .6, metalness: 0, emissive: 0xffffff, emissiveMap: bar.texture, emissiveIntensity: BAR_GAIN}),
    glass: new T.MeshStandardMaterial({color: 0x0c0d10, roughness: .08, metalness: 0}),
    // the deck's screen: the app's picture of it when the page has one
    lcd: new T.MeshStandardMaterial({color: 0x101216, roughness: .1, metalness: 0, emissive: strip ? 0xffffff : 0x9fb0d0, emissiveMap: strip ?? null,
      emissiveIntensity: 0}),
    rings: new T.MeshStandardMaterial({color: 0x6c6c70, roughness: .5, metalness: 0, emissive: 0xffffff, emissiveMap: rings.texture, emissiveIntensity: RING_GAIN}),
  };
  const parts = Object.fromEntries(Object.keys(m).map(name => [name, soup()]));
  // a deck key: its colour glowing in a clear, glossy cushion; and over it, where
  // the page has one, its picture
  const gel = {color: 0x050506, roughness: .13, metalness: 0, emissive: 0xffffff};
  m.deck = new T.MeshStandardMaterial({...gel, emissiveMap: deckKeys.texture, emissiveIntensity: DECK_GAIN});
  m.faces = faces ? new T.MeshStandardMaterial({...gel, emissiveMap: faces, emissiveIntensity: FACE_GAIN, alphaMap: shown.texture, alphaTest: .5,
    polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1}) : null;
  Object.entries(m).forEach(([name, material]) => { if (material) material.name = `keyboard ${name}`; });

  // -- the case: the top face with its wells, the bar's slot and the deck's
  // window cut out; the bevel round it; the sides down to the bottom case
  const edge = outline();
  const bevelAt = p => BEVEL - (BEVEL - BEVEL_TIGHT) * smooth((p.x - SHOULDER.x[0]) / (SHOULDER.x[1] - SHOULDER.x[0]))
    * smooth((p.y - SHOULDER.y[0]) / (SHOULDER.y[1] - SHOULDER.y[0]));
  const inner = edge.map(p => { const b = bevelAt(p); return [p.x - p.nx * b, p.y - p.ny * b]; });
  const outer = edge.map(p => [p.x, Math.max(p.y, LIP)]), full = edge.map(p => [p.x, p.y]);
  const flat = (x, y, h) => [x - W / 2, h, D / 2 - y];           // a point at a height over the desk
  const wells = WELLS.map(([x0, y0, x1, y1]) => roundRect(x0, y0, x1, y1, 1.6)), slot = roundRect(...SLOT, 2.6), glass = glassLoop();
  plate(T, parts.metal, inner, [...wells, ARROWS, slot, glass], 0, C.aluminium);
  edge.forEach((p, i) => {
    const j = (i + 1) % edge.length, facing = [p.nx, .6, -p.ny];
    quad(parts.metal, top(...inner[i]), top(...inner[j]), top(...outer[j], -BEVEL_DROP), top(...outer[i], -BEVEL_DROP), facing, {color: same(C.aluminium)});
    quad(parts.metal, top(...outer[i], -BEVEL_DROP), top(...outer[j], -BEVEL_DROP), flat(...outer[j], SEAM), flat(...outer[i], SEAM), [p.nx, 0, -p.ny], {color: same(C.aluminium)});
    // the bottom case: its lip ahead of the top case, its side, the round under it
    quad(parts.plastic, flat(...outer[i], SEAM), flat(...outer[j], SEAM), flat(...full[j], SEAM - .6), flat(...full[i], SEAM - .6), UP, {color: same(C.plastic)});
    quad(parts.plastic, flat(...full[i], SEAM - .6), flat(...full[j], SEAM - .6), flat(...full[j], 1.4), flat(...full[i], 1.4), [p.nx, 0, -p.ny], {color: same(C.plastic)});
    const tuck = q => [q.x - q.nx * 1.4, q.y - q.ny * 1.4];
    quad(parts.plastic, flat(...full[i], 1.4), flat(...full[j], 1.4), flat(...tuck(edge[j]), 0), flat(...tuck(p), 0), [p.nx, -.6, -p.ny], {color: same(C.plastic)});
  });
  for (const well of [...wells, ARROWS]) {
    wall(parts.metal, well, 0, -WELL_DEPTH, true, C.aluminium);
    plate(T, parts.plastic, well, [], -WELL_DEPTH, C.floor);
  }
  wall(parts.metal, slot, 0, -SLOT_DEPTH, true, C.aluminium);
  plate(T, parts.plastic, slot, [], -SLOT_DEPTH, C.slot);
  wall(parts.metal, glass, 0, -GLASS.drop, true, C.aluminium);
  plate(T, parts.glass, glass, [], -GLASS.drop);

  // -- the keys: a cap each, its legend, the light on its sides
  KEYS.forEach((key, i) => {
    const {x0, x1, y0, y1, tx0, tx1, ty0, ty1, hf, hb} = capOf(key);
    const rise = y => hf + (hb - hf) * (y - ty0) / (ty1 - ty0);
    const foot = roundRect(x0, y0, x1, y1, CAP.round), face = roundRect(tx0, ty0, tx1, ty1, CAP.topRound);
    const mid = [key.x, key.y];
    foot.forEach((p, n) => {
      const q = foot[(n + 1) % foot.length], a = face[n], b = face[(n + 1) % face.length];
      const out = [(p[0] + q[0]) / 2 - mid[0], .4, -((p[1] + q[1]) / 2 - mid[1])];
      quad(parts.plastic, top(a[0], a[1], rise(a[1])), top(b[0], b[1], rise(b[1])), top(q[0], q[1], CAP.bottom), top(p[0], p[1], CAP.bottom), out, {color: same(C.capSide)});
    });
    fan(parts.plastic, face, rise, C.capTop);
    const u = [(i + .5) / KEYS.length, .5];
    // the legend on the back part of the cap's top, centred across it
    const lb = bounds(TOP_ART[i]), line = ty1 - LEGEND_LINE[key.row], edge = .15;
    const lx0 = lb.x0 - edge, lx1 = lb.x1 + edge, ly0 = lb.y0 - edge, ly1 = lb.y1 + edge;
    const onTop = (x, y) => top(key.x + x, line + y, rise(line + y) + .05), printed = (x, y) => printUv(i, TOP_SCALE, x, y);
    quad(parts.legends, onTop(lx0, ly0), onTop(lx1, ly0), onTop(lx1, ly1), onTop(lx0, ly1), UP,
      {uv: same(u), uv1: [printed(lx0, ly0), printed(lx1, ly0), printed(lx1, ly1), printed(lx0, ly1)]});
    // its FN mark on the cap's front, SIDE_AT of the way up from the foot, standing on that face
    const side = SIDE_INDEX.get(key.name);
    if (side !== undefined && m.sides) {
      const sb = bounds(SIDE_ART[side]), j = KEYS.length + side, sy = ty0 - y0, sh = rise(ty0) - CAP.bottom, len = Math.hypot(sy, sh);
      const up = [sy / len, sh / len], off = [-sh / len, sy / len], c = [y0 + up[0] * len * SIDE_AT[key.row], CAP.bottom + up[1] * len * SIDE_AT[key.row]];
      const onFront = (x, s) => top(key.x + x, c[0] + up[0] * s + off[0] * .04, c[1] + up[1] * s + off[1] * .04), fronted = (x, s) => printUv(j, SIDE_SCALE, x, s);
      const sx0 = sb.x0 - edge, sx1 = sb.x1 + edge, ss0 = sb.y0 - edge, ss1 = sb.y1 + edge, facing = [0, off[0] * SIN + off[1] * COS, off[1] * SIN - off[0] * COS];
      quad(parts.sides, onFront(sx0, ss0), onFront(sx1, ss0), onFront(sx1, ss1), onFront(sx0, ss1), facing,
        {uv1: [fronted(sx0, ss0), fronted(sx1, ss0), fronted(sx1, ss1), fronted(sx0, ss1)]});
    }
    // the light on its sides: full at the foot, none at the top
    const r = CAP.round, rt = CAP.topRound, part = (a, b) => a.map((v, n) => v + (b[n] - v) * SKIRT_REACH);
    const glow = (a, b, c, d, facing, strength) =>
      quad(parts.skirts, a, b, part(b, c), part(a, d), facing, {uv: same(u), color: [same(strength, 3), same(strength, 3), [0, 0, 0], [0, 0, 0]]});
    glow(top(x0 + r, y0 - .06, CAP.bottom), top(x1 - r, y0 - .06, CAP.bottom), top(tx1 - rt, ty0 - .06, rise(ty0)), top(tx0 + rt, ty0 - .06, rise(ty0)), [0, .4, 1], SKIRT.front);
    glow(top(x1 - r, y1 + .06, CAP.bottom), top(x0 + r, y1 + .06, CAP.bottom), top(tx0 + rt, ty1 + .06, rise(ty1)), top(tx1 - rt, ty1 + .06, rise(ty1)), [0, .4, -1], SKIRT.back);
    glow(top(x0 - .06, y1 - r, CAP.bottom), top(x0 - .06, y0 + r, CAP.bottom), top(tx0 - .06, ty0 + rt, rise(ty0)), top(tx0 - .06, ty1 - rt, rise(ty1)), [-1, .4, 0], SKIRT.side);
    glow(top(x1 + .06, y0 + r, CAP.bottom), top(x1 + .06, y1 - r, CAP.bottom), top(tx1 + .06, ty1 - rt, rise(ty1)), top(tx1 + .06, ty0 + rt, rise(ty0)), [1, .4, 0], SKIRT.side);
  });

  // -- the bar: its marks and letters, lit along their length by the bar's light
  const along = (x) => [(x - SLOT[0]) / (SLOT[2] - SLOT[0]), .5], printH = -SLOT_DEPTH + .05;
  for (const side of [1, -1]) for (const [outline, ...holes] of BAR_PRINT) {
    const sheet = flat => Array.from({length: flat.length / 2}, (_, k) => [BAR_MIDDLE + side * (SLOT[0] + flat[2 * k] - BAR_MIDDLE), SLOT[1] + flat[2 * k + 1]]);
    plate(T, parts.bar, sheet(outline), holes.map(sheet), printH, null, along);
  }
  for (const letter of WORDMARK.letters) for (const line of letter) roundStrokes(parts.bar, line, WORDMARK.stroke, printH, along);

  // -- the deck: the screen's strip, twelve keys, two dials with their rings
  const glassTop = -GLASS.drop;
  plate(T, parts.lcd, roundRect(...STRIP, .6), [], glassTop + .04, null,
    (x, y) => [(x - STRIP[0]) / (STRIP[2] - STRIP[0]), (y - STRIP[1]) / (STRIP[3] - STRIP[1])]);
  DIALS.forEach(([cx, cy], e) => {
    const n = 48, at = (r, i) => [cx + r * Math.sin(2 * Math.PI * i / n), cy + r * Math.cos(2 * Math.PI * i / n)];   // clockwise from the back, seen from above
    const collar = glassTop + DIAL.collar, head = glassTop + DIAL.height, v = (e + .5) / 2;
    for (let i = 0; i < n; i++) {
      const out = [Math.sin(2 * Math.PI * (i + .5) / n), 0, -Math.cos(2 * Math.PI * (i + .5) / n)], ring = {uv: [[i / n, v], [(i + 1) / n, v], [(i + 1) / n, v], [i / n, v]]};
      // the collar the ring's light shows through: its top and its outer wall
      quad(parts.rings, top(...at(DIAL.body, i), collar), top(...at(DIAL.body, i + 1), collar), top(...at(DIAL.ring, i + 1), collar), top(...at(DIAL.ring, i), collar), UP, ring);
      quad(parts.rings, top(...at(DIAL.ring, i), collar), top(...at(DIAL.ring, i + 1), collar), top(...at(DIAL.ring, i + 1), glassTop), top(...at(DIAL.ring, i), glassTop), out, ring);
      // the knob: knurled sides, a chamfer, a spun top
      const side = i % 2 ? C.knob : C.knobDark;
      quad(parts.metal, top(...at(DIAL.body, i), head - 1), top(...at(DIAL.body, i + 1), head - 1), top(...at(DIAL.body, i + 1), collar), top(...at(DIAL.body, i), collar), out, {color: same(side)});
      quad(parts.metal, top(...at(DIAL.topR, i), head), top(...at(DIAL.topR, i + 1), head), top(...at(DIAL.body, i + 1), head - 1), top(...at(DIAL.body, i), head - 1), [out[0], 1, out[2]], {color: same(C.knob)});
      tri(parts.metal, top(cx, cy, head), top(...at(DIAL.topR, i), head), top(...at(DIAL.topR, i + 1), head), UP, {color: same(C.knobTop, 3)});
    }
  });

  backPorts(T, parts);
  const caps = pillows(T);
  for (const name of ['deck', 'faces']) {
    if (!m[name]) continue;
    const mesh = new T.Mesh(caps.geometry, m[name]);
    mesh.name = m[name].name; mesh.receiveShadow = true;
    root.add(mesh);
  }
  for (const [name, s] of Object.entries(parts)) {
    if (!s.position.length) continue;
    const mesh = new T.Mesh(toGeometry(T, s), m[name]);
    mesh.name = m[name].name; mesh.receiveShadow = true; mesh.castShadow = name === 'metal' || name === 'plastic';
    if (name === 'legends' || name === 'sides' || name === 'skirts') mesh.renderOrder = 1;
    root.add(mesh);
  }
  const cableMaterial = new T.MeshStandardMaterial({color: 0x101113, roughness: .7, metalness: 0}); cableMaterial.name = 'keyboard cable';
  // The cable's plug in the back, always seated; setKeyboardCable runs the cable on.
  const steel = new T.MeshStandardMaterial({color: 0x9aa2a8, roughness: .35, metalness: .85}); steel.name = 'keyboard plug steel';
  root.add(seat(T, usbCPlug(T, cableMaterial, steel), [CABLE_AT - W / 2, PORTS.h, -D / 2], [0, 0, -1]));
  const cable = new T.Group(); cable.name = 'GALLEON 100 SD cable';
  return {root, cable, cableMaterial, steel, light, bar, deck: {keys: deckKeys, rings, shown, faces: m.faces, caps}, lcd: m.lcd, strip: strip ?? null,
    live: false, deckLive: false};
}

// The lights, by their ids in the frame (`lights`: the page's Map of id ->
// light): the keys by the names in the layout's `keys`, the bar by the slots in
// its `bar`, the deck's keys by its `grid`, the rings four LEDs a dial. A light
// that is missing, miscounted or not live leaves its part unlit; so does a key
// the layout does not name. Returns whether the keyboard's own light is live:
// sent, and naming at least one key drawn here.
export function paintCaseKeyboard(T, view, lights) {
  const kb = lights?.get?.('keyboard'), keys = lights?.get?.('deck-keys'), rings = lights?.get?.('deck-rings');
  const sent = isLive(kb, kb?.led_count ?? -1) && Array.isArray(kb.keys) && kb.keys.length === kb.colors.length;
  const slot = sent ? new Map(kb.keys.map((name, i) => [name, i])) : null;
  const live = sent && KEYBOARD_KEYS.some(name => slot.has(name));
  KEYBOARD_KEYS.forEach((name, i) => texel(view.light.data, i * 4, [live && slot.has(name) ? kb.colors[slot.get(name)] : null]));
  const barSlots = sent && Array.isArray(kb.bar) && kb.bar.length === KEYBOARD_BAR
    && kb.bar.every(s => Number.isInteger(s) && s >= 0 && s < kb.colors.length) ? kb.bar : null;
  const blocks = barSlots ? barSlots.map(s => kb.colors[s]) : [];
  BAR_PLAN.forEach((weights, i) => texel(view.bar.data, i * 4, blocks, weights));
  const grid = keys?.grid, deckLive = isLive(keys, 12) && grid?.columns === 3 && grid?.rows === 4 && grid?.order === 'row-major';
  for (let k = 0; k < 12; k++) texel(view.deck.keys.data, k * 4, [deckLive ? keys.colors[k] : null]);
  const ringsLive = isLive(rings, 2 * RING_LEDS);
  for (let e = 0; e < 2; e++) {
    const leds = ringsLive ? rings.colors.slice(e * RING_LEDS, (e + 1) * RING_LEDS) : [];
    RING_PLAN.forEach((weights, i) => texel(view.deck.rings.data, (e * RING_TEXELS + i) * 4, leds, weights));
  }
  for (const part of [view.light, view.bar, view.deck.keys, view.deck.rings]) part.texture.needsUpdate = true;
  if (view.lcd && !view.strip) view.lcd.emissiveIntensity = deckLive ? LCD_ON : 0;      // no picture of the screen: a faint backlight
  view.live = live; view.deckLive = deckLive;
  return live;
}

// Where each of its lights shows on the drawing, by the lights' layout (`devices`: the
// page's Map of id -> its entry in the layout), picked as paintCaseKeyboard picks them:
// {keyboard, 'deck-keys', 'deck-rings'}, each of those the layout describes as it paints
// them, a list for each single light, in its own order, of its spots ({of: the
// keyboard's root, at: a point in its frame}). A key the drawing has shows at the middle
// of its cap's top (its light under the cap lights the legend and the sides round it);
// a block of the bar at its middle on the slot's floor; a deck key at the top of its
// cushion; a dial's light on its collar, round it as the owner sees the knob. A slot no
// drawn key and no block is lit by has none. Only read: nothing on the page changes.
export function keyboardLightSpots(view, devices) {
  const kb = devices?.get?.('keyboard'), keys = devices?.get?.('deck-keys'), rings = devices?.get?.('deck-rings'), out = {};
  const at = point => ({of: view.root, at: point});
  if (kb && Number.isInteger(kb.led_count) && kb.led_count >= 0 && Array.isArray(kb.keys) && kb.keys.length === kb.led_count) {
    const slot = new Map(kb.keys.map((name, i) => [name, i])), lights = Array.from({length: kb.led_count}, () => []);
    KEYS.forEach(key => {
      if (!slot.has(key.name)) return;
      const {tx0, tx1, ty0, ty1, hf, hb} = capOf(key);
      lights[slot.get(key.name)].push(at(top((tx0 + tx1) / 2, (ty0 + ty1) / 2, (hf + hb) / 2)));
    });
    if (Array.isArray(kb.bar) && kb.bar.length === KEYBOARD_BAR && kb.bar.every(s => Number.isInteger(s) && s >= 0 && s < kb.led_count))
      kb.bar.forEach((s, j) => lights[s].push(at(top(SLOT[0] + (j + .5) / KEYBOARD_BAR * (SLOT[2] - SLOT[0]), (SLOT[1] + SLOT[3]) / 2, -SLOT_DEPTH))));
    out.keyboard = lights;
  }
  const grid = keys?.grid;
  if (keys?.led_count === 12 && grid?.columns === 3 && grid?.rows === 4 && grid?.order === 'row-major')
    out['deck-keys'] = Array.from({length: 12}, (_, k) => [at(top(DECK_X[k % 3], DECK_Y[Math.floor(k / 3)], -GLASS.drop + PILLOW_TOP))]);
  if (rings?.led_count === 2 * RING_LEDS) {
    const r = (DIAL.body + DIAL.ring) / 2, h = -GLASS.drop + DIAL.collar;
    out['deck-rings'] = Array.from({length: 2 * RING_LEDS}, (_, i) => {
      const [cx, cy] = DIALS[Math.floor(i / RING_LEDS)], a = 2 * Math.PI * RING_AT[i % RING_LEDS];
      return [at(top(cx + r * Math.sin(a), cy + r * Math.cos(a), h))];
    });
  }
  return out;
}

// Where the deck's pictures are, for whoever asks where the screens stand (case-lights.js,
// screenPlaces): {'deck-screen', 'deck-key-0' to 'deck-key-11'}, each {of: the keyboard's
// root, grid: its picture's four corners in that frame, [[top left, top right], [bottom
// left, bottom right]] as the owner sees it upright (its top toward the dials)}. The
// screen's is its strip on the glass; a key's the square its picture is spread over, at
// the top of its cushion (the picture itself is drawn down over the dome). Only read.
export function keyboardScreens(view) {
  const at = (x0, y0, x1, y1, h) => ({of: view.root, round: false, pixels: null, grid: [[top(x0, y1, h), top(x1, y1, h)], [top(x0, y0, h), top(x1, y0, h)]]});
  const out = {'deck-screen': at(...STRIP, -GLASS.drop + .04)};
  DECK_Y.forEach((cy, row) => DECK_X.forEach((cx, col) => {
    out[`deck-key-${row * 3 + col}`] = at(cx - PILLOW_HALF, cy - PILLOW_HALF, cx + PILLOW_HALF, cy + PILLOW_HALF, -GLASS.drop + PILLOW_TOP);
  }));
  return out;
}

// The deck's pictures, as the page last drew them into the textures it handed
// over: `shown` says which of the twelve keys have one (the others keep the
// stream's colour), `level` how bright the deck is set (0 to 1), `strip`
// whether the screen has a picture. Missing or miscounted: no pictures.
export function paintKeyboardDeck(T, view, {shown, level = 1, strip = false} = {}) {
  const has = Array.isArray(shown) && shown.length === 12 ? shown : [], k = Number.isFinite(level) ? Math.min(1, Math.max(0, level)) : 1;
  const {columns, rows} = KEYBOARD_FACES, mask = view.deck.shown;
  for (let key = 0; key < 12; key++) {
    const col = key % columns, row = Math.floor(key / columns), at = ((rows - 1 - row) * columns + col) * 4;
    mask.data[at] = mask.data[at + 1] = mask.data[at + 2] = has[key] && view.deck.faces ? 255 : 0;
  }
  mask.texture.needsUpdate = true;
  if (view.deck.faces) view.deck.faces.emissiveIntensity = FACE_GAIN * k;
  if (view.lcd && view.strip) view.lcd.emissiveIntensity = strip ? STRIP_GAIN * k : 0;
}

// A deck cap under a finger: `amount` from 0 (at rest) to 1 (fully down) squashes
// cap `key` (0 to 11) toward the glass, as the soft caps give on the real deck.
// Only a look: the page calls it for a tap it has sent on, never for a key event.
const SQUASH = .38;
export function pressKeyboardDeck(T, view, key, amount) {
  const caps = view?.deck?.caps;
  if (!caps || !Number.isInteger(key) || key < 0 || key > 11) return;
  const a = Number.isFinite(amount) ? Math.min(1, Math.max(0, amount)) : 0;
  if (caps.down[key] === a) return;
  caps.down[key] = a;
  const p = caps.geometry.attributes.position, keep = 1 - SQUASH * a, from = key * caps.each * 3, to = (key + 1) * caps.each * 3;
  for (let i = from; i < to; i++)
    p.array[i] = caps.foot[i] + (caps.rest[i] - caps.foot[i]) * keep;
  // Only this cap moved and no triangle joins two caps, so only its normals
  // change: three.js works them out on a view of its own points and triangles
  // (the same sums in the same order as over the whole shape), and only its
  // stretch of each buffer goes to the graphics card again.
  (caps.one[key] ??= capShape(T, caps, key)).computeVertexNormals();
  for (const attribute of [p, caps.geometry.attributes.normal]) { attribute.addUpdateRange(from, to - from); attribute.needsUpdate = true; }
}

// What a tap landed on, from a ray's hit on the keyboard (`hit.point`, in the
// scene): {key: 0 to 11} for a deck cap, {dial: 'left' | 'right'} for a knob or
// its ring, null for anything else. Places only: it says nothing of what a key
// shows or does.
export function keyboardDeckPart(view, hit) {
  if (!view?.root || !hit?.point?.clone) return null;
  const local = view.root.worldToLocal(hit.point.clone()), x = local.x + W / 2, y = (D / 2 - local.z) / COS;
  for (let e = 0; e < DIALS.length; e++)
    if (Math.hypot(x - DIALS[e][0], y - DIALS[e][1]) <= DIAL.ring + 1) return {dial: e ? 'right' : 'left'};
  for (let row = 0; row < DECK_Y.length; row++) for (let col = 0; col < DECK_X.length; col++)
    if (Math.abs(x - DECK_X[col]) <= PILLOW_HALF + .4 && Math.abs(y - DECK_Y[row]) <= PILLOW_HALF + .4) return {key: row * 3 + col};
  return null;
}

// ---- its cable ---------------------------------------------------------------------------
// The one cable, from the plug in the back to a USB-C plug in `socket` (its
// opening's centre and outward direction, case millimetres), or with no known
// socket along the desk and under the case, as the other desk cables end. A
// braided black cable about 4 mm across, drawn plain (the braid is finer than
// a pixel). Out of the plug it drops to the cloth and turns to the owner's
// right between the keyboard and the monitor's foot, runs behind the mouse,
// lying over the mouse's cable where that can run (MOUSE_STRIP), leaves the
// pad's right end and crosses the desk to behind the case's rear, passing
// under the monitor's cable where that hangs to its card, and hangs from its
// socket. To a socket in the case's front it runs past the glass side instead.
// Its route, its length and its look are estimates: not seen on a real desk.
// Rebuilt only when the socket changes.
const CABLE_R = 2.1;
// Where another cable can lie across this one's way, as boxes in pad
// millimetres, and how much higher this one rides there: over the mouse's
// 1.7 mm cable from the mouse back to the pad's hub or off the pad's right end
// (case-mouse.js), and over the monitor's 3 mm cable where that lies on the
// desk behind the case (case-monitor.js, while its card socket is not known).
// The lift fades in over RIDE inside each box's edges.
const OVER = [{x: [470, 740], z: [-400, 300], lift: 2 * 1.7 + .25}, {x: [840, 915], z: [345, 440], lift: 2 * 3 + .25}];
const RIDE = 30;
// A USB-A plug for the red sockets, as the mouse's (case-mouse.js), drawn along
// +Z: the shell into the socket, the moulded body outside, the boot behind.
const A_REACH = 41;
function usbAPlug(T, body, steel) {
  const plug = new T.Group(); plug.name = 'USB-A plug';
  const part = (geometry, material, z) => { geometry.translate(0, 0, z); const mesh = new T.Mesh(geometry, material); mesh.castShadow = mesh.receiveShadow = true; plug.add(mesh); };
  part(new T.BoxGeometry(12, 4.5, 14), steel, -3); part(new T.BoxGeometry(16, 8, 28), body, 18);
  part(new T.CylinderGeometry(3.1, 2.5, 9, 16).rotateX(Math.PI / 2), body, 36.5);
  return plug;
}
export function setKeyboardCable(T, view, socket) {
  view.socket = socket ?? null;
  const key = socket ? JSON.stringify([socket.position, socket.outward]) : 'floor';
  if (view.cable.userData.key === key) return;
  view.cable.userData.key = key;
  for (const child of [...view.cable.children]) { child.traverse(o => { if (o.isMesh) o.geometry.dispose(); }); view.cable.remove(child); }
  view.root.updateMatrixWorld(true);
  const V = (...p) => new T.Vector3(...p), local = p => view.root.localToWorld(V(...p)), pad = (x, z) => V(...padToCase([x, CABLE_R, z]));
  const x0 = CABLE_AT - W / 2, boot = -D / 2 - KEYBOARD_PLUG_REACH;
  // Out of the plug's boot and down onto the cloth, to the right behind the
  // mouse (pad millimetres); then off the pad's right end and across the desk
  // to behind the case's rear, or, for a socket in the case's front, forward
  // beside the mouse, off the pad's front corner and past the glass side.
  // Its first points on the cloth keep their distance behind the keyboard's
  // back edge (51 to 63 mm), wherever FRONT_GAP puts the keyboard: fixed pad
  // places would fold the cable back beside its own plug when it moves.
  const back = POSE_LOCAL[2] - D / 2;
  const start = [local([x0, PORTS.h, boot]), local([x0, PORTS.h - 1, boot - 10]),
    ...[[24, 51.3], [80, 61.3], [250, 63.3], [420, 59.3], [540, 53.3]].map(([x, behindBy]) => pad(x, back - behindBy))];
  const behind = [pad(610, 44), pad(650, 52), pad(690, 125), pad(722, 262)];
  const front = !socket || socket.outward[0] < 0 ? null : [pad(600, 70), pad(603, 150), pad(612, 262), pad(655, 292), pad(690, 420), pad(690, 1080)];
  let points;
  if (!socket) {
    // Behind the case's rear and under it, between its legs.
    points = [...start, ...behind, pad(745, 372), V(-320, CABLE_R, 60), V(-230, CABLE_R, 30), V(-110, CABLE_R, 10)];
  } else {
    // A plug of the socket's kind. The board's I/O shield stands upright in this
    // case, so a socket facing out of the rear has its long side vertical (as
    // the mouse's plug is turned, case-mouse.js); the case's front ones lie level.
    const a = socket.kind === 'usb-a', plug = seat(T, (a ? usbAPlug : usbCPlug)(T, view.cableMaterial, view.steel), socket.position, socket.outward);
    if (socket.outward[0] < 0 && !socket.level) plug.rotateZ(Math.PI / 2);
    view.cable.add(plug);
    // Out of the socket's plug level for a little, then hanging down to the desk.
    const out = V(...socket.outward).normalize(), end = V(...socket.position).addScaledVector(out, a ? A_REACH : KEYBOARD_PLUG_REACH), h = end.y;
    const hang = [end, end.clone().addScaledVector(out, 12), end.clone().addScaledVector(out, 30).setY(h * .7),
      end.clone().addScaledVector(out, 46).setY(h * .35), end.clone().addScaledVector(out, 58).setY(CABLE_R)];
    const via = front ?? [...behind, pad(742, 380), pad(790, 410)];
    points = [...start, ...via, hang.at(-1).clone().lerp(via.at(-1), .5).setY(CABLE_R), ...hang.reverse()];
  }
  // It lies on the desk, on the pad where it crosses it and over the other
  // cables where they can run, never through any of them.
  const ride = (x, z) => Math.max(0, ...OVER.map(o => o.lift * smooth((x - o.x[0]) / RIDE) * smooth((o.x[1] - x) / RIDE) * smooth((z - o.z[0]) / RIDE) * smooth((o.z[1] - z) / RIDE)));
  const floor = p => { const [x, , z] = caseToPad([p.x, 0, p.z]); return (onPad(p.x, p.z, CABLE_R) ? PAD_DIMENSIONS.height : 0) + CABLE_R + .15 + ride(x, z); };
  const path = new T.CatmullRomCurve3(new T.CatmullRomCurve3(points, false, 'centripetal').getPoints(300).map(p => p.setY(Math.max(floor(p), p.y))));
  const tube = new T.Mesh(new T.TubeGeometry(path, 300, CABLE_R, 8), view.cableMaterial);
  tube.name = 'Cable'; tube.castShadow = tube.receiveShadow = true; view.cable.add(tube);
}
