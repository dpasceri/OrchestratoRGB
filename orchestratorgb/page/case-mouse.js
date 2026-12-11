// A wired Corsair NIGHTSWORD RGB (1b1c:1b5c) lying on the MM700
// mouse pad, life size; its cable runs to the USB socket it is really plugged
// into: the pad's own hub, or the PC.
//
// Traced from Corsair's own pictures of the NIGHTSWORD RGB (CH-9306011): the
// straight-down top render (gallery 01, 12.58 px/mm at the 129 mm length) for
// the plan: the outline, the buttons' seams, the channel, the DPI buttons on
// the left ridge, the thumb rest's edge, the wheel and the two profile buttons
// behind it, the logo; the right-side render (gallery 14, 13.9 px/mm along and
// 14.3 up at 129 x 43.8 mm) for the spine's silhouette, the shell's lower edge,
// the grip panel, the cable's boot and ring and the right windows; the bottom
// render (gallery 17, 12.9 px/mm) for the base's edge, the five glide pads, the
// weight bay and its hexagonal door and the sensor window; the rear render
// (gallery 15) for the bar round the tail. Corsair's quick start guide
// (49-001783 AA) names the buttons (profile up and down in the channel, DPI up
// and down on the ridge, forward and back over the sniper button, the DPI
// indicator) and its top drawing lies on the top render within a millimetre.
// The left side, which no straight-on picture shows, is read from Legit
// Reviews' and KitGuru's side, front and rear photos through a camera fitted
// to each by the mouse's outline: the shell's lower edge, the side buttons, the
// sniper button, the indicator, the two front-left windows, the rear-left window
// and where the thumb rest's textured face meets the wall.
// Corsair gives 129 x 86 x 43.8 mm; the top render at 129 mm long is 84.2 mm
// wide, and that is drawn. The renders disagree on the wheel by 2 mm: the top
// render and the guide put its centre 24.4 mm from the nose, the side render
// further back; the top's is drawn.
// Estimates: the shell's section between the traced plan, spine and lower
// edges (a rounded square), the lower body's section from the shell's edge to
// the base's (a quarter ellipse), the thumb rest's scoop and lip height, how far
// the side buttons stand out (2.3 mm, from the strip the top render shows), the
// feet's 0.7 mm, the wheel's height, the textures' pitch (the palm's grooves
// 2.83 mm apart, measured on the top render; the grips' dimples).
// The four lights keep the order seen by eye on a real mouse: the front
// windows (one on the right, two on the left), the
// wheel, the palm logo, the rear (the bar round the tail and a window on each
// rear corner). The DPI indicator is the mouse's own and is not streamed, so
// it is drawn as unlit glass, as is the sensor. Pure geometry: no DOM or network.
// Case millimeters (+X front, +Y up, +Z glass side); the mouse's own axes are
// +X its nose, +Y up, +Z its right; t is millimeters back from the nose.
import { onPad, padToCase, PAD_DIMENSIONS } from './case-mousepad.js';
import { BUILD } from './case-build.js';

// Where it rests is this PC's own, said in its build (orchestratorgb/pc/build.py, `poses`):
// its middle on the desk and its turn about the upright, its nose toward the
// case's front with no turn. It lies on the pad, so its height is the pad's.
const [MOUSE_X, MOUSE_Z, MOUSE_TURN] = BUILD.poses.mouse;
export const MOUSE_POSE = Object.freeze({position: [MOUSE_X, PAD_DIMENSIONS.height, MOUSE_Z], rotationY: MOUSE_TURN});

const clamp = (v, a, b) => Math.min(b, Math.max(a, v)), lerp = (a, b, k) => a + (b - a) * k;
const frac = x => x - Math.floor(x), smoothstep = (e0, e1, x) => {const k = clamp((x - e0) / (e1 - e0), 0, 1); return k * k * (3 - 2 * k);};
// Monotone cubic through [t, value] samples.
function profile(points) {
  const x = points.map(p => p[0]), y = points.map(p => p[1]), n = x.length, d = [], m = [];
  for (let i = 0; i < n - 1; i++) d.push((y[i + 1] - y[i]) / (x[i + 1] - x[i]));
  m.push(d[0]); for (let i = 1; i < n - 1; i++) m.push(d[i - 1] * d[i] <= 0 ? 0 : (d[i - 1] + d[i]) / 2); m.push(d[n - 2]);
  for (let i = 0; i < n - 1; i++) {
    if (!d[i]) {m[i] = m[i + 1] = 0; continue;}
    const a = m[i] / d[i], b = m[i + 1] / d[i], s = a * a + b * b;
    if (s > 9) {m[i] = 3 * a * d[i] / Math.sqrt(s); m[i + 1] = 3 * b * d[i] / Math.sqrt(s);}
  }
  return t => {
    t = clamp(t, x[0], x[n - 1]); let i = 0; while (i < n - 2 && t > x[i + 1]) i++;
    const h = x[i + 1] - x[i], u = (t - x[i]) / h, u2 = u * u, u3 = u2 * u;
    return (2 * u3 - 3 * u2 + 1) * y[i] + (u3 - 2 * u2 + u) * h * m[i] + (3 * u2 - 2 * u3) * y[i + 1] + (u3 - u2) * h * m[i + 1];
  };
}
// The [low, high] span of a convex polygon of [u, y] points at u, or null.
function spanAt(poly, u) {
  let lo = Infinity, hi = -Infinity;
  for (let i = 0; i < poly.length; i++) {
    const [u0, y0] = poly[i], [u1, y1] = poly[(i + 1) % poly.length];
    if ((u - u0) * (u - u1) > 0 || u0 === u1) continue;
    const y = y0 + (y1 - y0) * (u - u0) / (u1 - u0); lo = Math.min(lo, y); hi = Math.max(hi, y);
  }
  return lo <= hi ? [lo, hi] : null;
}

