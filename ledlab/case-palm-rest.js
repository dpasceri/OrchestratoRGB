/**
 * The palm rest that comes in the box with a Corsair GALLEON 100 SD
 * (Corsair: "Detachable magnetic cushioned leatherette palm rest"): a memory
 * foam cushion in black leatherette on a black plastic base, held to the
 * keyboard's front by magnets. It has no lights and no cable.
 * Units: millimetres, in the keyboard's own frame (case-keyboard.js), so it
 * goes into the keyboard's root as it is: +X the owner's right, +Y up, +Z
 * toward the owner; x = 0 is the middle of the keyboard's width, y = 0 the
 * surface it lies on. Its back face meets the drawn keyboard's front edge.
 *
 * Sources:
 * - Corsair's quick start guide: what is in the box (its item E, "magnetic
 *   cushioned palm rest") and "448*89*21 mm", 225 g. The product page: a
 *   leatherette cover over a memory foam cushion, magnetic, detachable.
 * - Corsair's own top view (the gallery's first picture, 2,560 px with a clear
 *   background), at 4.953 px/mm from the keyboard's 448 mm, as the keyboard
 *   was traced; and the top render on Elgato's page (3,840 px, clear
 *   background) at 8.049 px/mm by the same rule. In plan, from both: as wide
 *   as the keyboard (448.4 mm measured), 88.6 and 88.8 mm deep, its back
 *   corners rounded 6 mm and its front ones 12 mm, its ends leaning in 0.7 mm
 *   over the front half, no gap at the keyboard; the bands where its edges
 *   round over (2.6 to 4.8 mm wide, so EDGE_REACH); the CORSAIR plate (5.2 to
 *   5.6 mm wide, from 52.5 to 86.5 mm in front of the back face, its letters
 *   2.6 mm tall, their tops to the owner's right, read from the back).
 * - The side profile, from Elgato's angled render of the keyboard and rest
 *   (2,814 px): a camera fitted to 55 key legends of the drawn keyboard (2.4 px
 *   rms) puts the outline of the rest's right end on the end's plane. The top
 *   stands about 21 mm high from 16 to 33 mm in front of the back face, falls
 *   to 19.5 mm at 59 mm, and rounds off toward the back (20.2 mm at 7 mm,
 *   20.7 at 11): the curves TOP, TOP_FALL and the back's rounding describe.
 *   Drawn through the same camera, the model's outline lies on the render's
 *   to a pixel along the front edge, and along the right end within the few
 *   pixels the keyboard's own end is off by there. The height agrees with
 *   Corsair's 21 mm.
 * - How it is built, from Elgato's close render of its left end and its
 *   exploded render: a smooth plastic base under the grained cushion, the line
 *   where they meet (a groove over a bright edge) running down each end from
 *   near the top at the back to near the desk at the front, so the base is a
 *   wedge; KitGuru's photo shows about 2 mm of it under the cushion at the
 *   front. Tom's Hardware's photos of it alone (the plate down the middle)
 *   and of its underside (a tray on six rubber strips); KitGuru's,
 *   CGMagazine's and Elgato's pictures show the plate raised, its front end
 *   bending over the front edge.
 * Estimates: the wedge's heights (SEAM_BACK, SEAM_FRONT: 13 and 2.5 mm, from
 * how much of each end the base takes in the close render), the groove, the
 * base's foot, the back's rounding beyond what the profile shows, the plate's
 * thickness and the letters' strokes. Not drawn: the rubber strips, the logo
 * and the magnets underneath, which never show while it lies on the desk.
 *
 * Pure geometry: three.js comes in as T; no DOM, network, storage or hardware.
 */

// Corsair's figures.
export const PALM_REST_DIMENSIONS = Object.freeze({width: 448, depth: 89, height: 21});

// ---- where it lies ---------------------------------------------------------------------
// The drawn keyboard's front edge: its plan is traced 158.31 mm deep, about its
// middle (case-keyboard.js). The rest's back face stands a hair in front of it.
const KEYBOARD_FRONT = 158.31 / 2, GAP = .1, BACK = KEYBOARD_FRONT + GAP;
const DEPTH = 88.7;                              // measured, the two top views' mean
// How far forward it reaches in the keyboard's frame (its front edge's z).
export const PALM_REST_REACH = BACK + DEPTH;

