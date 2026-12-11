/**
 * A PowerColor Radeon AI PRO R9700 32GB (AI PRO R9700 32G-B), a two-slot
 * blower card: AMD's reference design with
 * PowerColor's badge on the fan hub. Built in its card frame (case-gpus.js):
 * x along the card from the shroud's bracket end, y up from the PCB's
 * mid-plane (backplate up, the blower's face down), z up from the gold
 * fingers' edge. Units: millimeters.
 *
 * Sources: PowerColor's dimension drawing (266.7 × 111.2 × 40 mm, 97.95 mm
 * from the top edge to the shroud's lower edge) and the 1280-pixel product
 * photographs of this card on Newegg (item 14-131-885), each measured on a
 * millimeter grid:
 * - the fan side (4.54 px/mm): the face's step back to the fan section, the
 *   blower's opening and axis, its impeller (38 blades, counted from the
 *   blades' light), the PC badge traced on the hub, the PCB's lower edge with
 *   its two tabs, the fingers' key and the slot and hook after them;
 * - the top edge (4.55 px/mm): the 3.2 mm step and its S ramp, the AMD
 *   arrow and the letters of AMD and RADEON traced one by one, the U notch by
 *   the far end, and the shroud's lip over the backplate's edge;
 * - the far end (10 px/mm): the 12V-2x6 socket's opening, pin rows and pitch,
 *   the three holes, the corners' radii, and the layers there (shroud to the
 *   PCB's back, the backplate's edge);
 * - the bracket (10.25 px/mm): its outline and two tongues, 11 vent slots
 *   with the fin stack behind them, the four DisplayPorts in the slot by the
 *   PCB (their openings straddle the PCB's plane), the dark window, 7 screws;
 * - the backplate (4.55 px/mm): its raised panel, screws and three vent arcs;
 * - the angled view from below: the PCB's bare orange edges and the stretch
 *   of its lower edge the shroud leaves open.
 * The frame's bracket face 1.8 mm out from the shroud and its fingers from
 * 44.9 mm are what the backplate photograph shows; the PCB's lower edge is
 * placed from the fingers.
 * Estimates (no photograph shows them): how deep the notch, the socket's
 * latch pocket and the blower's well go, the impeller's height, the PCB's top
 * edge inside the shroud, where the shroud's foot closes over the PCB
 * (x 170.6). The fin stack is drawn only between the bracket and the shroud's
 * end. The bracket's folded screw tab is left off: it sits behind the case's
 * screw rail, and folded out it would cross the slot plane.
 * Pure geometry: no DOM, network or hardware access.
 */
import { roundedRectShape, mergeGeometries } from './case-model.js';

// ---- the shroud --------------------------------------------------------------
// Its run along x and its lower and top edges (z); the top sits a hair under
// the frame's 111.1 so the print on it stays inside the envelope.
const LENGTH = 266.7, FOOT = 13.25, TOP = 111.06;
// In y: the face over the fin stack, the fan section's face 3.2 mm further in
// (the top-edge photograph), and the walls' back edge: at the ends the PCB's
// back face (the far-end photograph), along the top a lip over the backplate's
// edge, 0.8 mm short of it (the top-edge photograph), and along the bottom the
// PCB's front face as far as `FOOT_OPEN`, so the PCB's edge shows there (the
// angled photograph from below; where the wall closes is an estimate).
const FACE = -36.5, FAN_FACE = -33.3, BACK = .8, FOOT_BACK = -.8, FOOT_OPEN = 170.6, LIP = {y: 2.7, depth: 1.4};
// The S ramp between the two faces, and the round along the face's perimeter.
const RAMP = [159.5, 168.5], EDGE = 1.4;
// Corner radii seen from the face: bracket end bottom and top, far end top and
// bottom (the far end's from its straight-on photograph).
const CORNER = {bl: 1.6, tl: 2, tr: 2.1, br: 2.2};
// The blower: axis (x, z), the opening's radius, its rolled rim, the face
// plate's thickness, and the well behind (radius, floor) — the well is estimated.
const FAN = {x: 215.8, z: 61.4, opening: 32.7, rim: .8, plate: 1.5, well: 35.5, floor: -4};
// The impeller, in its own frame (z out of the face, 0 at the face): blade
// count, hub radius, blades' run, sweep from radial (degrees), thickness, the
// blades' top and bottom, the hub cap's depth.
const IMPELLER = {blades: 38, hub: 19.8, inner: 21.2, outer: 34.2, sweep: 40, thickness: .8, top: -1.9, bottom: -28.5, cap: -.9};
// The notch in the top edge by the far end: its run, how far in it reaches and
// its inner corners' round; a two-pin header stands in it. Its depth is the
// lip's (an estimate); the PCB's top edge inside the shroud is estimated too.
const NOTCH = {x: [245.6, 253.7], y: -.56, r: 1}, PCB_TOP = 108;
// The 12V-2x6 socket at the far end: the opening (z, y), the housing's top
// and how far in its face and the latch pocket sit, the pin rows (3 mm pitch).
const SOCKET = {z: [90.1, 108.7], y: [-15.4, BACK], housing: -8.6, face: 1.6, pocket: 6, rows: [-7.05, -4.05], center: 99.75, sense: -1.1};
// The far end's three holes (z) and their height (y) and radius.
const END_HOLES = [16.9, 51.8, 81], END_HOLE = {y: -6.05, r: 1.25};