// ---- traced data --------------------------------------------------------------
const LENGTH = 129, NOSE = LENGTH / 2;
// Plan: half widths of the upper shell from the channel's axis, right and left.
// Up to 14 mm they are the two buttons' slanted front edges.
const RIGHT = profile([[0, 6.5], [2, 8.7], [5, 12], [8, 15.7], [11, 19.4], [13, 21.9], [14.5, 23.6], [16, 24.9], [18, 26.2], [20, 27.24], [25, 29], [30, 30.27], [35, 31.21], [40, 31.99], [45, 32.63], [50, 33.1], [55, 33.42], [60, 33.69], [65, 33.85], [70, 33.81], [75, 33.65], [80, 33.32], [85, 32.83], [90, 32.16], [95, 31.51], [100, 30.52], [103, 29.69], [106, 28.75], [109, 27.58], [112, 26.13], [115, 24.46], [118, 22.35], [120, 20.74], [122, 18.85], [124, 16.61], [125, 15.29], [126, 13.67], [127, 11.78], [128, 8.93], [128.6, 5.6], [129, 1]]);
// The left side: the left button's front edge, the ridge with the DPI buttons,
// the edge of the palm over the thumb rest, the tail.
const LEFT = profile([[0, 6.5], [2, 9.3], [5, 12.9], [8, 16.8], [11, 20.7], [13, 23.4], [14, 24.6], [15, 25.6], [16, 26.85], [17, 27.69], [18, 28.25], [20, 29.15], [22, 29.86], [24, 30.52], [26, 31.04], [28, 31.37], [30, 31.65], [32, 31.91], [35, 32.15], [40, 32.1], [50, 31.7], [60, 31.2], [66, 30.6], [75, 29.9], [85, 28.9], [95, 27.6], [102, 26.4], [106, 25.6], [109, 24.85], [112, 23.65], [115, 22.24], [118, 20.37], [120, 18.68], [122, 16.59], [124, 13.96], [125, 12.42], [126, 10.51], [127, 8.47], [128, 5.47], [128.6, 3.2], [129, .6]]);
// The thumb rest's outer edge.
const WING = profile([[39.5, 32.4], [41, 35.29], [42, 37.12], [43, 39.16], [44, 41.14], [45, 43.27], [46, 45.23], [47, 46.63], [48, 47.6], [49, 48.27], [50, 48.83], [52, 49.58], [54, 49.97], [56, 50.09], [60, 50.03], [65, 49.84], [70, 49.64], [75, 49.33], [80, 49.01], [81, 48.86], [82, 48.54], [83, 47.92], [84, 47.04], [85, 46.03], [86, 44.9], [88, 42.73], [90, 40.62], [92, 38.58], [94, 36.57], [96, 34.61], [98, 32.73], [100, 31.02], [102, 29.49], [104, 28.11], [106, 26.76], [108, 25.24]]);
// Side: the spine (Corsair's right view, its silhouette at 13.9 px/mm along and 14.3 up).
const TOP = profile([[0, 15.4], [1, 17.78], [2, 18.63], [4, 20.33], [6, 21.89], [8, 23.43], [10, 24.9], [12, 26.28], [14, 27.55], [16, 28.81], [18, 30.2], [20, 31.6], [22, 32.7], [24, 33.6], [26, 34.4], [28, 35.1], [30, 35.85], [32, 36.73], [34, 37.5], [36, 38.2], [38, 38.81], [40, 39.48], [42, 40.25], [44, 40.97], [46, 41.61], [48, 42.17], [50, 42.6], [52, 43.06], [54, 43.35], [56, 43.57], [58, 43.75], [62, 43.8], [66, 43.8], [68, 43.77], [70, 43.71], [72, 43.59], [74, 43.38], [76, 43.14], [78, 42.86], [80, 42.51], [82, 42.08], [84, 41.64], [86, 41.23], [88, 40.7], [90, 40.14], [92, 39.53], [94, 38.85], [96, 38.11], [98, 37.36], [100, 36.45], [102, 35.51], [104, 34.53], [106, 33.47], [108, 32.31], [110, 31.09], [112, 29.81], [114, 28.34], [116, 26.74], [118, 25.13], [120, 23.21], [122, 21.15], [124, 18.87], [125, 17.69], [126, 16.37], [127, 14.98], [128, 13.54], [129, 11.94]]);
// The right shell's lower edge, just over the dark gap to the lower body (right view).
const CREASE_R = profile([[0, 13.2], [3, 12.6], [6.5, 12.2], [9.5, 12.4], [12.5, 13.1], [15.5, 13.7], [18.5, 14.7], [21.5, 16.4], [24.5, 17.9], [27.5, 19.1], [30.5, 20.1], [33.5, 21.3], [36.5, 22.1], [39.5, 22.85], [42.5, 23.4], [45.5, 23.8], [48.5, 24.2], [51.5, 24.35], [54.5, 24.5], [57.5, 24.45], [60.5, 24.35], [63.5, 24.1], [66.5, 23.9], [69.5, 23.45], [72.5, 22.95], [75.5, 22.65], [78.5, 22.05], [81.5, 21.3], [84.5, 20.4], [87.5, 19.05], [90.5, 18.15], [93.5, 17.15], [96.5, 16], [99.5, 14.75], [102.5, 13.5], [105.5, 12.35], [108.5, 11.45], [111.5, 10.5], [114.5, 10.2], [118, 10.15], [121, 10.2], [124, 10.5], [127, 10.9], [129, 11.5]]);
// The left shell's lower edge: the foot of the DPI ridge, then the palm's edge
// over the side buttons, falling to the tail (the review's left photos, cameras fitted).
const CREASE_L = profile([[0, 13.2], [6.5, 12.4], [10, 13.4], [13, 16], [15, 20.5], [20, 26], [25, 30], [30, 33.2], [36, 35.4], [42, 37.2], [50, 38.5], [60, 38.9], [69, 38.8], [78, 38.3], [85, 37.4], [90, 35.6], [94, 33.4], [98, 30.6], [103, 26], [107.5, 22], [111.5, 18.6], [115.5, 15.8], [119, 13.6], [122.5, 12], [126, 11.3], [129, 11.5]]);
// The channel between the buttons and the glossy spine behind them.
const CHANNEL = profile([[0, 6.45], [20, 6.45], [40, 6.4], [54, 6.3], [70, 6.15], [86, 6.0], [94, 5.9]]);
const LMB_EDGE = 25;                       // where the left button's top meets the DPI ridge
// The palm's front edge, a straight line on each side in plan, then down the right side.
const SEAM_L = [[54, 6.5], [66.4, 31]], SEAM_R = [[53.9, 6], [66, 30]];
const SEAM_R_SIDE = [[66, 34], [68.3, 29], [70, 24.3]];
// The spine's slanted end: from its left edge to its tip on the right.
const SPINE_END = [[85.5, -6.0], [93.3, 5.4]];
// The DPI buttons' slanted ends on the ridge: [t at the top of the ridge, t at its foot].
const RIDGE = [[14.2, 15.2], [31.2, 34.6], [44.3, 50.6]];
// The wheel and the two profile buttons behind it, in the channel (top view).
const WHEEL = {t: 24.4, r: 10.6, y: 26.9, width: 8.2, z: -.2};
const PROFILE_UP = [[37.2, -4.1], [37.2, 4.1], [50.9, 4.1], [52.4, 0], [50.9, -4.1]];
const PROFILE_DOWN = [[52.3, -4.1], [53.8, 0], [52.3, 4.1], [67.6, 4.1], [69.6, -4.1]];
// The base plate's edge and its feet, [t, z] (Corsair's bottom view, 12.9 px/mm).
const BASE_OUTLINE = [[19.6, 7.75], [26.5, 21.5], [29, 23.6], [33, 24.5], [40, 24.8], [60, 25], [80, 25], [95, 24.6], [102, 24.2], [107, 23.6], [109.5, 23], [113, 21.8], [117.5, 20], [120.5, 17.6], [122.5, 15.6], [124.6, 10.5], [125.6, 4], [126, -1], [125.4, -6], [124.2, -10], [122.5, -14], [120.4, -17.5], [118.5, -20], [116, -22.3], [113.5, -24], [111, -25.6], [108.5, -27], [106, -29.2], [102.5, -31], [96.5, -32.5], [95.5, -33.5], [42.5, -33.5], [40.5, -33], [38, -25], [31, -24.5], [26, -23.5], [19.6, -9.1]];
const FEET = [
  [[22.5, -7], [22.5, -22.5], [24.5, -25.2], [38.5, -25.4], [32.5, -7]],
  [[22, -4.5], [22, 15.5], [24.5, 20.6], [40.5, 20.8], [31.5, -4.5]],
  [[96, -23.8], [104.5, -5], [119.5, -5], [119.5, -16], [111, -22.5]],
  [[104.5, -3], [92.5, 21.6], [101, 22], [113, 18.5], [119.5, 13], [119.8, -3]],
  [[44, -35.8], [44, -46.4], [46.6, -49.6], [80, -50], [92.8, -36.2]],
];
const DOOR_FRAME = [[35, -2.5], [50.5, -30], [82.5, -30], [97.5, -2.5], [83, 26.5], [50.5, 26.5]];
const DOOR = [[47.5, -2.5], [58, -21.5], [81.5, -21.5], [90, -2.5], [81.5, 16.5], [58, 16.5]];
const SENSOR = {t: 66.5, z: -2.5, length: 6.5, width: 4};
const PLATE = .7;                          // the base plate's height over the feet's glide faces
const GAP = 1.1;                           // the dark gap under the shell's lower edge