// ---- the plan ---------------------------------------------------------------------------
// d runs from the back face toward the owner. The base's outline: its ends lean
// in from LEAN_FROM to the front corners.
const HALF = 224, LEAN = .7, LEAN_FROM = 40, R_BACK = 6, R_FRONT = 12;
const halfWidth = d => HALF - LEAN * Math.min(1, Math.max(0, (d - LEAN_FROM) / (DEPTH - R_FRONT - LEAN_FROM)));
const CORNER_BACK = 6, CORNER_FRONT = 8, ALONG_END = 12;          // points on each corner, gaps along each end

// ---- the heights ------------------------------------------------------------------------
// The base is a wedge: its top edge, where the cushion sits on it, falls in a
// straight line from SEAM_BACK at the back to SEAM_FRONT at the front (the
// line seen on the ends in Elgato's renders; the heights are estimates).
const SEAM_BACK = 13, SEAM_FRONT = 2.5;
const seam = d => SEAM_BACK - (SEAM_BACK - SEAM_FRONT) * d / DEPTH;
const IN = .6;                                    // the cushion stands this far in from the base's edge
const CHAMFER = .45, TUCK = {h: 1.4, in: 1.8};    // the base's top edge; the step in at its foot
// The cushion's top along the depth, and how its sides round over into it: the
// back falls BACK_DROP over BACK_REACH, the ends and the front EDGE_DROP over
// EDGE_REACH (estimates fitted to the two top views' edge bands and the profile).
const TOP = 21, TOP_FLAT = 22, TOP_FALL = .00125;
const top = d => TOP - TOP_FALL * Math.max(0, d - TOP_FLAT) ** 2;
const BACK_DROP = 5, BACK_REACH = 15, EDGE_DROP = 3.5, EDGE_REACH = 3.5, BLEND = 4;
const CUSHION_BACK = IN, CUSHION_FRONT = DEPTH - IN;
// A quarter circle's fall: 1 at the edge (t = 0), 0 once it is round (t >= 1).
const fall = t => (t >= 1 ? 0 : t <= 0 ? 1 : 1 - Math.sqrt(1 - (1 - t) ** 2));
// The cushion's height at depth d and distance s in from its outline: the long
// fall at the back, the short one round the ends and the front, blended where
// they meet at the back corners (either alone is itself).
function cushionHeight(d, s) {
  const back = BACK_DROP * fall((d - CUSHION_BACK) / BACK_REACH), edge = EDGE_DROP * fall(s / EDGE_REACH);
  return top(d) - (back ** BLEND + edge ** BLEND) ** (1 / BLEND);
}

// ---- the CORSAIR plate --------------------------------------------------------------------
// A raised plate down the middle, its front end bending over the front edge;
// the letters are its print, read from the back, their tops to the owner's right.
const PLATE = {width: 5.4, from: 52.5, to: 86.5, round: 1.2, raise: .6};
const LETTER = {height: 2.6, stroke: .34, lift: .03};
// The letters' shapes in a box 1 wide (u, along the reading) and 1 tall (v, up).
const ring = (a0, a1, n) => Array.from({length: n + 1}, (_, i) => { const a = (a0 + (a1 - a0) * i / n) * Math.PI / 180; return [.5 + .5 * Math.cos(a), .5 + .5 * Math.sin(a)]; }).flat();
const GLYPHS = {
  C: [ring(48, 312, 14)],
  O: [ring(0, 360, 18)],
  R: [[0, 0, 0, 1, .6, 1, .86, .92, .95, .76, .86, .58, .6, .5, 0, .5], [.52, .5, .98, 0]],
  S: [[.95, .84, .76, 1, .24, 1, .05, .85, .05, .66, .24, .53, .76, .47, .95, .34, .95, .15, .76, 0, .24, 0, .05, .16]],
  A: [[0, 0, .5, 1, 1, 0], [.21, .38, .79, .38]],
  I: [[.5, 0, .5, 1]],
};
// Each letter: its centre's depth (measured on the two top views) and its width along the reading.
const WORD = [['C', 56.4, 3.1], ['O', 61, 3.3], ['R', 66.3, 2.6], ['S', 71, 2.6], ['A', 75.7, 3], ['I', 78.9, .6], ['R', 83.6, 2.6]];