// ---- the backplate -------------------------------------------------------------
// Its y run, the raised panel's face, its lower edge and its top edge (under
// the shroud's lip), and its corners.
const PLATE = {y: [BACK, 3.2], panel: 3.45, foot: 13.1, top: TOP - LIP.depth, r: 3};
// The raised panel over the GPU (x, z) and the three vent arcs round the fan,
// [outer edge, inner edge] as [x, z].
const PANEL = {x: [2.4, 176.9], z: [15.85, 101]};
const ARCS = [
  [[[203.2, 27.4], [211.4, 26], [221.3, 26.3], [231.2, 29.1], [238.9, 34.6], [244.4, 41.7], [243.9, 44.2]], [[240.6, 43.9], [236.7, 38.4], [231.2, 33.7], [223.5, 31], [214.7, 30.4], [207, 31.8], [204, 30.7]]],
  [[[184.5, 43.9], [181.2, 52.2], [179.8, 62.1], [181.2, 72], [185.6, 80.2], [191.1, 86.3], [193.8, 86.3]], [[193.8, 83.5], [189.4, 77.5], [186.1, 70.9], [184.5, 62.1], [185.6, 53.3], [188.3, 45.6], [187, 43.6]]],
  [[[248.8, 68.1], [246.6, 78.6], [240, 87.4], [230.1, 93.4], [219.1, 96.2], [214.5, 95.9]], [[214.7, 92.3], [225.7, 90.1], [234.5, 85.2], [241.1, 77.5], [244.4, 67.6], [246.9, 67.3]]],
];
// Screws: silver heads, the GPU's four black ones and the fan motor's three.
const PLATE_SCREWS = [[28.2, 17], [91.1, 17], [173.4, 16.5], [240.7, 17.2], [262, 27.5], [28.2, 47.1], [152.5, 44.7], [28.2, 92.2], [152.5, 73.5],
  [8.8, 105.2], [91.1, 105.6], [152.5, 105.6], [262.5, 68], [241.1, 107.2], [249.3, 107.6]];
const PLATE_BLACK = [[63.4, 20.3], [117.3, 19.8], [63.4, 76.6], [117.3, 75.9]], FAN_SCREWS = [[224.1, 41.7], [192.7, 62.1], [226.6, 79.1]];

// ---- the PCB --------------------------------------------------------------------
// Its outline (x, z) below the shroud as the fan-side photograph shows it,
// placed from the fingers (the frame's 44.9–127.8): the tab by the bracket
// with its screw (above it the PCB stops behind the DisplayPorts' sockets), a
// second tab, the fingers with their key, the slot and the hook after them,
// its edge along the shroud's foot. Black solder mask, its cut edges the bare
// laminate's orange (the angled photograph); both as linear colours.
const PCB = [[-.9, 3.8], [14.4, 3.8], [14.4, 13.3], [33.1, 13.3], [33.1, 3.8], [41, 3.8], [41, 13.3], [44.9, 13.3], [44.9, .4], [45.3, 0], [55.5, 0],
  [55.5, 7.1], [55.8, 7.9], [56.65, 8.25], [57.5, 7.9], [57.8, 7.1], [57.8, 0], [127.4, 0], [127.8, .4], [127.8, 7.6], [128.2, 8.6], [129.5, 9.1], [130.8, 8.6], [131.2, 7.6],
  [131.2, 3.8], [141.6, 3.8], [143.1, 5.3], [143.1, 13.3], [FOOT_OPEN, 13.3], [FOOT_OPEN, 14.5], [264.5, 14.5], [264.5, PCB_TOP], [-.05, PCB_TOP], [-.05, 12.6], [-.9, 12.6]];
const PCB_FACE = [.0052, .006, .007], PCB_EDGE = [.55, .25, .05];
// The gold pads: the key's two runs of 1 mm pitch, the pads' height.
const PADS = {runs: [[45.2, 11], [58.3, 70]], width: .58, z: [.4, 5.6]};

// ---- the bracket -------------------------------------------------------------------
// Outer face (the case's slot plane, 1.8 mm out from the shroud's end) and
// thickness; its outline (y, z), traced
// at 10.25 px/mm with its +y edge at the frame's 3.5 and its −y edge carried
// out to the frame's −37: the top end, the bend reliefs, the two tongues.
const BRACKET_X = -1.8, BRACKET_T = .8;
const relief = (y, z0, z1, depth, side) => Array.from({length: 7}, (_, i) => {
  const a = Math.PI * i / 6, zc = (z0 + z1) / 2, r = (z0 - z1) / 2;
  return [y - side * depth * Math.sin(a), zc + r * Math.cos(a)];
});
const tip = (y0, y1, z) => [[y0, z + .7], [y0 + .2, z + .2], [y0 + .7, z], [y1 - .7, z], [y1 - .2, z + .2], [y1, z + .7]];
const BRACKET = [[.87, 106], [-32.8, 106], [-32.8, 100.6], [-37, 96.4], ...relief(-37, 3.75, 2.8, 1.4, -1), [-37, -3.35], [-31.23, -9.12],
  ...tip(-31.23, -21.09, -16.73), [-21.09, -9.6], [-20.7, -9.12], [-16.7, -5.22], [-16.2, -5.12], [-15.5, -5.12], [-15.04, -5.22], [-11.13, -9.12], [-10.94, -9.6],
  ...tip(-10.94, -.99, -16.73), [-.99, -9.12], [3.5, -4.63], ...relief(3.5, 1.8, 3, 2, 1), [3.5, 104.2], [.87, 104.2]];
// Eleven vent slots (z of the first's top, pitch, width; their y run), the four
// DisplayPorts (first's top, pitch, length; y run; the corner chamfer; the
// tongue inside), the slots between them, the dark window, and the screws.
const VENTS = {top: 96.2, pitch: 7.14, width: 6, y: [-31.1, -10.7], count: 11};
const DP = {top: 94.88, pitch: 21.49, length: 17.46, y: [-5.4, .87], chamfer: 2.2, tongue: {z: [3.5, 1.5], y: [-3.3, -1.4]}};
const WINDOW = {y: [-25.3, -10.8], z: [97.5, 102.6]};
// The four DisplayPorts as sockets for a cable, in the card's frame: the
// middle of each opening on the bracket's outer face, from the one nearest the
// glass (the far end from the gold fingers) to the one nearest the board.
export const DISPLAY_SOCKETS = Object.freeze([0, 1, 2, 3].map(k => Object.freeze({kind: 'DP',
  position: Object.freeze([BRACKET_X, (DP.y[0] + DP.y[1]) / 2, DP.top - k * DP.pitch - DP.length / 2])})));
const BRACKET_SCREWS = [[-29.1, 101.8, 2.2], [-4.7, 101.8, 2.2], [-14.7, 15.5, 2.2], ...[86.2, 64.5, 43.2, 21.8].map(z => [-7.9, z, 1.8])];
// The fin stack behind the vents: pitch, fin thickness, and its run from the
// bracket to the shroud's end, where a dark backing stands for its depth.
const FINS = {pitch: 1.46, t: .3, x: [-.95, -.1]};