// ---- the upper shell ----------------------------------------------------------
// Across the shell sigma runs from -PI/2 (left lower edge) through 0 (the
// channel's axis, the top) to PI/2 (right lower edge): a rounded square
// section (exponent 2.6) between the spine and each lower edge.
const P = 1 / 1.3, HALF = Math.PI / 2;
const widthAt = (t, side) => side > 0 ? RIGHT(t) : LEFT(t);
const creaseAt = (t, side) => side > 0 ? CREASE_R(t) : CREASE_L(t);
// The silhouette is the shell's height at the channel's edge, not its axis.
function spineHeight(t, side) {
  if (t > 95) return TOP(t);
  const W = widthAt(t, side), C = creaseAt(t, side), cw = CHANNEL(t);
  const k = Math.cos(Math.asin(Math.min(1, cw / Math.max(W, cw + .01)) ** (1 / P))) ** P;
  return C + (TOP(t) - C) / Math.max(.6, lerp(k, 1, smoothstep(86, 95, t)));
}
function shellPoint(t, sigma) {
  const side = sigma < 0 ? -1 : 1, a = Math.min(HALF, Math.abs(sigma)), W = widthAt(t, side), C = creaseAt(t, side), H = spineHeight(t, side);
  return [NOSE - t, C + (H - C) * Math.cos(a) ** P, side * W * Math.sin(a) ** P];
}
const sigmaOfZ = (t, z) => {const side = z < 0 ? -1 : 1; return side * Math.asin(Math.min(1, Math.abs(z) / widthAt(t, side)) ** (1 / P));};
const shellY = (t, z) => shellPoint(t, sigmaOfZ(t, z))[1];
function sigmaOfY(t, side, y) {
  const C = creaseAt(t, side), H = spineHeight(t, side);
  return side * Math.acos(clamp((y - C) / (H - C), 0, 1) ** (1 / P));
}
function seamSigma(t, side) {
  const [[t0, z0], [t1, z1]] = side > 0 ? SEAM_R : SEAM_L;
  if (t <= t1) return sigmaOfZ(t, side * lerp(z0, z1, clamp((t - t0) / (t1 - t0), 0, 1)));
  if (side < 0) return -HALF;
  const pts = SEAM_R_SIDE; if (t >= pts.at(-1)[0]) return HALF;
  for (let i = 1; i < pts.length; i++) if (t <= pts[i][0]) return sigmaOfY(t, 1, lerp(pts[i - 1][1], pts[i][1], (t - pts[i - 1][0]) / (pts[i][0] - pts[i - 1][0])));
  return HALF;
}
const SEAM_END = {[-1]: SEAM_L[1][0], [1]: SEAM_R_SIDE.at(-1)[0]};
const seamT = (z, side) => {const [[t0, z0], [t1, z1]] = side > 0 ? SEAM_R : SEAM_L; return t0 + (t1 - t0) * (Math.abs(z) - z0) / (z1 - z0);};
const ridgeSigma = t => sigmaOfZ(t, -LMB_EDGE);
// A point on the ridge: w from its foot (0) to its top edge (1); a slanted
// button end [t at the top, t at the foot] is a straight line in t against w.
const ridgeT = ([top, foot], w) => lerp(foot, top, w);
const ridgePoint = (t, w) => shellPoint(t, lerp(-HALF, ridgeSigma(t), w));
const spineLine = t => lerp(SPINE_END[0][1], SPINE_END[1][1], (t - SPINE_END[0][0]) / (SPINE_END[1][0] - SPINE_END[0][0]));

// ---- the lower body -------------------------------------------------------------
// A loft from just under the shell's lower edge down to the base plate's
// edge, curving in at its foot: the right side's grip panel and the front
// windows show from below. Its top edge runs just inside the shell's edge.
const lowerTop = (t, side) => [Math.max(0, widthAt(t, side) - .7), creaseAt(t, side) - GAP];
// Where a ray in plan first crosses a polygon of [t, z] points, either way.
function rayToOutline(px, pz, dx, dz, outline) {
  let best = null;
  for (let i = 0; i < outline.length; i++) {
    const [ax, az] = outline[i], [bx, bz] = outline[(i + 1) % outline.length], ex = bx - ax, ez = bz - az;
    const den = dx * ez - dz * ex; if (Math.abs(den) < 1e-9) continue;
    const s = ((ax - px) * ez - (az - pz) * ex) / den, u = ((ax - px) * dz - (az - pz) * dx) / den;
    if (u >= 0 && u <= 1 && (best === null || Math.abs(s) < Math.abs(best))) best = s;
  }
  return best === null ? [px, pz] : [px + dx * best, pz + dz * best];
}
// Its stations: down the right side from the front, round the tail, up the left.
const LOFT = (() => {
  const ts = []; for (let t = 6.6; t < 128.9; t += t < 24 || t > 116 ? .5 : .9) ts.push(t); ts.push(128.9);
  const tops = [...ts.map(t => [t, 1]), ...ts.slice().reverse().map(t => [t, -1])].map(([t, side]) => {const [w, y] = lowerTop(t, side); return {t, side, z: side * w, y};});
  return tops.map((u, i) => {
    const a = tops[Math.min(tops.length - 1, i + 1)], b = tops[Math.max(0, i - 1)];
    let nt = -(a.z - b.z), nz = a.t - b.t; const l = Math.hypot(nt, nz) || 1; nt /= l; nz /= l;
    // The inward normal: toward the axis, and backward at the front.
    if (nz * u.z > 0 || (Math.abs(u.z) < 2 && (u.t < 60) === (nt < 0))) {nt = -nt; nz = -nz;}
    const [bt, bz] = rayToOutline(u.t, u.z, nt, nz, BASE_OUTLINE);
    return Object.assign(u, {bt, bz});
  });
})();
// A point of the loft at (fractional) station i and height y, pushed `out` along its normal.
function loftAt(i, y, out = 0) {
  const i0 = clamp(Math.floor(i), 0, LOFT.length - 1), i1 = Math.min(LOFT.length - 1, i0 + 1), k = clamp(i - i0, 0, 1), A = LOFT[i0], B = LOFT[i1];
  const L = {t: lerp(A.t, B.t, k), z: lerp(A.z, B.z, k), y: lerp(A.y, B.y, k), bt: lerp(A.bt, B.bt, k), bz: lerp(A.bz, B.bz, k)};
  const s = Math.sin(Math.acos(clamp(1 - (y - PLATE) / (L.y - PLATE), -1, 1)));
  const p = [NOSE - lerp(L.bt, L.t, s), y, lerp(L.bz, L.z, s)];
  if (!out) return p;
  const q = loftAt(Math.min(LOFT.length - 1, i + .2), y), r = loftAt(Math.max(0, i - .2), y);
  const up = loftAt(i, Math.min(L.y - .02, y + .3)), dn = loftAt(i, Math.max(PLATE + .02, y - .3));
  const a = q.map((v, j) => v - r[j]), b = up.map((v, j) => v - dn[j]);
  let n = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]; const l = Math.hypot(...n) || 1; n = n.map(v => v / l);
  if (n[0] * (p[0] - (NOSE - 64)) + n[2] * (p[2] - (L.t < 64 ? 0 : -2)) < 0) n = n.map(v => -v);
  return p.map((v, j) => v + n[j] * out);
}
// The (fractional) station whose line from foot to top passes a side view's
// t (key 't', on one side) or a rear view's z (key 'z', past t = 108) at height y.
function loftIndex(side, key, value, y) {
  const at = i => {const yy = clamp(y, PLATE + .01, Math.min(LOFT[Math.floor(i)].y, LOFT[Math.min(LOFT.length - 1, Math.floor(i) + 1)].y) - .01), p = loftAt(i, yy); return key === 't' ? NOSE - p[0] : p[2];};
  const keep = i => key === 't' ? LOFT[i].side === side : LOFT[i].t > 108;
  let best = -1, err = Infinity;
  for (let i = 0; i < LOFT.length; i++) if (keep(i)) {const e = Math.abs(at(i) - value); if (e < err) {err = e; best = i;}}
  let lo = Math.max(0, best - 1), hi = Math.min(LOFT.length - 1, best + 1);
  if ((at(lo) - value) * (at(hi) - value) > 0) return best;
  for (let k = 0; k < 24; k++) {const mid = (lo + hi) / 2; if ((at(lo) - value) * (at(mid) - value) <= 0) hi = mid; else lo = mid;}
  return (lo + hi) / 2;
}