// ---- building -----------------------------------------------------------------------------
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const at = (x, y, d) => [x, y, BACK + d];          // a plan point at a height, in the keyboard's frame

// The base's outline `inset` in from its edge: a closed loop of plan points
// {x, d, nx, nd} (nx, nd its outward direction), the same count for every
// inset, from the back edge's middle round to the owner's right.
function outline(inset) {
  const rb = Math.max(.05, R_BACK - inset), rf = Math.max(.05, R_FRONT - inset), d0 = inset, d1 = DEPTH - inset;
  const cb = [HALF - inset - rb, d0 + rb], cf = [HALF - LEAN - inset - rf, d1 - rf], right = [];
  for (let i = 0; i <= CORNER_BACK; i++) {
    const a = (i / CORNER_BACK - 1) * Math.PI / 2;
    right.push({x: cb[0] + rb * Math.cos(a), d: cb[1] + rb * Math.sin(a), nx: Math.cos(a), nd: Math.sin(a)});
  }
  for (let i = 1; i < ALONG_END; i++) { const d = cb[1] + (cf[1] - cb[1]) * i / ALONG_END; right.push({x: halfWidth(d) - inset, d, nx: 1, nd: 0}); }
  for (let i = 0; i <= CORNER_FRONT; i++) {
    const a = i / CORNER_FRONT * Math.PI / 2;
    right.push({x: cf[0] + rf * Math.cos(a), d: cf[1] + rf * Math.sin(a), nx: Math.cos(a), nd: Math.sin(a)});
  }
  const left = [...right].reverse().map(p => ({x: -p.x, d: p.d, nx: -p.nx, nd: p.nd}));
  return [{x: 0, d: d0, nx: 0, nd: -1}, ...right, {x: 0, d: d1, nx: 0, nd: 1}, ...left];
}

// An indexed mesh: shared points, triangles turned to face where they are told.
const mesh = () => ({position: [], color: [], index: []});
function point(m, p, color) { m.position.push(...p); if (color) m.color.push(...color); return m.position.length / 3 - 1; }
function face(m, a, b, c, facing) {
  const P = i => m.position.slice(i * 3, i * 3 + 3), n = cross(sub(P(b), P(a)), sub(P(c), P(a)));
  m.index.push(...(dot(n, facing) < 0 ? [a, c, b] : [a, b, c]));
}
// Points for a loop of plan points at heights; the indices back.
const loop = (m, pts, height, color) => pts.map(p => point(m, at(p.x, height(p), p.d), color));
// The band between two loops of the same count, each quad facing `facing(i)`.
function band(m, A, B, facing) {
  for (let i = 0; i < A.length; i++) {
    const j = (i + 1) % A.length, f = facing(i);
    face(m, A[i], A[j], B[j], f); face(m, A[i], B[j], B[i], f);
  }
}
// A flat-ish cap over a loop (its plan as a three.js shape, triangulated).
function cap(T, m, pts, ids, facing) {
  const tris = T.ShapeUtils.triangulateShape(pts.map(p => new T.Vector2(p.x, p.d)), []);
  for (const [a, b, c] of tris) face(m, ids[a], ids[b], ids[c], facing);
}
function geometry(T, m) {
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.Float32BufferAttribute(m.position, 3));
  if (m.color.length) g.setAttribute('color', new T.Float32BufferAttribute(m.color, 3));
  g.setIndex(m.index); g.computeVertexNormals(); g.computeBoundingBox(); g.computeBoundingSphere();
  return g;
}