// ---- the badges -----------------------------------------------------------------------
// Traced on the top-edge photograph (x along the card, y toward the backplate).
const GLYPHS = [
  [[[11.86, -14.76], [13.91, -9.36], [15.78, -9.36], [18.03, -14.76], [16.33, -14.76], [16.02, -13.94], [13.73, -13.94], [13.42, -14.76]], [[14.77, -11.01], [15.38, -12.62], [14.15, -12.62]]],
  [[[18.4, -9.36], [19.95, -9.36], [21.38, -11.15], [22.79, -9.36], [24.17, -9.36], [24.17, -14.76], [22.88, -14.76], [22.88, -11.89], [21.38, -13.2], [19.99, -11.89], [19.99, -14.76], [18.4, -14.76]]],
  [[[24.99, -9.36], [28.19, -9.36], [28.88, -9.49], [29.51, -9.88], [30, -10.47], [30.32, -11.23], [30.43, -12.06], [30.32, -12.89], [30, -13.65], [29.51, -14.25], [28.88, -14.63], [28.19, -14.76], [24.99, -14.76]],
    [[26.55, -10.64], [27.83, -10.64], [28.23, -10.75], [28.58, -11.07], [28.81, -11.55], [28.89, -12.11], [28.81, -12.67], [28.58, -13.14], [28.23, -13.46], [27.83, -13.57], [26.55, -13.57]]],
  // AMD's arrow: the outer L and the inner one, the dark square between.
  [[[31.35, -9.04], [37.59, -9.04], [37.59, -15.22], [35.6, -13.44], [35.6, -11.04], [33.2, -11.04]]],
  [[[31.21, -13.03], [33.2, -11.04], [33.2, -13.44], [35.6, -13.44], [33.61, -15.43], [31.21, -15.43]]],
  // RADEON
  [[[12.23, -18.37], [17.21, -18.37], [17.67, -18.82], [17.67, -21.33], [17.21, -21.79], [16.48, -21.79], [17.9, -23.99], [16.81, -23.99], [15.23, -21.85], [13.36, -21.85], [13.36, -23.99], [12.23, -23.99]],
    [[13.36, -19.47], [16.48, -19.47], [16.48, -20.56], [13.36, -20.56]]],
  [[[20.96, -18.37], [22.61, -18.37], [24.9, -23.99], [23.62, -23.99], [23.21, -22.89], [20.41, -22.89], [19.99, -23.99], [18.67, -23.99]], [[21.79, -20.01], [22.52, -21.55], [21.05, -21.55]]],
  [[[25.54, -18.37], [30.85, -18.37], [31.3, -18.82], [31.3, -23.53], [30.85, -23.99], [26.45, -23.99], [26, -23.53], [26, -20.97], [26.45, -20.51], [27.09, -20.51], [27.09, -22.89], [30.11, -22.89], [30.11, -19.41], [25.54, -19.41]]],
  [[[32.51, -18.37], [38.19, -18.37], [38.19, -19.41], [32.51, -19.41]]],
  [[[32.51, -20.6], [38.19, -20.6], [38.19, -21.79], [33.79, -21.79], [33.79, -22.89], [38.19, -22.89], [38.19, -23.99], [32.51, -23.99]]],
  [[[45.05, -19.19], [44.94, -18.78], [44.64, -18.48], [44.23, -18.37], [40.39, -18.37], [39.97, -18.48], [39.67, -18.78], [39.56, -19.19], [39.56, -23.16], [39.67, -23.58], [39.97, -23.88], [40.39, -23.99], [44.23, -23.99], [44.64, -23.88], [44.94, -23.58], [45.05, -23.16]],
    [[43.86, -19.92], [43.82, -19.82], [43.72, -19.78], [40.9, -19.78], [40.79, -19.82], [40.75, -19.92], [40.75, -22.74], [40.79, -22.85], [40.9, -22.89], [43.72, -22.89], [43.82, -22.85], [43.86, -22.74]]],
  [[[46.33, -18.37], [47.89, -18.37], [50.91, -21.92], [50.91, -18.37], [52.1, -18.37], [52.1, -23.99], [50.55, -23.99], [47.43, -20.45], [47.43, -23.99], [46.33, -23.99]]],
];
// AMD's wordmark with its arrow (the first five outlines), also on the CPU's lid (case-cpu.js).
export const AMD_LOGO = GLYPHS.slice(0, 5);
// PowerColor's PC badge on the hub, from the hub's centre (x right, y up as
// seen from the fan side), traced on the fan-side photograph.
const BADGE = [[-9.68, 10.51], [-2.6, 10.51], [-1.22, 10.18], [-.12, 9.49], [.43, 8.8], [.98, 9.49], [2.08, 10.18], [3.46, 10.51], [11.31, 10.51], [10.4, 7.15], [10.56, 6.24],
  [9.65, 6.98], [4.01, 6.98], [3.02, 6.79], [2.18, 6.22], [1.62, 5.38], [1.42, 4.39], [1.62, 3.4], [2.18, 2.56], [3.02, 2], [4.01, 1.81], [9.24, 1.81], [9.93, 2.69],
  [9.43, -1.61], [1.26, -1.61], [.15, -1.25], [-.53, -.56], [-.95, .13], [-1.5, -.7], [-2.6, -1.39], [-3.7, -1.55], [-5.08, -1.55], [-12.43, -4.28], [-11.13, 2.69],
  [-10.31, 1.92], [-3.7, 1.92], [-2.72, 2.11], [-1.89, 2.67], [-1.33, 3.5], [-1.14, 4.48], [-1.33, 5.46], [-1.89, 6.29], [-2.72, 6.84], [-3.7, 7.04], [-9.48, 7.04], [-10.53, 6.18]];