// ---- the thumb rest -------------------------------------------------------------
// Its textured face leaves the wall along this line (y against t): under the
// sniper button at the front, under the back button, then down to the tail.
const THUMB_IN = profile([[40, 8.6], [49, 8.8], [51.5, 13], [54.5, 22], [57.5, 27.2], [60, 27.6], [80, 27.8], [86, 27.2], [92, 25], [98, 20.6], [103, 16.2], [106, 12.6], [108.4, 9]]);
const LIP = 8.4;                           // the glossy lip's top over the rest's outer edge
// The left wall's lower body under the thumb rest starts at the rest's inner line.

// ---- side buttons, sniper button and DPI indicator (left side, side view t and y) ----
const FORWARD = [[40, 33.9], [58.4, 34.8], [58.4, 28.4], [40.6, 28.1]];
const BACK = [[58.8, 34.8], [73.6, 33.6], [75.4, 31.3], [74.4, 28.8], [58.8, 28.4]];
const SNIPER = [[35.6, 26], [56.8, 26.2], [50.8, 9.4], [35.4, 9.2]];
const INDICATOR = [
  [[26.25, 25.06], [29.6, 25.88], [29.79, 23.8], [26.33, 23.3]],
  [[30.68, 26.66], [34.13, 27.35], [34.11, 25.16], [30.77, 24.47]],
  [[34.99, 28.11], [38.64, 28.64], [38.62, 26.24], [34.97, 25.6]],
];
// ---- lit windows ----
// Front (LED 0): one on the right, two on the left; rear (LED 3): the bar round the tail and one window each side.
const WINDOWS = {
  frontRight: [[11.5, 7.9], [11.5, 8.7], [18.3, 9.4], [23.8, 3]],
  frontLeftA: [[9.8, 13], [15.2, 15], [20.9, 5.6], [17.7, 5.2]],
  frontLeftB: [[21.6, 17.7], [30.3, 20.4], [28.8, 7.4], [26.6, 6.3]],
  rearRight: [[97, 3.4], [97.4, 9.4], [111, 4.2], [111, 3.5]],
  rearLeft: [[109.3, 9.35], [121.9, 6.45], [122, 4.84], [111.4, 5.55]],
  rearBar: [[-13.5, 6.6], [17.5, 6.8], [17.5, 3.1], [-13.5, 2.9]],
};
// ---- the right side's grip panel (side view t and y) ----
const GRIP = [[22.6, 8.5], [24.5, 13.2], [28, 15.6], [34.5, 17.5], [44.5, 18.9], [54.5, 19.3], [64.5, 19.2], [74.5, 19.3], [84.5, 18.6], [89.5, 17.5], [93.5, 15.5], [96, 11], [96, 5], [94, 2], [30, 1.8], [24.5, 3], [22.6, 5.5]];
// ---- the logo on the palm (traced from the top view; t and z) ----
const SAILS = [
  [[105, .8], [105.8, 2.4], [107.3, 4.7], [108.8, 6.7], [110, 7.9], [110.7, 8.2], [111.7, 7.9], [112.6, 7.3], [112.2, 6.8], [111.9, 5.9], [111.8, 4.3], [112, 2.5], [112.1, 1.4], [112.6, -1.2], [113.3, -4.3], [113.8, -6.2], [113.1, -5.7], [111.8, -4.8], [110.6, -4.5], [109.6, -4.5], [108.2, -4.8], [107.6, -5], [109.1, -1.9], [110.7, -1.8], [110, -1.6], [108.5, -1.6], [107.6, -1.7], [106.4, -2.1], [108.2, 1.2], [109.8, 1.3], [110.6, 1.3], [109.1, 1.7], [107.6, 1.7], [106.3, 1.4]],
  [[102.7, 1.7], [103.8, 3.6], [104.5, 4.6], [105.4, 5.5], [106.2, 6], [106.9, 6.2], [107.7, 5.8], [107.1, 5.4], [106.5, 4.6], [105.5, 2.5], [104.5, 2.3], [103.6, 2]],
  [[104.6, -1.5], [105.3, .1], [105.7, .5], [106.6, .9], [107.4, 1], [106.9, -.6], [105.5, -1], [104.9, -1.3]],
  [[106, -4.4], [106.9, -2.6], [107.8, -2.1], [108.4, -2.1], [108, -3.7], [107, -3.9]],
];
// ---- the cable: its boot out of the chin, a knurled ring, the braid ----
const BOOT = {from: 52, to: 68.3, r: 2.65, y: 5.9}, RING = {to: 72.5, r: 2.7}, CABLE_R = 1.43, CABLE_Y = 5.3;