// The cushion: its foot tucked in a little over the base's top edge (the groove
// round the seam), its sides up from there, rings rounding over into its top,
// the top closed over the innermost ring. Its underside sits on the base.
const RINGS = [0, .2, .55, 1.05, 1.7, 2.5, 3.5, 4.8, 6.4, 8.4, 10.8, 13.6, 16.8, 20.5, 25, 30, 35.5, 41];
const CURL = {in: .5, up: .6};
function cushion(T) {
  const m = mesh(), side = outline(IN), out = i => [side[i].nx, 0, side[i].nd];
  const tucked = loop(m, outline(IN + CURL.in), p => seam(p.d)), foot = loop(m, side, p => seam(p.d) + CURL.up);
  band(m, tucked, foot, i => [side[i].nx, -1, side[i].nd]);
  let last = foot, pts = null;
  RINGS.forEach((s, k) => {
    pts = outline(IN + s);
    const ids = loop(m, pts, p => cushionHeight(p.d, s));
    band(m, last, ids, k === 0 ? out : i => [pts[i].nx, .4, pts[i].nd]);
    last = ids;
  });
  cap(T, m, pts, last, [0, 1, 0]);
  return geometry(T, m);
}

// The base, a plastic wedge: its top edge under the cushion, a chamfer, the
// side down to a step in at its foot, the flat bottom.
function base(T) {
  const m = mesh(), edge = outline(0), out = i => [edge[i].nx, 0, edge[i].nd];
  const inner = loop(m, outline(IN + CURL.in), p => seam(p.d)), rim = outline(CHAMFER), ledge = loop(m, rim, p => seam(p.d));
  band(m, inner, ledge, () => [0, 1, 0]);
  const chamferIn = loop(m, rim, p => seam(p.d)), chamferOut = loop(m, edge, p => seam(p.d) - CHAMFER);
  band(m, chamferIn, chamferOut, i => [edge[i].nx, 1, edge[i].nd]);
  const sideTop = loop(m, edge, p => seam(p.d) - CHAMFER), sideBottom = loop(m, edge, () => TUCK.h);
  band(m, sideTop, sideBottom, out);
  const foot = outline(TUCK.in), tuckTop = loop(m, edge, () => TUCK.h), tuckBottom = loop(m, foot, () => 0);
  band(m, tuckTop, tuckBottom, i => [edge[i].nx, -1, edge[i].nd]);
  cap(T, m, foot, loop(m, foot, () => 0), [0, -1, 0]);
  return geometry(T, m);
}