// ---- small vector kit ---------------------------------------------------------------
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const unit = a => {const l = Math.hypot(...a) || 1; return a.map(v => v / l);};
const smooth = t => {t = Math.min(1, Math.max(0, t)); return t * t * (3 - 2 * t);};
// The face's y along the card and its outward normal (the ramp faces the far end a little).
const faceY = x => FACE + (FAN_FACE - FACE) * smooth((x - RAMP[0]) / (RAMP[1] - RAMP[0]));
const faceNormal = x => {
  const t = (x - RAMP[0]) / (RAMP[1] - RAMP[0]);
  return unit([t > 0 && t < 1 ? (FAN_FACE - FACE) * 6 * t * (1 - t) / (RAMP[1] - RAMP[0]) : 0, -1, 0]);
};

// Triangles with their own normals, each wound to face the way its normals
// point, so a surface's side never depends on the order it was listed in.
function surface(T) {
  const position = [], normal = [];
  const tri = (a, b, c, na, nb = na, nc = nb) => {
    const order = dot(cross(sub(b, a), sub(c, a)), [na[0] + nb[0] + nc[0], na[1] + nb[1] + nc[1], na[2] + nb[2] + nc[2]]) < 0 ? [[a, na], [c, nc], [b, nb]] : [[a, na], [b, nb], [c, nc]];
    for (const [p, n] of order) {position.push(...p); normal.push(...n);}
  };
  return {
    tri,
    quad(a, b, c, d, na, nb = na, nc = nb, nd = na) {tri(a, b, c, na, nb, nc); tri(a, c, d, na, nc, nd);},
    // A box from two corners, its six faces.
    box([x0, y0, z0], [x1, y1, z1]) {
      const q = (a, b, c, d, n) => this.quad(a, b, c, d, n);
      q([x0, y0, z0], [x0, y1, z0], [x0, y1, z1], [x0, y0, z1], [-1, 0, 0]); q([x1, y0, z0], [x1, y1, z0], [x1, y1, z1], [x1, y0, z1], [1, 0, 0]);
      q([x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1], [0, -1, 0]); q([x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1], [0, 1, 0]);
      q([x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0], [0, 0, -1]); q([x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1], [0, 0, 1]);
    },
    // A flat region: an outline and holes as [u, v], `at` puts a point in the frame.
    flat(contour, holes, at, n) {
      const v2 = p => new T.Vector2(p[0], p[1]), points = [contour, ...holes].flat();
      for (const [a, b, c] of T.ShapeUtils.triangulateShape(contour.map(v2), holes.map(h => h.map(v2)))) tri(at(...points[a]), at(...points[b]), at(...points[c]), n);
    },
    geometry() {
      const g = new T.BufferGeometry();
      g.setAttribute('position', new T.Float32BufferAttribute(position, 3)); g.setAttribute('normal', new T.Float32BufferAttribute(normal, 3));
      return g;
    },
  };
}

// The shroud's outline seen from the face, counter-clockwise from the bracket
// end's lower corner: each point with its outward normal (x, z). The straight
// runs carry stations where the ramp bends and where the notch is cut.
function shroudOutline() {
  const points = [], {bl, tl, tr, br} = CORNER, n = 8;
  const corner = (cx, cz, r, a0) => {for (let i = 0; i <= n; i++) {const a = a0 + i / n * Math.PI / 2; points.push({x: cx + r * Math.cos(a), z: cz + r * Math.sin(a), n: [Math.cos(a), Math.sin(a)]});}};
  const ramp = Array.from({length: 13}, (_, i) => RAMP[0] + (RAMP[1] - RAMP[0]) * i / 12);
  corner(bl, FOOT + bl, bl, Math.PI);
  for (const x of [...ramp, FOOT_OPEN]) points.push({x, z: FOOT, n: [0, -1]});
  corner(LENGTH - br, FOOT + br, br, -Math.PI / 2);
  corner(LENGTH - tr, TOP - tr, tr, 0);
  for (const x of [...NOTCH.x, ...ramp].sort((a, b) => b - a)) points.push({x, z: TOP, n: [0, 1]});
  corner(tl, TOP - tl, tl, Math.PI / 2);
  return points;
}