// ---- grey-level patterns as tiling data textures (no canvas needed) ------------
function pattern(T, w, h, value) {
  const data = new Uint8Array(w * h * 4);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {const v = Math.round(255 * value((x + .5) / w, (y + .5) / h)), i = (y * w + x) * 4; data[i] = data[i + 1] = data[i + 2] = v; data[i + 3] = 255;}
  const texture = new T.DataTexture(data, w, h); texture.wrapS = texture.wrapT = T.RepeatWrapping;
  texture.magFilter = T.LinearFilter; texture.minFilter = T.LinearMipmapLinearFilter; texture.generateMipmaps = true; texture.anisotropy = 8; texture.needsUpdate = true;
  return texture;
}
// Triangular lattice in cell units: one tile is 1 wide and sqrt(3) tall.
function lattice(u, v) {const y = v * Math.sqrt(3), b = y / (Math.sqrt(3) / 2), a = u - b / 2; return {a, b};}
// The palm's rubber: a short groove at the middle of every lattice edge.
function dashValue(u, v) {
  const {a, b} = lattice(u, v); let groove = 0;
  for (const [across, along] of [[b, a], [a, b], [a + b, b]]) {
    const d = Math.abs(across - Math.round(across)) * .866, f = frac(along);
    if (f > .2 && f < .8) groove = Math.max(groove, 1 - smoothstep(.06, .12, d));
  }
  return 1 - .5 * groove;
}
// The side grips' rubber: small round dimples on the same lattice.
function dotValue(u, v) {
  const {a, b} = lattice(u, v); let best = 9;
  for (const da of [0, 1]) for (const db of [0, 1]) {const na = Math.floor(a) + da, nb = Math.floor(b) + db, x = (a - na) + (b - nb) / 2, y = (b - nb) * .866; best = Math.min(best, Math.hypot(x, y));}
  return 1 - .32 * (1 - smoothstep(.2, .27, best));
}
// Perforated light window: round holes on the same lattice.
function meshValue(u, v) {
  const {a, b} = lattice(u, v); let best = 9;
  for (const da of [0, 1]) for (const db of [0, 1]) {const na = Math.floor(a) + da, nb = Math.floor(b) + db, x = (a - na) + (b - nb) / 2, y = (b - nb) * .866; best = Math.min(best, Math.hypot(x, y));}
  return .1 + .9 * (1 - smoothstep(.3, .37, best));
}
// The wheel's tread, u round the tire and v across it: a straight middle
// groove and on each half a chain of angled links (the guide's drawing).
function treadValue(u, v) {
  const w = Math.abs(v - .5) * 2, f = frac(u), side = v < .5 ? 0 : .5, g = frac(f + side);
  if (w < .07) return 0;
  if (w > .9) return .7;
  const zig = .25 + .5 * Math.abs(2 * g - 1);
  return Math.abs(w - zig) < .1 || (Math.abs(g - .5) < .07 && w > .55) ? .15 : 1;
}