// The cushion's surface under the plate (the middle of its width), and the
// plate's top over it, along the surface's normal.
const surface = d => cushionHeight(d, Math.min(d - CUSHION_BACK, CUSHION_FRONT - d));
function onPlate(x, d, lift) {
  const h = surface(d), slope = (surface(d + .05) - surface(d - .05)) / .1, n = Math.hypot(slope, 1);
  return at(x, h + lift / n, d - lift * slope / n);
}
// The plate's outline in plan, [x, d]: a rounded rectangle, from its back edge
// round to the owner's right, its points closer where it bends over the front edge.
function plateOutline() {
  const {width, from, to, round} = PLATE, w = width / 2, out = [], sides = [];
  for (let d = from + round + 2; d < to - round - .25; d += d < 81 ? 2 : .5) sides.push(d);
  const corner = (cx, cd, a0) => { for (let i = 0; i <= 4; i++) { const a = (a0 + i * 22.5) * Math.PI / 180; out.push([cx + round * Math.cos(a), cd + round * Math.sin(a)]); } };
  corner(w - round, from + round, -90);                         // back right
  for (const d of sides) out.push([w, d]);
  corner(w - round, to - round, 0);                             // front right
  corner(-w + round, to - round, 90);                           // front left
  for (const d of [...sides].reverse()) out.push([-w, d]);
  corner(-w + round, from + round, 180);                        // back left
  return out;
}
// The plate: its top (dark), its edge (light) down to the cushion.
function plate(T) {
  const m = mesh(), out = plateOutline(), tone = hex => { const c = new T.Color(hex); return [c.r, c.g, c.b]; };
  const dark = tone(0x2a2b2f), light = tone(0x8a8c91), middle = (PLATE.from + PLATE.to) / 2;
  const topIds = out.map(([x, d]) => point(m, onPlate(x, d, PLATE.raise), dark));
  cap(T, m, out.map(([x, d]) => ({x, d})), topIds, [0, 1, 0]);
  const rim = out.map(([x, d]) => point(m, onPlate(x, d, PLATE.raise), light)), foot = out.map(([x, d]) => point(m, onPlate(x, d, .02), light));
  // each piece of the edge faces out of the plate: across its run, away from the plate's middle
  band(m, rim, foot, i => {
    const [ax, ad] = out[i], [bx, bd] = out[(i + 1) % out.length], perp = [bd - ad, 0, -(bx - ax)];
    return dot(perp, [(ax + bx) / 2, 0, (ad + bd) / 2 - middle]) < 0 ? perp.map(v => -v) : perp;
  });
  return geometry(T, m);
}
// The letters: strokes on the plate, cut in short pieces so they follow its bend.
function print(T) {
  const m = mesh(), {height, stroke, lift} = LETTER, half = stroke / 2, lifted = PLATE.raise + lift;
  const place = (u, v, letter) => [(v - .5) * height, letter.at + (u - .5) * letter.width];      // [x, d]
  for (const [name, centre, width] of WORD) {
    const letter = {at: centre, width};
    for (const line of GLYPHS[name]) for (let i = 0; i + 3 < line.length; i += 2) {
      const [ax, ad] = place(line[i], line[i + 1], letter), [bx, bd] = place(line[i + 2], line[i + 3], letter);
      const len = Math.hypot(bx - ax, bd - ad) || 1, ux = (bx - ax) / len, ud = (bd - ad) / len, nx = -ud * half, nd = ux * half;
      const pieces = Math.max(1, Math.ceil(len / .6));
      for (let k = 0; k < pieces; k++) {
        const t0 = k / pieces, t1 = (k + 1) / pieces, ext0 = k === 0 ? half : 0, ext1 = k === pieces - 1 ? half : 0;
        const p0 = [ax + (bx - ax) * t0 - ux * ext0, ad + (bd - ad) * t0 - ud * ext0], p1 = [ax + (bx - ax) * t1 + ux * ext1, ad + (bd - ad) * t1 + ud * ext1];
        const q = [[p0[0] - nx, p0[1] - nd], [p1[0] - nx, p1[1] - nd], [p1[0] + nx, p1[1] + nd], [p0[0] + nx, p0[1] + nd]].map(([x, d]) => point(m, onPlate(x, d, lifted)));
        face(m, q[0], q[1], q[2], [0, 1, 0]); face(m, q[0], q[2], q[3], [0, 1, 0]);
      }
    }
  }
  return geometry(T, m);
}

// ---- the model --------------------------------------------------------------------------
export function createPalmRest(T) {
  const root = new T.Group(); root.name = 'GALLEON 100 SD palm rest';
  root.userData = {units: 'mm', dimensions: PALM_REST_DIMENSIONS,
    accuracy: 'plan traced from Corsair\'s and Elgato\'s top views at the keyboard\'s width (about half a millimetre); its profile from a fitted camera on Elgato\'s render, about a millimetre'};
  const material = (name, options) => { const mat = new T.MeshStandardMaterial(options); mat.name = name; return mat; };
  const m = {
    // black leatherette with a soft sheen; the base's matte black plastic
    cushion: material('palm rest leatherette', {color: 0x151517, roughness: .55, metalness: 0}),
    base: material('palm rest base', {color: 0x0d0d0f, roughness: .72, metalness: 0}),
    plate: material('palm rest plate', {vertexColors: true, roughness: .35, metalness: .2}),
    print: material('palm rest print', {color: 0xd9d9dc, roughness: .55, metalness: 0, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2}),
  };
  for (const [name, g] of [['cushion', cushion(T)], ['base', base(T)], ['plate', plate(T)], ['print', print(T)]]) {
    const part = new T.Mesh(g, m[name]);
    part.name = m[name].name; part.receiveShadow = true; part.castShadow = name === 'cushion' || name === 'base';
    if (name === 'print') part.renderOrder = 1;
    root.add(part);
  }
  return {root, materials: m};
}