export function createPowerColorR9700(T) {
  const root = new T.Group(); root.name = 'PowerColor Radeon AI PRO R9700 32GB';
  root.userData = {units: 'mm', accuracy: 'Traced from PowerColor\'s drawing and Newegg\'s photographs of this card; hidden depths are estimates'};
  const material = (name, options) => {const m = new T.MeshStandardMaterial(options); m.name = name; return m;};
  const shroud = material('Die-cast shroud', {color: 0x17191c, roughness: .45, metalness: .5});
  const steel = material('Bracket steel', {color: 0xa39e97, roughness: .36, metalness: .85});
  const gold = material('Gold', {color: 0xc89b3c, roughness: .28, metalness: 1});
  const pcb = material('PCB', {color: 0xffffff, vertexColors: true, roughness: .7, metalness: .05});
  const dark = material('Opening', {color: 0x040405, roughness: .9, metalness: 0});
  const print = material('Print', {color: 0xdfe2e4, roughness: .55, metalness: 0});
  const surfaces = new Map(), batches = new Map();
  const S = m => {if (!surfaces.has(m)) surfaces.set(m, surface(T)); return surfaces.get(m);};
  const put = (m, geometry, color) => {if (!batches.has(m)) batches.set(m, []); batches.get(m).push({geometry, color});};
  const markings = [];

  // ---- shroud: walls, the round to the face, the faces --------------------------
  {
    const s = S(shroud), outline = shroudOutline(), N = outline.length, K = 4;
    // The top edge and its corners above the backplate carry the lip.
    const lip = p => p.n[1] > 0 && p.z >= PLATE.top - 1e-6;
    const ring = k => {
      const phi = k / K * Math.PI / 2, d = EDGE * (1 - Math.cos(phi));
      return outline.map(p => {
        const x = p.x - d * p.n[0], z = p.z - d * p.n[1], f = faceNormal(x);
        return {p: [x, faceY(x) + EDGE * (1 - Math.sin(phi)), z], n: unit([Math.cos(phi) * p.n[0] + Math.sin(phi) * f[0], Math.sin(phi) * f[1], Math.cos(phi) * p.n[1]])};
      });
    };
    const rings = Array.from({length: K + 1}, (_, k) => ring(k));
    for (let i = 0; i < N; i++) {
      const a = outline[i], b = outline[(i + 1) % N];
      for (let k = 0; k < K; k++) {
        const [p, q] = [rings[k][i], rings[k][(i + 1) % N]], [r, t] = [rings[k + 1][(i + 1) % N], rings[k + 1][i]];
        s.quad(p.p, q.p, r.p, t.p, p.n, q.n, r.n, t.n);
      }
      // The far end's flat face is cut for the socket and holes below.
      if (a.n[0] > .999 && b.n[0] > .999) continue;
      const lipped = lip(a) && lip(b), foot = a.n[1] < -.999 && b.n[1] < -.999 && Math.max(a.x, b.x) <= FOOT_OPEN + 1e-6;
      const inNotch = lipped && Math.min(a.x, b.x) >= NOTCH.x[0] - 1e-6 && Math.max(a.x, b.x) <= NOTCH.x[1] + 1e-6;
      const back = inNotch ? NOTCH.y : lipped ? LIP.y : foot ? FOOT_BACK : BACK, na = [a.n[0], 0, a.n[1]], nb = [b.n[0], 0, b.n[1]];
      s.quad([a.x, faceY(a.x) + EDGE, a.z], [b.x, faceY(b.x) + EDGE, b.z], [b.x, back, b.z], [a.x, back, a.z], na, nb, nb, na);
    }
    // The faces inside the round: the main face, the ramp, the fan section with its opening.
    const inner = rings[K].map(r => [r.p[0], r.p[2]]), find = (x, top) => inner.findIndex(([px, pz]) => Math.abs(px - x) < 1e-6 && (pz > 60) === top);
    const walk = (from, to) => {const out = []; for (let i = from; ; i = (i + 1) % N) {out.push(inner[i]); if (i === to) return out;}};
    s.flat(walk(find(RAMP[0], true), find(RAMP[0], false)), [], (u, v) => [u, FACE, v], [0, -1, 0]);
    const hole = FAN.opening + FAN.rim, segments = 72;
    const opening = Array.from({length: segments}, (_, i) => [FAN.x + hole * Math.sin(i / segments * Math.PI * 2), FAN.z + hole * Math.cos(i / segments * Math.PI * 2)]);
    s.flat(walk(find(RAMP[1], false), find(RAMP[1], true)), [opening], (u, v) => [u, FAN_FACE, v], [0, -1, 0]);
    const bottom = walk(find(RAMP[0], false), find(RAMP[1], false));
    for (let j = 0; j + 1 < bottom.length; j++) {
      const [x0, z0] = bottom[j], [x1] = bottom[j + 1], z1 = TOP - EDGE, n0 = faceNormal(x0), n1 = faceNormal(x1);
      s.quad([x0, faceY(x0), z0], [x1, faceY(x1), z0], [x1, faceY(x1), z1], [x0, faceY(x0), z1], n0, n1, n1, n0);
    }
    // The opening's rolled rim, down to the plate's back.
    const rim = [[FAN.opening, FAN_FACE + FAN.plate], [FAN.opening, FAN_FACE + FAN.rim],
      ...Array.from({length: 4}, (_, i) => {const a = Math.PI + (i + 1) / 4 * Math.PI / 2; return [hole + FAN.rim * Math.cos(a), FAN_FACE + FAN.rim + FAN.rim * Math.sin(a)];})];
    const lathe = new T.LatheGeometry(rim.map(([r, y]) => new T.Vector2(r, y)), segments); lathe.translate(FAN.x, 0, FAN.z); put(shroud, lathe);
    // The blower's well, dark, its floor and wall facing the opening.
    const well = new T.LatheGeometry([[0, FAN.floor], [FAN.well, FAN.floor], [FAN.well, FAN_FACE + FAN.plate], [FAN.opening, FAN_FACE + FAN.plate]].map(([r, y]) => new T.Vector2(r, y)), 48);
    well.translate(FAN.x, 0, FAN.z); put(dark, well);

    // The far end: its face with the socket's opening and the three holes.
    const d = S(dark), end = (u, v) => [LENGTH, u, v], [z0, z1] = [FOOT + CORNER.br, TOP - CORNER.tr], y0 = FAN_FACE + EDGE;
    const circle = (cy, cz, r, n = 16) => Array.from({length: n}, (_, i) => [cy + r * Math.cos(i / n * Math.PI * 2), cz + r * Math.sin(i / n * Math.PI * 2)]);
    s.flat([[y0, z0], [BACK, z0], [BACK, SOCKET.z[0]], [SOCKET.y[0], SOCKET.z[0]], [SOCKET.y[0], SOCKET.z[1]], [BACK, SOCKET.z[1]], [BACK, z1], [y0, z1]],
      END_HOLES.map(z => circle(END_HOLE.y, z, END_HOLE.r)), end, [1, 0, 0]);
    for (const z of END_HOLES) d.flat(circle(END_HOLE.y, z, END_HOLE.r + .1), [], (u, v) => [LENGTH - .3, u, v], [1, 0, 0]);
    // The socket: its pocket's walls, the housing with its pin cavities, the latch pocket behind.
    {
      const [za, zb] = SOCKET.z, [ya, yb] = SOCKET.y, xf = LENGTH - SOCKET.face, xp = LENGTH - SOCKET.pocket;
      s.quad([xp, ya, za], [LENGTH, ya, za], [LENGTH, yb, za], [xp, yb, za], [0, 0, 1]);
      s.quad([xp, ya, zb], [LENGTH, ya, zb], [LENGTH, yb, zb], [xp, yb, zb], [0, 0, -1]);
      s.quad([xp, ya, za], [LENGTH, ya, za], [LENGTH, ya, zb], [xp, ya, zb], [0, 1, 0]);
      s.quad([xf, SOCKET.housing, za], [xf, yb, za], [xf, yb, zb], [xf, SOCKET.housing, zb], [1, 0, 0]);
      s.quad([xp, SOCKET.housing, za], [xf, SOCKET.housing, za], [xf, SOCKET.housing, zb], [xp, SOCKET.housing, zb], [0, -1, 0]);
      d.quad([xp, ya, za], [xp, SOCKET.housing, za], [xp, SOCKET.housing, zb], [xp, ya, zb], [1, 0, 0]);
      const cavity = (y, z, hy, hz) => d.quad([xf + .03, y - hy, z - hz], [xf + .03, y + hy, z - hz], [xf + .03, y + hy, z + hz], [xf + .03, y - hy, z + hz], [1, 0, 0]);
      for (const y of SOCKET.rows) for (let c = 0; c < 6; c++) cavity(y, SOCKET.center + 3 * (c - 2.5), 1.1, 1.1);
      for (let c = 0; c < 4; c++) cavity(SOCKET.sense, SOCKET.center + 3 * (c - 1.5), .55, .6);
    }
    // The lip along the top over the backplate's edge: its back either side of
    // the notch, down to the backplate, and its two ends.
    {
      const run = outline.filter(lip), z0 = PLATE.top, back = (u, v) => [u, LIP.y, v];
      const far = run.filter(p => p.x >= NOTCH.x[1] - 1e-6), near = run.filter(p => p.x <= NOTCH.x[0] + 1e-6);
      for (const part of [far, near]) s.flat([...part.map(p => [p.x, p.z]), [part.at(-1).x, z0], [part[0].x, z0]], [], back, [0, 1, 0]);
      for (const [p, n] of [[run[0], 1], [run.at(-1), -1]]) s.quad([p.x, BACK, z0], [p.x, LIP.y, z0], [p.x, LIP.y, p.z], [p.x, BACK, p.z], [n, 0, 0]);
    }
    // The notch in the top edge: a U with round inner corners, its walls down to
    // a dark floor, the top face filling the corners, the header in it.
    {
      const [xa, xb] = NOTCH.x, {y: yn, r} = NOTCH, z0 = PLATE.top, arc = (cx, a0) => Array.from({length: 5}, (_, i) => {
        const a = a0 + i / 4 * Math.PI / 2; return {p: [cx + r * Math.cos(a), yn + r + r * Math.sin(a)], n: [-Math.cos(a), -Math.sin(a)]};
      });
      const wall = [{p: [xa, LIP.y], n: [1, 0]}, ...arc(xa + r, Math.PI), ...arc(xb - r, Math.PI * 1.5), {p: [xb, LIP.y], n: [-1, 0]}];
      for (let i = 0; i + 1 < wall.length; i++) {
        const [a, b] = [wall[i], wall[i + 1]], na = [a.n[0], a.n[1], 0], nb = [b.n[0], b.n[1], 0];
        s.quad([a.p[0], a.p[1], z0], [b.p[0], b.p[1], z0], [b.p[0], b.p[1], TOP], [a.p[0], a.p[1], TOP], na, nb, nb, na);
      }
      for (const [corner, a0] of [[[xa, yn], Math.PI], [[xb, yn], Math.PI * 1.5]]) s.flat([corner, ...arc(corner[0] === xa ? xa + r : xb - r, a0).map(q => q.p)], [], (u, v) => [u, v, TOP], [0, 0, 1]);
      S(dark).flat(wall.map(q => q.p), [], (u, v) => [u, v, z0 + .01], [0, 0, 1]);
      S(dark).box([248, .9, z0], [251.3, 2.4, z0 + .9]);
      for (const x of [249, 250.3]) S(steel).box([x - .3, 1.35, z0 + .9], [x + .3, 1.95, z0 + 1.4]);
    }
    // AMD and RADEON, printed white on the top edge.
    for (const [outer, ...holes] of GLYPHS) S(print).flat(outer, holes, (u, v) => [u, v, TOP + .03], [0, 0, 1]);
  }

  // ---- backplate ------------------------------------------------------------------------
  {
    // Extruded along −y from its outer face; the bevel rounds its edges.
    const toPlate = new T.Matrix4().set(1, 0, 0, 0, 0, 0, -1, 0, 0, 1, 0, 0, 0, 0, 0, 1);
    const slab = (x0, x1, z0, z1, r, y0, y1, bevel) => {
      const g = new T.ExtrudeGeometry(roundedRectShape(T, new T.Shape(), (x0 + x1) / 2, (z0 + z1) / 2, x1 - x0, z1 - z0, r),
        {depth: y1 - y0 - 2 * bevel, bevelEnabled: true, bevelThickness: bevel, bevelSize: bevel, bevelOffset: -bevel, bevelSegments: 2, curveSegments: 4});
      g.applyMatrix4(toPlate); g.translate(0, y1 - bevel, 0); put(shroud, g);
    };
    slab(0, LENGTH, PLATE.foot, PLATE.top, PLATE.r, ...PLATE.y, .35);
    slab(...PANEL.x, ...PANEL.z, 1.2, PLATE.y[1] - .2, PLATE.panel, .12);
    const up = [0, 1, 0], d = S(dark);
    for (const [outer, inner] of ARCS) {
      d.flat([...outer, ...inner], [], (u, v) => [u, PLATE.y[1] + .02, v], up);
      // The louvres across each arc, evenly along it.
      const along = (line, f) => {
        const lengths = line.slice(1).map((q, i) => Math.hypot(q[0] - line[i][0], q[1] - line[i][1])), total = lengths.reduce((a, b) => a + b);
        let at = f * total, i = 0;
        while (i < lengths.length - 1 && at > lengths[i]) at -= lengths[i++];
        const t = at / lengths[i]; return [0, 1].map(j => line[i][j] + (line[i + 1][j] - line[i][j]) * t);
      };
      for (let i = 1; i < 11; i++) {
        const o = along(outer, i / 11), n = along([...inner].reverse(), i / 11), w = .5, dir = unit([n[0] - o[0], 0, n[1] - o[1]]), side = [-dir[2] * w, dir[0] * w];
        S(shroud).quad([o[0] - side[0], PLATE.y[1] + .04, o[1] - side[1]], [o[0] + side[0], PLATE.y[1] + .04, o[1] + side[1]],
          [n[0] + side[0], PLATE.y[1] + .04, n[1] + side[1]], [n[0] - side[0], PLATE.y[1] + .04, n[1] - side[1]], up);
      }
    }
    const disc = (m, x, z, r, y, n = 14) => S(m).flat(Array.from({length: n}, (_, i) => [x + r * Math.cos(i / n * Math.PI * 2), z + r * Math.sin(i / n * Math.PI * 2)]), [], (u, v) => [u, y, v], up);
    const onPlate = (x, z) => x > PANEL.x[0] && x < PANEL.x[1] && z > PANEL.z[0] && z < PANEL.z[1] ? PLATE.panel : PLATE.y[1];
    for (const [x, z] of PLATE_SCREWS) {disc(steel, x, z, 1.9, onPlate(x, z) + .02); disc(dark, x, z, .8, onPlate(x, z) + .04, 8);}
    for (const [x, z] of PLATE_BLACK) {disc(steel, x, z, 2.8, onPlate(x, z) + .02); disc(dark, x, z, 2.4, onPlate(x, z) + .04);}
    for (const [x, z] of FAN_SCREWS) {disc(dark, x, z, 2.6, PLATE.y[1] + .02); disc(steel, x, z, 1.4, PLATE.y[1] + .04, 10);}
  }

  // ---- PCB, gold fingers ------------------------------------------------------------------
  {
    // Its two faces, then its cut edge round the outline (counter-clockwise).
    const faces = surface(T), edges = surface(T);
    for (const y of [-.8, .8]) faces.flat(PCB, [], (u, v) => [u, y, v], [0, Math.sign(y), 0]);
    PCB.forEach(([x0, z0], i) => {
      const [x1, z1] = PCB[(i + 1) % PCB.length], n = unit([z1 - z0, 0, x0 - x1]);
      edges.quad([x0, -.8, z0], [x1, -.8, z1], [x1, .8, z1], [x0, .8, z0], n);
    });
    put(pcb, faces.geometry(), PCB_FACE); put(pcb, edges.geometry(), PCB_EDGE);
    const au = S(gold);
    for (const [x0, count] of PADS.runs) for (let i = 0; i < count; i++) {
      const x = x0 + i, [za, zb] = PADS.z, w = PADS.width / 2;
      for (const y of [-.83, .83]) au.quad([x - w, y, za], [x + w, y, za], [x + w, y, zb], [x - w, y, zb], [0, Math.sign(y), 0]);
    }
    // The tab's screw: a black head in a copper ring on the face side, a silver one behind.
    const ring = (m, x, z, r0, r1, y, n) => {
      const pts = (r, rev) => Array.from({length: 16}, (_, i) => {const a = (rev ? -i : i) / 16 * Math.PI * 2; return [x + r * Math.cos(a), z + r * Math.sin(a)];});
      S(m).flat(pts(r1), r0 ? [pts(r0, true)] : [], (u, v) => [u, y, v], n);
    };
    ring(gold, 6, 7.4, 1.8, 2.8, -.83, [0, -1, 0]);
    const head = new T.CylinderGeometry(1.8, 1.8, 1.3, 14); head.translate(6, -.8 - .65, 7.4); put(dark, head);
    ring(steel, 5.7, 8.1, 0, 2.2, .83, [0, 1, 0]);
  }

  // ---- bracket -------------------------------------------------------------------------------
  {
    // Drawn in (y, z) and turned so the plate's thickness runs along x.
    const toBracket = new T.Matrix4().set(0, 0, 1, BRACKET_X, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 1);
    const path = (p, points) => {points.forEach(([y, z], i) => i ? p.lineTo(y, z) : p.moveTo(y, z)); p.closePath(); return p;};
    const rect = (p, [y0, y1], [z0, z1], r) => roundedRectShape(T, p, (y0 + y1) / 2, (z0 + z1) / 2, y1 - y0, z1 - z0, r);
    // A DisplayPort's outline, `pad` larger all round: the bracket's cut leaves
    // a dark hairline round each shell.
    const dpOutline = (k, pad = 0) => {
      const z1 = DP.top - k * DP.pitch + pad, z0 = z1 - DP.length - 2 * pad, [y0, y1] = [DP.y[0] - pad, DP.y[1] + pad], c = DP.chamfer + pad * .41;
      return [[y0, z0], [y1, z0], [y1, z1 - c], [y1 - c, z1], [y0, z1]];
    };
    const plate = path(new T.Shape(), BRACKET);
    for (let k = 0; k < VENTS.count; k++) {const z1 = VENTS.top - k * VENTS.pitch; plate.holes.push(rect(new T.Path(), VENTS.y, [z1 - VENTS.width, z1], .6));}
    for (let k = 0; k < 4; k++) plate.holes.push(path(new T.Path(), dpOutline(k, .3)));
    const slots = [0, 1, 2].map(k => (DP.top - k * DP.pitch - DP.length + DP.top - (k + 1) * DP.pitch) / 2);
    for (const z of slots) plate.holes.push(rect(new T.Path(), [-5, .6], [z - .95, z + .95], .4));
    plate.holes.push(rect(new T.Path(), WINDOW.y, WINDOW.z, .4));
    const g = new T.ExtrudeGeometry(plate, {depth: BRACKET_T, bevelEnabled: false, curveSegments: 3}); g.applyMatrix4(toBracket); put(steel, g);
    // Behind the window a dark panel, behind the slots the PCB's edge.
    const behind = (m, [y0, y1], [z0, z1], x) => S(m).quad([x, y0, z0], [x, y1, z0], [x, y1, z1], [x, y0, z1], [-1, 0, 0]);
    behind(dark, WINDOW.y, WINDOW.z, BRACKET_X + BRACKET_T + .1);
    for (const z of slots) behind(pcb, [-5, .6], [z - .95, z + .95], BRACKET_X + BRACKET_T + .2);
    // The DisplayPorts: a steel shell in each opening up to the shroud's end,
    // the dark socket behind, its tongue.
    for (let k = 0; k < 4; k++) {
      const outline = dpOutline(k), [y0, y1] = DP.y, z1 = DP.top - k * DP.pitch, z0 = z1 - DP.length;
      const shell = path(new T.Shape(), outline); shell.holes.push(path(new T.Path(), [[y0 + .45, z0 + .45], [y1 - .45, z0 + .45], [y1 - .45, z1 - DP.chamfer - .2], [y1 - DP.chamfer - .2, z1 - .45], [y0 + .45, z1 - .45]]));
      const tube = new T.ExtrudeGeometry(shell, {depth: -.1 - BRACKET_X - .05, bevelEnabled: false}); tube.applyMatrix4(toBracket); tube.translate(.05, 0, 0); put(steel, tube);
      behind(dark, [y0 - .3, y1 + .3], [z0 - .3, z1 + .3], -.08);
      S(shroud).box([BRACKET_X + .9, DP.tongue.y[0], z0 + DP.tongue.z[1]], [-.08, DP.tongue.y[1], z1 - DP.tongue.z[0]]);
    }
    // The fin stack behind the vents, dark beyond it.
    const [fy0, fy1] = [VENTS.y[0] + .1, VENTS.y[1] - .1], zLow = VENTS.top - (VENTS.count - 1) * VENTS.pitch - VENTS.width;
    for (let z = zLow + .4; z < VENTS.top - .2; z += FINS.pitch) S(steel).box([FINS.x[0], fy0, z - FINS.t / 2], [FINS.x[1], fy1, z + FINS.t / 2]);
    behind(dark, [fy0 - .3, fy1 + .3], [zLow - .3, VENTS.top + .3], FINS.x[1] + .05);
    // Pan-head screws, 0.35 mm proud: within the case's slot frame.
    for (const [y, z, r] of BRACKET_SCREWS) {
      const lathe = new T.LatheGeometry([[r, 0], [r * .95, .22], [r * .7, .33], [0, .35]].map(([a, b]) => new T.Vector2(a, b)), 16);
      lathe.applyMatrix4(new T.Matrix4().set(0, -1, 0, BRACKET_X, 1, 0, 0, y, 0, 0, 1, z, 0, 0, 0, 1)); put(steel, lathe);
      for (const [dy, dz] of [[1, 0], [0, 1]]) {
        const a = r * .45, b = r * .09, x = BRACKET_X - .36;
        S(dark).quad([x, y - a * dy - b * dz, z - a * dz - b * dy], [x, y + a * dy - b * dz, z + a * dz - b * dy], [x, y + a * dy + b * dz, z + a * dz + b * dy], [x, y - a * dy + b * dz, z - a * dz + b * dy], [-1, 0, 0]);
      }
    }
  }

  for (const [m, s] of surfaces) put(m, s.geometry(), m === pcb ? PCB_FACE : undefined);
  for (const [m, parts] of batches) {
    const mesh = new T.Mesh(mergeGeometries(T, parts), m);
    mesh.name = `PowerColor R9700 · ${m.name}`; mesh.castShadow = m !== dark && m !== print; mesh.receiveShadow = true;
    root.add(mesh);
  }

  // ---- impeller -------------------------------------------------------------------------------
  // Its own group at the fan's centre in the face's plane, spinning about its
  // local z, which runs out of the face (−y): local x is the card's x, local y its z.
  const rotor = new T.Group(); rotor.name = 'Blower impeller';
  rotor.position.set(FAN.x, FAN_FACE, FAN.z); rotor.rotation.x = Math.PI / 2;
  {
    const parts = [], I = IMPELLER;
    const hub = new T.LatheGeometry([[I.hub, I.bottom - .5], [I.hub, I.cap - 1.2], ...Array.from({length: 4}, (_, i) => {const a = (i + 1) / 4 * Math.PI / 2; return [I.hub - 1.2 + 1.2 * Math.cos(a), I.cap - 1.2 + 1.2 * Math.sin(a)];}), [0, I.cap]]
      .map(([r, z]) => new T.Vector2(r, z)), 48);
    hub.rotateX(Math.PI / 2); parts.push({geometry: hub, color: [.02, .02, .022]});
    const blades = surface(T), k = Math.tan(I.sweep * Math.PI / 180), M = 6, top = [0, 0, 1];
    for (let b = 0; b < I.blades; b++) {
      const theta0 = b / I.blades * Math.PI * 2, line = [];
      for (let m = 0; m <= M; m++) {
        const r = I.inner + (I.outer - I.inner) * m / M, th = theta0 + k * Math.log(r / I.inner);
        const c = [r * Math.cos(th), r * Math.sin(th)], t = unit([Math.cos(th) - k * Math.sin(th), Math.sin(th) + k * Math.cos(th), 0]);
        line.push({c, t, n: [-t[1], t[0], 0]});
      }
      const side = (l, s) => [l.c[0] + s * l.n[0] * I.thickness / 2, l.c[1] + s * l.n[1] * I.thickness / 2];
      for (let m = 0; m < M; m++) for (const s of [1, -1]) {
        const a = side(line[m], s), c = side(line[m + 1], s), n0 = line[m].n.map(v => v * s), n1 = line[m + 1].n.map(v => v * s);
        blades.quad([...a, I.bottom], [...c, I.bottom], [...c, I.top], [...a, I.top], n0, n1, n1, n0);
      }
      for (let m = 0; m < M; m++) {
        const [a, b2, c, d] = [side(line[m], 1), side(line[m + 1], 1), side(line[m + 1], -1), side(line[m], -1)];
        blades.quad([...a, I.top], [...b2, I.top], [...c, I.top], [...d, I.top], top);
      }
      for (const [l, s] of [[line[M], 1], [line[0], -1]]) {
        const a = side(l, 1), c = side(l, -1), n = l.t.map(v => v * s);
        blades.quad([...a, I.bottom], [...c, I.bottom], [...c, I.top], [...a, I.top], n);
      }
    }
    parts.push({geometry: blades.geometry(), color: [.007, .007, .008]});
    const badge = surface(T); badge.flat(BADGE, [], (u, v) => [u, v, I.cap + .04], top);
    parts.push({geometry: badge.geometry(), color: [.78, .79, .8]});
    const mesh = new T.Mesh(mergeGeometries(T, parts), material('Impeller', {color: 0xffffff, vertexColors: true, roughness: .55, metalness: .15}));
    mesh.name = 'PowerColor R9700 · Impeller'; mesh.castShadow = mesh.receiveShadow = true;
    rotor.add(mesh);
    markings.push({parent: rotor, label: 'PowerColor', width: 28.7, height: 5.2, position: [-1, -8.6, I.cap + .06], rotation: [0, 0, 0], color: '#f2f3f4', font: 'italic 800 64px system-ui,sans-serif'});
  }
  root.add(rotor);
  return {root, markings, rotor, sockets: DISPLAY_SOCKETS};
}