export function createCaseMouse(T) {
  const root = new T.Group(); root.name = `${LENGTH} mm NIGHTSWORD RGB mouse`;
  root.position.fromArray(MOUSE_POSE.position); root.rotation.y = T.MathUtils.degToRad(MOUSE_POSE.rotationY);
  const dashes = pattern(T, 64, 111, dashValue), dots = pattern(T, 64, 111, dotValue), perforation = pattern(T, 64, 111, meshValue), tread = pattern(T, 64, 64, treadValue);
  tread.repeat.set(28, 1);
  const matte = new T.MeshStandardMaterial({color: 0x101114, metalness: .08, roughness: .6});
  const palmRubber = new T.MeshStandardMaterial({color: 0x17181c, metalness: .04, roughness: 1, map: dashes, roughnessMap: dashes});
  const gripRubber = new T.MeshStandardMaterial({color: 0x17181c, metalness: .04, roughness: 1, map: dots, roughnessMap: dots});
  const seam = new T.MeshBasicMaterial({color: 0x030304, side: T.DoubleSide, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4});
  const gloss = new T.MeshStandardMaterial({color: 0x07080a, metalness: .35, roughness: .13});
  const base = new T.MeshStandardMaterial({color: 0x0b0c0e, roughness: .9, side: T.DoubleSide});
  const glide = new T.MeshStandardMaterial({color: 0x050506, roughness: .45});
  const tire = new T.MeshStandardMaterial({color: 0x222428, metalness: 0, roughness: .92, bumpMap: tread, bumpScale: 3});
  const knurl = new T.MeshStandardMaterial({color: 0x2a2c30, metalness: .7, roughness: .45});
  const cableMaterial = new T.MeshStandardMaterial({color: 0x111214, roughness: .7});
  // The DPI indicator and the sensor are the mouse's own and are not streamed: unlit glass.
  const glass = new T.MeshStandardMaterial({color: 0x0c1c28, metalness: .3, roughness: .2, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2});
  const led = map => new T.MeshBasicMaterial({color: 0, toneMapped: false, side: T.DoubleSide, map, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2});
  const leds = [led(perforation), led(null), led(null), led(perforation)];
  const [front, wheel, logo, rear] = leds;
  function add(geometry, material, name) {
    const m = new T.Mesh(geometry, material); m.name = name; m.castShadow = !leds.includes(material); m.receiveShadow = true; root.add(m); return m;
  }
  // Indexed mesh from a grid of points, its faces turned away from `inside`
  // (a point within the mouse), or toward it when `facing` is -1.
  function grid(rows, {uv = () => [0, 0], inside = [0, 12, -2], facing = 1, close = false} = {}) {
    if (close) rows = [...rows, rows[0]];
    const n = rows.length, m = rows[0].length, positions = [], uvs = [], index = [];
    rows.forEach((row, i) => row.forEach((p, j) => {positions.push(...p); uvs.push(...uv(close && i === n - 1 ? 0 : i, j));}));
    let score = 0;
    for (let i = 0; i < n - 1; i++) for (let j = 0; j < m - 1; j++) {
      const a = i * m + j, b = (i + 1) * m + j, c = b + 1;
      const [pa, pb, pc] = [a, b, c].map(k => positions.slice(3 * k, 3 * k + 3)), u = pb.map((v, k) => v - pa[k]), w = pc.map((v, k) => v - pa[k]);
      score += (u[1] * w[2] - u[2] * w[1]) * (pa[0] - inside[0]) + (u[2] * w[0] - u[0] * w[2]) * (pa[1] - inside[1]) + (u[0] * w[1] - u[1] * w[0]) * (pa[2] - inside[2]);
    }
    const flip = score * facing < 0;
    for (let i = 0; i < n - 1; i++) for (let j = 0; j < m - 1; j++) {
      const a = i * m + j, b = (i + 1) * m + j, c = b + 1, d = a + 1;
      index.push(...(flip ? [a, c, b, a, d, c] : [a, b, c, a, c, d]));
    }
    const geometry = new T.BufferGeometry();
    geometry.setAttribute('position', new T.Float32BufferAttribute(positions, 3)); geometry.setAttribute('uv', new T.Float32BufferAttribute(uvs, 2));
    geometry.setIndex(index); geometry.computeVertexNormals(); return geometry;
  }
  // Texture coordinates by distance along the surface (u across the rows, v
  // along them), so a pattern's pitch holds on steep faces.
  function arcUV(rows, center = 0, su = 1.7, sv = 2.94, swap = false) {
    const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]), v = rows.map(() => []), u = rows.map(() => []);
    rows.forEach((row, i) => row.forEach((p, j) => {v[i][j] = i ? v[i - 1][j] + dist(p, rows[i - 1][j]) : 0;}));
    rows.forEach((row, i) => {const c = Math.min(center, row.length - 1); u[i][c] = 0; for (let j = c + 1; j < row.length; j++) u[i][j] = u[i][j - 1] + dist(row[j], row[j - 1]); for (let j = c - 1; j >= 0; j--) u[i][j] = u[i][j + 1] - dist(row[j], row[j + 1]);});
    return swap ? (i, j) => [v[i][j] / su, u[i][j] / sv] : (i, j) => [u[i][j] / su, v[i][j] / sv];
  }
  // The palm's dashes lie along the mouse, 2.83 mm apart; the grips' dimples 1.45 mm apart.
  const PALM_UV = [2.83, 2.83 * Math.sqrt(3)], DOT_UV = [1.45, 1.45 * Math.sqrt(3)];
  const span = (a, b, step = .8) => {const n = Math.max(2, Math.ceil(Math.abs(b - a) / step)); return Array.from({length: n + 1}, (_, i) => a + (b - a) * i / n);};
  const shellRows = (ts, lo, hi, n) => ts.map(t => {const a = lo(t), b = hi(t); return Array.from({length: n + 1}, (_, j) => shellPoint(t, lerp(a, b, j / n)));});
  const V = p => new T.Vector3(...p);
  function shellNormal(t, s) {
    const du = V(shellPoint(t + .05, s)).sub(V(shellPoint(t - .05, s))), dv = V(shellPoint(t, s + .002)).sub(V(shellPoint(t, s - .002)));
    const n = new T.Vector3().crossVectors(du, dv).normalize();
    return n.dot(V(shellPoint(t, s)).sub(V([0, 12, -2]))) < 0 ? n.negate() : n;
  }
  // A thin dark ribbon along [t, sigma] points on the shell.
  function shellSeam(points, name, width = .45) {
    const rows = [-1, 1].map(k => points.map(([t, s], i) => {
      const p = V(shellPoint(t, s)), [t2, s2] = points[Math.min(points.length - 1, i + 1)], [t1, s1] = points[Math.max(0, i - 1)];
      const along = V(shellPoint(t2, s2)).sub(V(shellPoint(t1, s1))).normalize(), normal = shellNormal(t, s), across = new T.Vector3().crossVectors(along, normal).normalize();
      return p.addScaledVector(across, k * width / 2).addScaledVector(normal, .04).toArray();
    }));
    return add(grid(rows), seam, name);
  }
  // A panel on the lower body: a convex polygon of [u, y] (u a side view's t,
  // or for key 'z' a rear view's z), pushed `out` along the surface's normal.
  function lowerRows(side, key, poly, out, nu, nv) {
    const us = poly.map(p => p[0]), u0 = Math.min(...us), u1 = Math.max(...us), rows = [];
    for (let i = 0; i <= nu; i++) {
      const u = lerp(u0 + 1e-3, u1 - 1e-3, i / nu), [lo, hi] = spanAt(poly, u) ?? [0, 0], row = [];
      for (let j = 0; j <= nv; j++) {const y = lerp(lo, hi, j / nv); row.push(loftAt(loftIndex(side, key, u, y), y, out));}
      rows.push(row);
    }
    return rows;
  }
  function lowerPanel(side, key, poly, material, name, {out = .2, nu = 14, nv = 6, uv = [1.99, 1.15]} = {}) {
    const rows = lowerRows(side, key, poly, out, nu, nv), along = arcUV(rows, 0, uv[0], uv[1]);
    return add(grid(rows, {uv: (i, j) => along(i, j).reverse(), inside: [0, 12, 0]}), material, name);
  }
  // A button standing `rise` proud of the lower body: its face, and a skirt down to the wall.
  function lowerButton(side, poly, rise, name) {
    const nu = 16, nv = 8, face = lowerRows(side, 't', poly, rise, nu, nv), wall = lowerRows(side, 't', poly, 0, nu, nv);
    add(grid(face, {inside: [0, 14, 0]}), gloss, name);
    const ring = [...face.map(r => r[0]), ...face.at(-1), ...face.map(r => r.at(-1)).reverse(), ...face[0].slice().reverse()];
    const foot = [...wall.map(r => r[0]), ...wall.at(-1), ...wall.map(r => r.at(-1)).reverse(), ...wall[0].slice().reverse()];
    add(grid(ring.map((p, i) => [p, foot[i]]), {inside: [0, 14, 0]}), gloss, name + ' side');
    // The dark gap it stands in: the skirt's half next to the wall.
    add(grid(ring.map((p, i) => [foot[i], V(foot[i]).lerp(V(p), .45).toArray()]), {inside: [0, 14, 0]}), seam, name + ' gap');
  }

  // ---- buttons, DPI ridge and palm -------------------------------------------
  const lmbEnd = seamT(LMB_EDGE, -1);
  add(grid(shellRows(span(0, lmbEnd, .7), t => t < 14 ? -HALF : ridgeSigma(t), t => Math.min(sigmaOfZ(t, -CHANNEL(t)), t > 54 ? seamSigma(t, -1) : 0), 18)), matte, 'Left button');
  add(grid(shellRows(span(0, SEAM_END[1], .7), t => Math.max(sigmaOfZ(t, CHANNEL(t)), t > 53.9 ? seamSigma(t, 1) : 0), () => HALF, 26)), matte, 'Right button');
  for (const [from, to, name] of [[RIDGE[0], RIDGE[1], 'DPI up button'], [RIDGE[1], RIDGE[2], 'DPI down button']])
    add(grid(Array.from({length: 25}, (_, i) => Array.from({length: 13}, (_, j) => {const w = j / 12; return ridgePoint(lerp(ridgeT(from, w), ridgeT(to, w) - .35, i / 24), w);}))), matte, name);
  add(grid(shellRows(span(RIDGE[2][0], SEAM_END[-1], .6),
    t => t < RIDGE[2][1] ? lerp(ridgeSigma(t), -HALF, (t - RIDGE[2][0]) / (RIDGE[2][1] - RIDGE[2][0])) : -HALF,
    t => Math.min(ridgeSigma(t), seamSigma(t, -1)), 8)), matte, 'Left button flank');
  {
    const ts = span(54, SPINE_END[1][0], .7);
    const rows = shellRows(ts, t => t < SEAM_END[-1] ? seamSigma(t, -1) : -HALF, t => t < SPINE_END[0][0] ? sigmaOfZ(t, -CHANNEL(t)) : sigmaOfZ(t, spineLine(t)), 30);
    add(grid(rows, {uv: arcUV(rows, 30, ...PALM_UV, true)}), palmRubber, 'Palm left');
  }
  {
    const ts = span(53.9, SPINE_END[1][0], .7), rows = shellRows(ts, t => sigmaOfZ(t, CHANNEL(t)), t => seamSigma(t, 1), 34);
    add(grid(rows, {uv: arcUV(rows, 0, ...PALM_UV, true)}), palmRubber, 'Palm right');
  }
  {
    const ts = span(SPINE_END[1][0], LENGTH, .7), rows = shellRows(ts, () => -HALF, () => HALF, 64);
    add(grid(rows, {uv: arcUV(rows, 32, ...PALM_UV, true)}), palmRubber, 'Palm rear');
  }
  shellSeam(span(54, SEAM_L[1][0], .4).map(t => [t, seamSigma(t, -1)]), 'Left button seam');
  shellSeam(span(53.9, SEAM_END[1], .4).map(t => [t, seamSigma(t, 1)]), 'Right button seam');
  shellSeam(span(14.6, lmbEnd, .5).map(t => [t, ridgeSigma(t)]), 'DPI buttons seam');
  for (const ends of RIDGE.slice(1)) shellSeam(span(0, 1, .05).map(w => {const t = ridgeT(ends, w) - .17; return [t, lerp(-HALF, ridgeSigma(t), w)];}), 'DPI buttons seam');
  // The logo, printed on the palm.
  {
    const shapes = SAILS.map(points => new T.Shape(points.map(([t, z]) => new T.Vector2(z, -t))));
    const geometry = new T.ShapeGeometry(shapes, 4), q = geometry.attributes.position;
    for (let i = 0; i < q.count; i++) {const z = q.getX(i), t = -q.getY(i); q.setXYZ(i, NOSE - t, shellY(t, z) + .12, z);}
    geometry.computeVertexNormals(); add(geometry, logo, 'Palm logo LED');
  }

  // ---- channel and spine, wheel, profile buttons ----
  // The channel's floor: under the wheel's slot, then the spine's glossy face 1.4 to 1.8 mm under the shell.
  const floorY = t => t < 36.5 ? 11.5 : spineHeight(t, 1) - (t < 54 ? 1.8 : 1.4);
  for (const side of [-1, 1]) {
    const ts = span(1.5, 93.3, .6), rows = ts.map(t => {
      const z = t > SPINE_END[0][0] && side < 0 ? Math.max(-CHANNEL(t), spineLine(t)) : side * CHANNEL(t);
      const p = shellPoint(t, sigmaOfZ(t, z)); return [p, [p[0], floorY(t), p[2]]];
    });
    add(grid(rows, {inside: [0, 60, 0], facing: -1}), gloss, side < 0 ? 'Channel wall left' : 'Channel wall right');
  }
  // The spine's face is crowned a little across, as its highlight shows.
  add(grid(span(1.5, 93.3, .6).map(t => Array.from({length: 9}, (_, j) => {const u = j / 4 - 1, z = t > SPINE_END[0][0] ? lerp(Math.max(-CHANNEL(t), spineLine(t)), CHANNEL(t), (u + 1) / 2) : u * CHANNEL(t), c = z / CHANNEL(t);
    return [NOSE - t, floorY(t) + (t > 36.5 ? .5 * (1 - c * c) : 0), z];})), {inside: [0, -50, 0]}), gloss, 'Spine');
  {
    const g = new T.CylinderGeometry(WHEEL.r, WHEEL.r, WHEEL.width, 96, 1, true); g.rotateX(Math.PI / 2);
    add(g, tire, 'Scroll wheel').position.set(NOSE - WHEEL.t, WHEEL.y, WHEEL.z);
    for (const side of [-1, 1]) {
      const cap = new T.CircleGeometry(WHEEL.r - .6, 48); if (side < 0) cap.rotateY(Math.PI);
      add(cap, tire, 'Scroll wheel side').position.set(NOSE - WHEEL.t, WHEEL.y, WHEEL.z + side * WHEEL.width / 2);
      // Its light shines out of both walls of the slot, low beside the tire.
      const m = add(new T.PlaneGeometry(9.2, 4.2), wheel, 'Scroll wheel LED'); if (side > 0) m.rotateY(Math.PI);
      m.position.set(NOSE - 27.3, 18.4, side * (CHANNEL(27.3) - .05));
    }
  }
  for (const [outline, name] of [[PROFILE_UP, 'Profile up button'], [PROFILE_DOWN, 'Profile down button']]) {
    const t0 = Math.min(...outline.map(p => p[0])), t1 = Math.max(...outline.map(p => p[0])), mid = (t0 + t1) / 2;
    const top = t => spineHeight(t, 1) - .5, slope = Math.atan2(top(t0) - top(t1), t1 - t0);
    const shape = new T.Shape(outline.map(([t, z]) => new T.Vector2(NOSE - t, z)).reverse());
    const g = new T.ExtrudeGeometry(shape, {depth: 1.6, bevelEnabled: true, bevelSize: .3, bevelThickness: .3, bevelSegments: 2});
    // Its top at the shell's height less half a millimetre, tilted with the spine about its middle.
    g.rotateX(Math.PI / 2);
    const m = add(g, gloss, name), X = NOSE - mid; m.rotation.z = slope;
    m.position.set(X * (1 - Math.cos(slope)), top(mid) - .3 - X * Math.sin(slope), 0);
  }

  // ---- lower body ----
  {
    const rows = LOFT.map((s, i) => Array.from({length: 13}, (_, j) => {const phi = j / 12 * HALF; return loftAt(i, PLATE + (s.y - PLATE) * (1 - Math.cos(phi)));}));
    add(grid(rows, {inside: [0, 12, 0], close: true}), gloss, 'Lower body');
    const plate = new T.ShapeGeometry(new T.Shape(BASE_OUTLINE.map(([t, z]) => new T.Vector2(NOSE - t, z))));
    plate.rotateX(Math.PI / 2); plate.translate(0, PLATE, 0);
    add(plate, base, 'Base plate');
    // The chin under the buttons' tips, round the cable's boot.
    const chin = [[7.2, -7.4], [7.2, 7], [18.2, 9.2], [18.2, -9.6]];
    const g = new T.ExtrudeGeometry(new T.Shape(chin.map(([t, z]) => new T.Vector2(NOSE - t, z))), {depth: 10.3, bevelEnabled: true, bevelSize: .8, bevelThickness: .8, bevelSegments: 3});
    g.rotateX(-Math.PI / 2); g.scale(1, 1, -1); g.translate(0, PLATE + 1.4, 0);
    add(g, gloss, 'Chin');
  }
  // The feet, the weight door and the sensor on the base.
  for (const [k, foot] of FEET.entries()) {
    const g = new T.ExtrudeGeometry(new T.Shape(foot.map(([t, z]) => new T.Vector2(NOSE - t, z))), {depth: PLATE, bevelEnabled: false});
    g.rotateX(Math.PI / 2); g.translate(0, PLATE, 0);
    add(g, glide, k === 4 ? 'Thumb rest glide pad' : 'Glide pad');
  }
  for (const [ring, name] of [[DOOR_FRAME, 'Weight bay'], [DOOR, 'Weight door']]) {
    const path = [...ring, ring[0]], rows = [-.35, .35].map(d => path.map(([t, z], i) => {
      const [t2, z2] = path[(i + 1) % path.length], [t1, z1] = path[(i - 1 + path.length) % path.length];
      const ax = t2 - t1, az = z2 - z1, l = Math.hypot(ax, az) || 1; return [NOSE - (t - az / l * d), PLATE - .02, z + ax / l * d];
    }));
    add(grid(rows, {inside: [0, 20, 0]}), seam, name);
  }
  {
    const g = new T.CircleGeometry(1, 32); g.scale(SENSOR.length / 2, SENSOR.width / 2, 1); g.rotateX(Math.PI / 2);
    add(g, glass, 'Sensor window').position.set(NOSE - SENSOR.t, PLATE - .03, SENSOR.z);
  }

  // ---- the right side's grip panel, the left side's buttons and indicator, the windows ----
  lowerPanel(1, 't', GRIP, gripRubber, 'Right grip panel', {out: .3, nu: 48, nv: 10, uv: DOT_UV});
  lowerButton(-1, FORWARD, 2.3, 'Forward button');
  lowerButton(-1, BACK, 2.3, 'Back button');
  lowerButton(-1, SNIPER, 2.2, 'Sniper button');
  for (const cell of INDICATOR) lowerPanel(-1, 't', cell, glass, 'DPI indicator', {out: .1, nu: 3, nv: 2});
  lowerPanel(1, 't', WINDOWS.frontRight, front, 'Front right LED window');
  lowerPanel(-1, 't', WINDOWS.frontLeftA, front, 'Front left LED window');
  lowerPanel(-1, 't', WINDOWS.frontLeftB, front, 'Front left LED slot');
  lowerPanel(1, 't', WINDOWS.rearRight, rear, 'Rear right LED window');
  lowerPanel(-1, 't', WINDOWS.rearLeft, rear, 'Rear left LED window');
  lowerPanel(0, 'z', WINDOWS.rearBar, rear, 'Rear LED bar', {nu: 28});
  // The joint between the right side's panel and the tail piece.
  lowerPanel(1, 't', [[89.8, 1.2], [90.2, 1.2], [90.2, 12.5], [89.8, 12.5]], seam, 'Tail seam', {out: .05, nu: 1, nv: 8});

  // ---- the thumb rest: its textured face from the wall out to the lip, the lip, its outer wall ----
  {
    const ts = span(40, 108.4, .7);
    const inner = t => {const y = THUMB_IN(t); return loftAt(loftIndex(-1, 't', t, y), y);};
    const face = ts.map(t => {
      const p0 = inner(t), z1 = -(WING(t) - 2.4), y1 = LIP - .9;
      return Array.from({length: 13}, (_, j) => {const a = j / 12 * HALF; return [lerp(p0[0], NOSE - t, 1 - Math.cos(a)), lerp(p0[1], y1, Math.sin(a)), lerp(p0[2], z1, 1 - Math.cos(a))];});
    });
    add(grid(face, {uv: arcUV(face, 0, ...DOT_UV), inside: [0, 0, -20]}), gripRubber, 'Thumb rest');
    const lip = ts.map(t => {const W = WING(t); return [[-(W - 2.4), LIP - .9], [-(W - 1.6), LIP - .2], [-(W - .8), LIP], [-W, LIP - .6], [-(W + .15), LIP - 2.2], [-(W + .3), 4.2]].map(([z, y]) => [NOSE - t, y, z]);});
    add(grid(lip, {inside: [0, 0, -20]}), gloss, 'Thumb rest lip');
    const wall = ts.map(t => {const W = WING(t), zf = t > 96 ? -(LEFT(t) + 2) : -Math.max(33.5, Math.min(W - .6, 50.6)); return [[NOSE - t, 4.2, -(W + .3)], [NOSE - clamp(t, 40.5, 96.5), PLATE, zf]];});
    add(grid(wall, {inside: [0, 6, -25]}), gloss, 'Thumb rest outer wall');
  }

  // ---- the cable's boot and ring out of the chin ----
  {
    const boot = new T.CylinderGeometry(BOOT.r * .96, BOOT.r, BOOT.to - BOOT.from, 24); boot.rotateZ(Math.PI / 2);
    add(boot, cableMaterial, 'Cable strain relief').position.set(BOOT.from + (BOOT.to - BOOT.from) / 2, BOOT.y, 0);
    const ring = new T.CylinderGeometry(RING.r, RING.r, RING.to - BOOT.to, 24); ring.rotateZ(Math.PI / 2);
    add(ring, knurl, 'Cable ring').position.set(BOOT.to + (RING.to - BOOT.to) / 2, (BOOT.y + CABLE_Y) / 2, 0);
  }
  const cable = new T.Group(); cable.name = 'NIGHTSWORD cable';
  return {root, leds, cable, cableMaterial};
}

// The cable from the nose to a USB-A plug in `socket` (its opening's centre and
// the outward direction, case millimeters; `level` when its long side lies
// flat, as in the mouse pad's hub), or with no known socket off the pad's
// right end and under the case. Rebuilt only when the socket changes.
export function setMouseCable(T, view, socket) {
  const key = socket ? JSON.stringify([socket.position, socket.outward]) : 'floor';
  if (view.cable.userData.key === key) return;
  view.cable.userData.key = key;
  for (const child of [...view.cable.children]) {child.traverse(o => {if (o.isMesh) {o.geometry.dispose(); if (o.material !== view.cableMaterial) o.material.dispose();}}); view.cable.remove(child);}
  const add = (geometry, material, name) => {const m = new T.Mesh(geometry, material); m.name = name; m.castShadow = m.receiveShadow = true; view.cable.add(m); return m;};
  view.root.updateMatrixWorld(true);
  const local = p => view.root.localToWorld(new T.Vector3(...p)), V = (...p) => new T.Vector3(...p), pad = p => V(...padToCase(p));
  // Out of the ring and down onto the pad.
  const nose = [[RING.to, CABLE_Y, 0], [NOSE + 15, 4.8, 0], [NOSE + 25, 2.6, 0], [NOSE + 38, 1.7, 0]].map(local);
  const off = [pad([585, 0, 40]), pad([612, 0, 30]), pad([640, 0, 30]), V(-330, 1.7, 100)];
  let points;
  if (!socket) {
    points = [...nose, ...off, V(-200, 1.7, 50), V(-60, 1.7, 20)];
  } else {
    const p = new T.Vector3(...socket.position), out = new T.Vector3(...socket.outward).normalize();
    const shell = new T.Mesh(new T.BoxGeometry(12, 4.5, 14), new T.MeshStandardMaterial({color: 0x9aa2a8, roughness: .35, metalness: .85}));
    const body = new T.Mesh(new T.BoxGeometry(16, 8, 28), view.cableMaterial);
    const boot = new T.Mesh(new T.CylinderGeometry(3.1, 2.5, 9, 16), view.cableMaterial); boot.rotation.x = Math.PI / 2;
    const plug = new T.Group(); plug.name = 'USB-A plug'; shell.position.z = -3; body.position.z = 18; boot.position.z = 36.5;
    plug.add(shell, body, boot); plug.quaternion.setFromUnitVectors(new T.Vector3(0, 0, 1), out); plug.position.copy(p);
    if (!socket.level) plug.rotateZ(Math.PI / 2);
    plug.traverse(o => {if (o.isMesh) o.castShadow = o.receiveShadow = true;}); view.cable.add(plug);
    const tail = p.clone().addScaledVector(out, 41);
    if (socket.level) {
      const near = tail.clone().addScaledVector(out, socket.lead ?? 16).setY(PAD_DIMENSIONS.height + 2.4), last = nose.at(-1);
      points = [tail, near, ...[.35, .7].map(k => near.clone().lerp(last, k)), ...nose.reverse()];
    } else {
      points = [tail, tail.clone().addScaledVector(out, 14).add(new T.Vector3(0, -6, 0)),
        new T.Vector3(tail.x - 40, Math.max(1.7, tail.y * .55), tail.z + 8), new T.Vector3(tail.x - 48, 18, tail.z + 30),
        new T.Vector3(tail.x - 60, 1.7, tail.z + 90), ...off.slice(0, 3).reverse(), ...nose.reverse()];
    }
  }
  const path = new T.CatmullRomCurve3(new T.CatmullRomCurve3(points, false, 'centripetal').getPoints(240)
    .map(p => p.setY(Math.max((onPad(p.x, p.z, 1) ? PAD_DIMENSIONS.height : 0) + 1.75, p.y))));
  add(new T.TubeGeometry(path, 240, CABLE_R, 10), view.cableMaterial, 'Cable');
}

export function paintCaseMouse(T, view, source) {
  const rgb = c => Array.isArray(c) && c.length === 3 && c.every(v => Number.isInteger(v) && v >= 0 && v <= 255);
  const live = source?.status === 'ok' && Array.isArray(source.colors) && source.colors.length === view.leds.length && source.colors.every(rgb);
  view.leds.forEach((material, i) => {const c = live ? source.colors[i] : [0, 0, 0]; material.color.setRGB(c[0] / 255, c[1] / 255, c[2] / 255, T.SRGBColorSpace);});
  return live;
}

// Where each of its four lights shows, for its entry in the lights' layout (`device`):
// a list for each, in its own order, of its spots, one at the middle of each window,
// slot or print it lights ({of: that part}): the front's three windows, the wheel's two
// walls of its slot, the palm logo, the rear's bar and its two windows. None when the
// layout does not say four. Only read.
export function mouseLightSpots(view, device) {
  if (device?.led_count !== view.leds.length) return null;
  const spots = view.leds.map(() => []);
  view.root.traverse(object => {const i = object.isMesh ? view.leds.indexOf(object.material) : -1; if (i >= 0) spots[i].push({of: object});});
  return spots;
}
