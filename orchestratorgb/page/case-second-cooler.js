/**
 * The other PC's liquid cooler, Corsair's iCUE LINK TITAN 360 RX LCD
 * (case-titan.js has its parts and what each is traced from), standing in
 * that PC's drawn Corsair 7000D AIRFLOW: the pump head with its screen cap on
 * the MSI B550 TOMAHAWK's AM4 socket, the 360 mm radiator in the top of the
 * case between the two rows of fans that PC's map has there, and its two
 * tubes laid between their ports. The screen is a
 * dark glass and the lit parts are dark meshes, as case-titan.js makes them:
 * the picture and the lights are painted elsewhere (case-second-screen.js,
 * case-second-lights.js), and `pump`
 * is createTitanPump's own result for that, unchanged.
 *
 * How it sits is what a person says of their own, in the build
 * (SECOND_COOLER_SAID), checked against a photograph of a real one through
 * the glass (the head with its screen lit, the hoses, the four sticks, the
 * graphics card below). As the sample build has it, seen through the glass
 * (SECOND_COOLER_SAID, and the laying round the shell):
 * - the head's tubes leave on its left, toward the case's back (`head:
 *   'rear'`). That turns the head half round from `head: 'front'`: its
 *   sockets face down, and its screen's picture, as case-titan.js lays it
 *   (its up toward the sockets), stands on its head unless turned half round
 *   (`screen.turn` is 180). In the photograph the real screen's picture stands
 *   upright to the glass (its "26 °C" reads the right way up), so a drawn
 *   picture is to be turned by `screen.turn` to show as the real one does. The lit
 *   parts turn with the head: the cap stands 7.6 mm toward the case's front
 *   of the copper's middle, not behind it;
 * - the radiator's tubes leave its end tank at the
 *   case's front (`tubesAt: 'front'`);
 * - the tubes come down past the head's left side close to its shell, go
 *   round its lower corner and under it, one against the shell's bottom and
 *   the other under that one, and rise across the
 *   board, gently at first, to the radiator's end (the photograph; `dip`).
 *
 * Units: the case's own millimetres, as case-7000d.js (+X front, +Y up, +Z
 * the glass side, the floor's middle under the case at 0). `root` stands at
 * the case's origin, to be added to the case's root.
 *
 * Where each part stands, worked out from named numbers:
 * - The head: the cold plate's middle on the middle of AM4's four holes
 *   (B550_RETENTION; the socket's own middle is a quarter of a millimetre
 *   from it), through the board's `datum`; its copper on the processor's
 *   lid, AM4_LID over the board's face. That is 7.98 mm (± 0.6), the height
 *   AM4 gives the lid's top and AM5 kept, from AMD's AM5 drawing as HWCooling
 *   published it. The bracket's screws are 54 mm apart across the head and
 *   90 along it, as AM4's holes are across the board and up it, so the
 *   head's tubes can leave toward the case's front or toward its back, and
 *   no other way. Corsair's guide for
 *   this cooler: take the board's own AM4 brackets off and screw the pump's
 *   bracket into the board's backplate.
 * - The radiator: halfway between two rows of fans (`rows`), each of its
 *   three fans' holes on a fan's middle, the face its ports stand on toward
 *   the inside of the case. The rows are the case's top places
 *   (CASE_7000D_MOUNTS.top, which kinds.py's top-1 to top-3 are) and,
 *   SECOND_COOLER_STACK further in, the inner layer kinds.py and fan_map.py's
 *   drawn_map put there: a fan (FAN_DEPTH) and the radiator's 27 mm, which
 *   is kinds.STACK.
 * - The tubes: each Corsair's 450 mm, leaving each port straight along it,
 *   laid as a stiff tube lies, bending as little as its length and its two
 *   ends allow and never tighter than SECOND_COOLER_LAY.bend (layTubes,
 *   settle), clear of the fans, the radiator and its ferrules, the head (its
 *   shell as the glass sees it, the cap's rounded square, from the copper up)
 *   and the other tube's ferrule on it, the other tube, the glass, the memory
 *   (a Ripjaws V's 42 mm on its slot) and the board: handed the drawn board
 *   (`board`, createB550Tomahawk's root), its own parts; without it, its
 *   tallest (the I/O cover's 42 mm) everywhere but under the head, where
 *   nothing stands taller than AM4's brackets; and no lower than `dip` below
 *   the bottom of the head's shell. `fit` says how far the laid tubes fall
 *   short of all that, in millimetres (0 when they do not), and which way of
 *   laying them was kept.
 * - Tubes that leave the head on the side away from the radiator's
 *   end and bend down are laid round the shell first (roundLies):
 *   the one from the lower port down and toward the glass to the dip, under
 *   the shell toward the radiator's end and up into its port from below,
 *   the length it has to spare bowed toward the glass on the way up; the
 *   other with it, as a pair of tubes runs: as far off as their ports stand
 *   across their way out, then lying on it through the dip, between it and
 *   the shell, then turning to stand as the radiator's ports do. That way
 *   takes nearly all of a tube's 450 mm (the lower tube's first lie is 449 mm
 *   before any bow). A head whose tubes leave toward the radiator's end, or
 *   rise out of its elbows, is laid otherwise: one easy curve (firstLie), or
 *   hanging (hangingLies); and so is one whose round way does not lay.
 * - Laid over the photograph through a camera fitted to it (on the four
 *   sticks' G.SKILL prints, the board's "01." and the screen's lit ring, to
 *   about 2 to 6 pixels), the laid tubes' middles fall on the real hoses'
 *   middles, traced by eye, within about 3 mm on average for the one against
 *   the shell and about 5 mm for the one under it.
 *
 * Estimates. Each of these, and each of what the build says above, is an
 * argument of createSecondCooler, so that one photo can correct it.
 * SECOND_COOLER_ESTIMATES has their values, SECOND_COOLER_SAID the build's,
 * SECOND_COOLER_ARRANGEMENT both (the defaults):
 * - `swivel: -45`: both elbows turned half way from as they ship (the tubes
 *   leaving toward the glass) toward the sockets. With the head turned to the
 *   back its sockets face down, so the tubes leave down and toward the glass,
 *   as real ones are seen to bend down; the elbows are hidden in the
 *   photograph, but the hoses come down past the head's left side where
 *   these elbows send them. One number for both or a pair, in degrees as
 *   createTitanPump takes it, toward the sockets below 0; +45 would be up the
 *   board. The two elbows sit one above the other: turned more than about 60
 *   degrees toward each other, a tube runs into the other elbow, which no
 *   cooler can do (`fit` then says so).
 * - `dip: 18`: how far below the bottom of the head's shell the lower tube's
 *   middle comes at its lowest, in millimetres: where its first lie goes, and
 *   lower than which it does not settle (null: no limit; the first lie then
 *   goes 18 deep and the tube settles where it rests, 26 mm deep with these
 *   defaults). 18 is the least that lays: the upper tube then lies against
 *   the shell's bottom (its top 3 to 5 mm under it, the 2 mm a tube keeps
 *   from anything and the settling's slack) and the lower one against it,
 *   as in the photograph; any less and the upper tube would have to go
 *   through the shell. Rays through the photograph, from the fitted camera,
 *   put the lower hose's middle about 17 mm under the shell and the upper
 *   hose's about 5 (the real one touches it).
 * - How deep the tubes lie, toward the glass or toward the board, under the
 *   head and along the board: the photograph, taken square on, does not show
 *   it; the laying gives it (under the head the lower tube lies about level
 *   with the cap's top, the upper one 8 mm further in, so they stand one
 *   over the other seen through the glass).
 * - `rows`: that the radiator's fans are the ones the map stands in the top.
 *   Pass two other rows of middles,
 *   {outer, inner}, to lay it between those.
 * - Which of the head's ports joins which of the radiator's: the pair whose
 *   tubes do not cross, which with the head turned to the back is the same
 *   pair as with it turned to the front (the tubes are fixed to both). The
 *   photograph cannot tell the two hoses apart. In it the hose under the
 *   other one seems to come down outside it on the head's left side; laid
 *   here, the tube from the lower elbow comes down inside the other there and
 *   passes under it at the shell's corner.
 * - The tubes' stiffness: no tighter bend than SECOND_COOLER_LAY.bend, 30 mm
 *   (Corsair gives none); where several lies would do, the one this way of
 *   laying them finds.
 * - The memory's height by the tubes' way: 45 mm here, a Ripjaws V's 42
 *   standing about 3 mm off the board; the drawn sticks (case-second-ram.js)
 *   stand 44.4.
 *
 * Not drawn here: the processor between the socket and the copper, the
 * screws' threads in the backplate, the cables (the iCUE LINK lead and the
 * screen's USB). The board's own AM4 brackets come off for this cooler:
 * case-second-pc.js builds the board without them (createB550Tomahawk's
 * `brackets: false`), so nothing of them stands under the pump's bracket.
 * Pure geometry: three.js comes in as T; no DOM, network, storage or hardware.
 */
import { createTitanPump, createTitanRadiator, createTitanTube, portInWorld, TITAN_DIMENSIONS, TITAN_SCREEN, TITAN_RADIATOR_FANS } from './case-titan.js';
import { ATX_DATUM_7000D, CASE_7000D_MOUNTS, GLASS_7000D } from './case-7000d.js';
import { B550_RETENTION, B550_IO_COVER, B550_DIMM_SLOTS, B550_DIMM_RUN, b550Point } from './case-board-b550tomahawk.js';
import { FAN_DEPTH } from './case-fans.js';
import { RAM_MODELS } from './case-ram.js';
import { BUILD } from './case-build.js';

// The processor's lid: how far its top stands over the board's face on AM4.
export const AM4_LID = 7.98;
// How much further into the case the inner row of fans is than the outer:
// a fan and the radiator.
export const SECOND_COOLER_STACK = FAN_DEPTH + TITAN_DIMENSIONS.radiator.thickness;
// The two rows the radiator lies between: the case's top places, and the
// inner layer under them.
const TOP = CASE_7000D_MOUNTS.top;
export const SECOND_COOLER_ROWS = Object.freeze({
  outer: Object.freeze(TOP.fans[120].map(at => Object.freeze([...at]))),
  inner: Object.freeze(TOP.fans[120].map(at => Object.freeze(at.map((n, k) => n - SECOND_COOLER_STACK * TOP.facing[k])))),
});
// How the cooler sits: what a person says of their own (which way the head's
// tubes leave, and the end of the radiator its tubes leave at: this PC's
// build's, orchestratorgb/pc/build.py, `second-pc`: `head` and `tubes`), what is still an
// estimate, and both together, which are createSecondCooler's defaults.
export const SECOND_COOLER_SAID = Object.freeze({head: BUILD['second-pc'].head, tubesAt: BUILD['second-pc'].tubes});
export const SECOND_COOLER_ESTIMATES = Object.freeze({swivel: -45, dip: 18});
export const SECOND_COOLER_ARRANGEMENT = Object.freeze({...SECOND_COOLER_SAID, ...SECOND_COOLER_ESTIMATES});
// How a tube is laid: how many steps along it, how close it comes to anything
// and to the other tube, the tightest bend it may take, the bend its points
// are settled to (`firm`: the curve drawn through them bends up to a quarter
// tighter between them, measured), how many rounds it settles for, how much
// further its first lie reaches out of the radiator's port than out of the
// head's (`reach`, firstLie), and how far under the straight way the middle
// of a first lie round the shell goes (`sag`, roundLies: the tubes then rise
// as gently from under the head as in a photograph of a real one; measured on it).
export const SECOND_COOLER_LAY = Object.freeze({steps: 48, clear: 2, gap: 1, bend: 30, firm: 40, rounds: 500, reach: 1.5, sag: 20});
// The board's parts a tube keeps above, when it is not handed the drawn
// board: the tallest (the I/O cover's top) everywhere but under the head,
// where nothing stands taller than AM4's brackets' screws. And always the
// memory's four sticks over their slots: a Ripjaws V's 42 mm, its lower edge
// about 3 mm off the board on its slot (an estimate: the sticks are another
// module's).
const RIPJAWS = RAM_MODELS['Ripjaws V'];
// The head's shell seen through the glass is a rounded square, its corners a
// third of its width (case-titan.js).
const SHELL_CORNER = TITAN_DIMENSIONS.pump.width / 3;
export const SECOND_COOLER_BOARD = Object.freeze({tall: B550_IO_COVER.top, low: B550_RETENTION.head, memory: RIPJAWS.height + 3});

export const SECOND_COOLER_INFO = Object.freeze({
  model: 'Corsair iCUE LINK TITAN 360 RX LCD',
  kind: 'Liquid CPU cooler · Corsair',
  about: 'The other PC\'s cooler: the pump with its round screen on the processor, the 360 mm radiator in the top of the case '
    + 'between its two rows of fans, and the two sleeved tubes between them.',
});

// ---- small kit ----------------------------------------------------------------------
const add = (a, b, k = 1) => [a[0] + k * b[0], a[1] + k * b[1], a[2] + k * b[2]];
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const unit = a => {const n = Math.hypot(...a); return a.map(v => v / n);};
const mean = points => points.reduce((s, p) => add(s, p, 1 / points.length), [0, 0, 0]);
const three = v => Array.isArray(v) && v.length === 3 && v.every(Number.isFinite);
const boxOf = (T, object) => {object.updateMatrixWorld(true); return new T.Box3().setFromObject(object);};
const named = (root, name) => {let found = null; root.traverse(o => {if (o.name === name) found = o;}); return found;};

// ---- the head and the radiator ----------------------------------------------------------
// The head's frame in the case: +Y out of the board (the case's +Z), +X the
// way its tubes leave, -Z its sockets' face (case-titan.js's frame). Turned
// 'front', its tubes leave toward the case's front and its sockets face up;
// turned 'rear', half round from that.
const HEADS = Object.freeze({front: {x: [1, 0, 0], y: [0, 0, 1], z: [0, -1, 0]}, rear: {x: [-1, 0, 0], y: [0, 0, 1], z: [0, 1, 0]}});

function standPump(T, {datum, head, swivel}) {
  const frame = HEADS[head];
  if (!frame) throw new Error(`a head turned "${head}" is not one AM4's holes take`);
  if (![swivel].flat().every(Number.isFinite) || [swivel].flat().length > 2) throw new Error('the elbows\' swivel is one or two numbers');
  const pump = createTitanPump(T, {swivel, bracket: 'amd'});
  const at = b550Point(datum, B550_RETENTION.u, B550_RETENTION.v, AM4_LID);
  if (!three(at)) throw new Error('no datum to stand the head by');
  pump.root.position.fromArray(at);
  pump.root.quaternion.setFromRotationMatrix(new T.Matrix4().makeBasis(...[frame.x, frame.y, frame.z].map(v => new T.Vector3(...v))));
  return {pump, at, frame};
}

// Halfway between the rows, its fans' holes on their middles, its tube end
// toward `tubesAt`, the face its ports stand on toward the inner row.
function layRadiator(T, {rows, tubesAt, anisotropy}) {
  const {outer, inner} = rows ?? {};
  if (![outer, inner].every(row => Array.isArray(row) && row.length === TITAN_RADIATOR_FANS.length && row.every(three))) throw new Error('not two rows of three middles');
  // Each outer fan with the inner one under it, in whatever order the rows come.
  const under = p => inner.reduce((best, q) => Math.hypot(...sub(q, p)) < Math.hypot(...sub(best, p)) ? q : best);
  if (new Set(outer.map(under)).size !== outer.length) throw new Error('the rows do not stand one over the other');
  const middles = outer.map(p => mean([p, under(p)]));
  // Along the rows from the case's back toward its front (from the two
  // furthest apart), the fans in that order, however they were listed.
  const pairs = middles.flatMap((a, i) => middles.slice(i + 1).map(b => [a, b]));
  const [first, last] = pairs.reduce((best, pair) => Math.hypot(...sub(...pair)) > Math.hypot(...sub(...best)) ? pair : best);
  let along = unit(sub(last, first));
  if (along[0] < 0 || (along[0] === 0 && along[1] < 0)) along = along.map(v => -v);
  middles.sort((a, b) => dot(a, along) - dot(b, along));
  const x = tubesAt === 'front' ? along : tubesAt === 'rear' ? along.map(v => -v) : null;
  if (!x) throw new Error(`no radiator end "${tubesAt}"`);
  const y = unit(sub(mean(inner), mean(outer))), z = cross(x, y);
  if (Math.abs(dot(x, y)) > 1e-6) throw new Error('the rows are not a radiator\'s two faces apart');
  // Its fans lie along its own X; each on a middle, in order.
  const fans = tubesAt === 'front' ? middles : [...middles].reverse();
  const at = sub(mean(fans), x.map(v => v * TITAN_RADIATOR_FANS.reduce((sum, c) => sum + c, 0) / TITAN_RADIATOR_FANS.length));
  fans.forEach((middle, i) => {
    if (!(Math.hypot(...sub(add(at, x, TITAN_RADIATOR_FANS[i]), middle)) <= 1)) throw new Error('the rows are not the radiator\'s fans apart');
  });
  const radiator = createTitanRadiator(T, {anisotropy});
  radiator.root.position.fromArray(at);
  radiator.root.quaternion.setFromRotationMatrix(new T.Matrix4().makeBasis(...[x, y, z].map(v => new T.Vector3(...v))));
  return {radiator, at, axes: {x, y, z}};
}

// ---- what a tube keeps clear of ------------------------------------------------------
// Each keep tells, for a point (x, y, z), how far it is outside (below 0:
// inside), and writes the way out into `out`.
function boxKeep(min, max) {
  const q = [0, 0, 0];
  return (x, y, z, out) => {
    const p = [x, y, z];
    let far = 0;
    for (let k = 0; k < 3; k++) {q[k] = Math.max(min[k] - p[k], p[k] - max[k]); far += Math.max(q[k], 0) ** 2;}
    if (far > 0) {
      far = Math.sqrt(far);
      for (let k = 0; k < 3; k++) out[k] = q[k] > 0 ? (p[k] > max[k] ? q[k] : -q[k]) / far : 0;
      return far;
    }
    const k = q[0] >= q[1] && q[0] >= q[2] ? 0 : q[1] >= q[2] ? 1 : 2;
    out[0] = out[1] = out[2] = 0; out[k] = p[k] > (min[k] + max[k]) / 2 ? 1 : -1;
    return q[k];
  };
}
function capsuleKeep(a, b, radius) {
  const ab = sub(b, a), length = dot(ab, ab);
  return (x, y, z, out) => {
    const t = Math.min(1, Math.max(0, ((x - a[0]) * ab[0] + (y - a[1]) * ab[1] + (z - a[2]) * ab[2]) / length));
    const dx = x - a[0] - t * ab[0], dy = y - a[1] - t * ab[1], dz = z - a[2] - t * ab[2], n = Math.hypot(dx, dy, dz) || 1e-9;
    out[0] = dx / n; out[1] = dy / n; out[2] = dz / n;
    return n - radius;
  };
}
// The head's shell: its outline seen through the glass, the cap's rounded
// square (centred on `middle`, `half` its half sizes, its corners rounded by
// `corner`), from the copper's face up to the cap's top ([z0, z1]).
function shellKeep([cx, cy], [hx, hy], corner, [z0, z1]) {
  return (x, y, z, out) => {
    const px = x - cx, py = y - cy, qx = Math.abs(px) - hx + corner, qy = Math.abs(py) - hy + corner;
    const ox = Math.max(qx, 0), oy = Math.max(qy, 0), round = Math.hypot(ox, oy), side = round + Math.min(Math.max(qx, qy), 0) - corner;
    let gx = 0, gy = 0;
    if (round > 0) {gx = ox / round * (Math.sign(px) || 1); gy = oy / round * (Math.sign(py) || 1);} else if (qx > qy) gx = Math.sign(px) || 1; else gy = Math.sign(py) || 1;
    const across = Math.max(z0 - z, z - z1), gz = z > (z0 + z1) / 2 ? 1 : -1;
    if (side > 0 && across > 0) {const n = Math.hypot(side, across); out[0] = gx * side / n; out[1] = gy * side / n; out[2] = gz * across / n; return n;}
    if (side > across) {out[0] = gx; out[1] = gy; out[2] = 0; return side;}
    out[0] = out[1] = 0; out[2] = gz; return across;
  };
}
// The glass: under its inner face.
const glassKeep = face => (x, y, z, out) => {out[0] = out[1] = 0; out[2] = -1; return face - z;};
// The dip's floor: above a height.
const floorKeep = height => (x, y, z, out) => {out[0] = out[2] = 0; out[1] = 1; return y - height;};
// The board: its tallest parts' height off its face everywhere but over the
// head's own footprint ([x0, x1, y0, y1]), where it is `low`; or, handed
// the drawn board's heights (boardHeights), those.
const boardKeep = (face, {tall, low}, [x0, x1, y0, y1], heights = null) => (x, y, z, out) => {
  out[0] = out[1] = 0; out[2] = 1;
  return z - face - (heights ? heights(x, y) : x > x0 && x < x1 && y > y0 && y < y1 ? low : tall);
};
// The drawn board's parts as heights off its face: the highest point of its
// triangles over each 2 mm square of the case's x and y, then the highest
// within `reach` of each square, so a tube that far across is over them all.
// `board` is the board's root as createB550Tomahawk makes it, its parts in
// the case's millimetres relative to it.
function boardHeights(T, board, face, reach) {
  board.updateMatrixWorld(true);
  const back = board.matrixWorld.clone().invert(), STEP = 2, v = new T.Vector3(), m = new T.Matrix4(), box = new T.Box3();
  board.traverse(o => {if (o.isMesh) {o.geometry.computeBoundingBox(); box.union(o.geometry.boundingBox.clone().applyMatrix4(m.multiplyMatrices(back, o.matrixWorld)));}});
  const x0 = box.min.x - reach, y0 = box.min.y - reach, nx = Math.ceil((box.max.x + reach - x0) / STEP) + 1, ny = Math.ceil((box.max.y + reach - y0) / STEP) + 1;
  const top = new Float32Array(nx * ny);
  board.traverse(o => {
    if (!o.isMesh) return;
    m.multiplyMatrices(back, o.matrixWorld);
    const p = o.geometry.attributes.position, index = o.geometry.index, count = index ? index.count : p.count, t = [];
    for (let i = 0; i < count; i++) {
      v.fromBufferAttribute(p, index ? index.getX(i) : i).applyMatrix4(m); t.push(v.x, v.y, v.z);
      if (t.length < 9) continue;
      const h = Math.max(t[2], t[5], t[8]) - face;
      const a0 = Math.floor((Math.min(t[0], t[3], t[6]) - x0) / STEP), a1 = Math.floor((Math.max(t[0], t[3], t[6]) - x0) / STEP);
      const b0 = Math.floor((Math.min(t[1], t[4], t[7]) - y0) / STEP), b1 = Math.floor((Math.max(t[1], t[4], t[7]) - y0) / STEP);
      for (let a = a0; a <= a1; a++) for (let b = b0; b <= b1; b++) top[b * nx + a] = Math.max(top[b * nx + a], h);
      t.length = 0;
    }
  });
  const cells = Math.ceil(reach / STEP), wide = new Float32Array(nx * ny);
  for (let b = 0; b < ny; b++) for (let a = 0; a < nx; a++) {
    let h = 0;
    for (let db = -cells; db <= cells; db++) for (let da = -cells; da <= cells; da++) {
      const aa = a + da, bb = b + db;
      if (aa >= 0 && aa < nx && bb >= 0 && bb < ny && (da * da + db * db) * STEP * STEP <= (reach + STEP) ** 2) h = Math.max(h, top[bb * nx + aa]);
    }
    wide[b * nx + a] = h;
  }
  return (x, y) => {
    const a = Math.round((x - x0) / STEP), b = Math.round((y - y0) / STEP);
    return a >= 0 && a < nx && b >= 0 && b < ny ? wide[b * nx + a] : 0;
  };
}

// Settles the tubes' points among their keeps. Every round: each point is
// drawn toward where its neighbours bend least; every point is moved out of
// anything it has entered and away from the other tube; then, a few times
// over, every step is set to the length the tube shares out and no joint
// bends tighter than `bend` (a point no further from the middle between its
// two neighbours than step² / 2 bend). Two points at each end stay where
// they are: on the port and one step out along it.
function settle(tubes, {rounds, radius, clear, gap, bend}) {
  const n = tubes[0].points.length / 3 - 1, K = new Float64Array(3 * (n + 1)), out = [0, 0, 0];
  const free = i => i > 1 && i < n - 1 ? 1 : 0;
  for (let round = 0; round < rounds; round++) {
    for (const {points: P, keeps} of tubes) {
      for (let i = 1; i < n; i++) for (let c = 0; c < 3; c++) K[3 * i + c] = P[3 * i - 3 + c] + P[3 * i + 3 + c] - 2 * P[3 * i + c];
      for (let i = 2; i < n - 1; i++) for (let c = 0; c < 3; c++) P[3 * i + c] -= .055 * (K[3 * i - 3 + c] + K[3 * i + 3 + c] - 2 * K[3 * i + c]);
      for (let i = 2; i < n - 1; i++) for (const keep of keeps) {
        const d = keep(P[3 * i], P[3 * i + 1], P[3 * i + 2], out), short = radius + clear - d;
        if (short > 0) {P[3 * i] += out[0] * short; P[3 * i + 1] += out[1] * short; P[3 * i + 2] += out[2] * short;}
      }
    }
    if (tubes.length === 2) {
      const A = tubes[0].points, B = tubes[1].points, least = 2 * radius + gap;
      for (let i = 2; i < n - 1; i++) for (let j = 2; j < n - 1; j++) {
        const dx = B[3 * j] - A[3 * i], dy = B[3 * j + 1] - A[3 * i + 1], dz = B[3 * j + 2] - A[3 * i + 2];
        if (Math.abs(dx) >= least || Math.abs(dy) >= least || Math.abs(dz) >= least) continue;
        const l = Math.hypot(dx, dy, dz);
        if (l >= least || l < 1e-9) continue;
        const k = (least - l) / l / 2;
        A[3 * i] -= k * dx; A[3 * i + 1] -= k * dy; A[3 * i + 2] -= k * dz;
        B[3 * j] += k * dx; B[3 * j + 1] += k * dy; B[3 * j + 2] += k * dz;
      }
    }
    shape(tubes, 6, bend);
  }
  shape(tubes, 200, bend);
}

// Sets every step of each tube to the length it shares out and keeps every
// joint within `bend` (the two beside the ports within half of it), `passes`
// times over, back and forth.
function shape(tubes, passes, bend) {
  const n = tubes[0].points.length / 3 - 1, free = i => i > 1 && i < n - 1 ? 1 : 0;
  for (const {points: P, step} of tubes) {
    const most = step * step / (2 * bend);
    for (let pass = 0; pass < passes; pass++) {
      const forward = pass % 2 === 0;
      for (let s = forward ? 0 : n - 1; forward ? s < n : s >= 0; s += forward ? 1 : -1) {
        const wa = free(s), wb = free(s + 1);
        if (!wa && !wb) continue;
        const a = 3 * s, b = a + 3, dx = P[b] - P[a], dy = P[b + 1] - P[a + 1], dz = P[b + 2] - P[a + 2], l = Math.hypot(dx, dy, dz);
        const k = (l - step) / l / (wa + wb);
        if (wa) {P[a] += k * dx; P[a + 1] += k * dy; P[a + 2] += k * dz;}
        if (wb) {P[b] -= k * dx; P[b + 1] -= k * dy; P[b + 2] -= k * dz;}
      }
      for (let i = forward ? 1 : n - 1; forward ? i < n : i > 0; i += forward ? 1 : -1) {
        const wi = free(i), wa = free(i - 1), wb = free(i + 1), weight = wi + (wa + wb) / 4;
        if (!weight) continue;
        const a = 3 * i - 3, m = 3 * i, b = 3 * i + 3, limit = i === 1 || i === n - 1 ? most / 2 : most;
        const dx = P[m] - (P[a] + P[b]) / 2, dy = P[m + 1] - (P[a + 1] + P[b + 1]) / 2, dz = P[m + 2] - (P[a + 2] + P[b + 2]) / 2, h = Math.hypot(dx, dy, dz);
        if (h <= limit) continue;
        const k = (h - limit) / h / weight;
        P[m] -= wi * k * dx; P[m + 1] -= wi * k * dy; P[m + 2] -= wi * k * dz;
        P[a] += wa * k * dx / 2; P[a + 1] += wa * k * dy / 2; P[a + 2] += wa * k * dz / 2;
        P[b] += wb * k * dx / 2; P[b + 1] += wb * k * dy / 2; P[b + 2] += wb * k * dz / 2;
      }
    }
  }
}

// A tube's first lie: a curve leaving each port along it and as long as the
// tube, reaching `reach` times as far out of the radiator's port as out of
// the head's. A stiff tube between these ports has more than one lie that
// bends about as little: leaving the head it can climb to the fans and
// press on them, or turn sooner and hang lower toward the radiator's end and
// come up into its port from below. Reaching half again as far out of the
// radiator's port starts it in the second, which bends as little (measured,
// on the settled tubes) and hangs about 18 mm lower, as their weight would
// have it, clear of the fans.
function firstLie(T, from, to, length, reach) {
  const p0 = new T.Vector3(...from.position), p3 = new T.Vector3(...to.position);
  const d0 = new T.Vector3(...from.direction).normalize(), d3 = new T.Vector3(...to.direction).normalize();
  const curve = h => new T.CubicBezierCurve3(p0, p0.clone().addScaledVector(d0, h), p3.clone().addScaledVector(d3, reach * h), p3);
  let lo = 0, hi = length;
  for (let i = 0; i < 40; i++) {const h = (lo + hi) / 2; if (curve(h).getLength() < length) lo = h; else hi = h;}
  return curve(lo);
}

// The other first lie, for ports that curve cannot join clear of the parts:
// out of the head's port, out from the board to the free middle of the
// case's depth (`room.z`), over the head if the way crosses it (`room.over`),
// across to below the radiator's port under the fans (`room.under`) and up
// into it, the length to spare hanging down (and a little toward the glass)
// on the side away from the head. Laid for the middle of the two tubes and
// spread to each, from its own port to its own port.
function hangingLies(T, joins, room, length, n) {
  const A = mean(joins.map(([from]) => from.position)), B = mean(joins.map(([, to]) => to.position));
  const W1 = add(A, unit(mean(joins.map(([from]) => unit(from.direction)))), 20), dB = unit(joins[0][1].direction);
  const crosses = (A[0] - room.head) * (B[0] - room.head) < 0;
  const W2 = [W1[0], crosses ? Math.max(W1[1], room.over) : W1[1], Math.max(W1[2], room.z)];
  const W4 = [B[0], room.under, room.z], W5 = [B[0], room.under, B[2]], W6 = add(B, dB, 20);
  const f = crosses && Math.abs(W2[0] - room.head) < Math.abs(W4[0] - room.head) ? .7 : crosses ? .3 : .5;
  const lie = s => new T.CatmullRomCurve3([A, W1, W2, add(add(W2, sub(W4, W2), f), unit([0, -1, .3]), s), W4, W5, W6, B]
    .map(p => new T.Vector3(...p)), false, 'centripetal');
  let lo = 0, hi = length;
  if (lie(0).getLength() < length) for (let i = 0; i < 40; i++) {const s = (lo + hi) / 2; if (lie(s).getLength() < length) lo = s; else hi = s;}
  const middle = lie(lo).getSpacedPoints(n).map(v => v.toArray());
  return joins.map(([from, to]) => middle.map((p, k) => add(add(p, sub(from.position, A), 1 - k / n), sub(to.position, B), k / n)));
}

// The round lie, for tubes that leave the head on the side away from the
// radiator's end and bend down: round the outside of the head's shell and
// under it, as a photograph of real ones shows them. The tube from
// the lower port goes on out of its port, down and toward the glass, to the
// dip (`room.floor`; with no floor, as deep as SECOND_COOLER_ESTIMATES has
// it), under the shell's foot (`room.shell`) toward the radiator's end at
// the depth it came down to, and rises across the board, at first gently
// (its middle `lay.sag` under the straight way), into its port from below;
// the length it has to spare is bowed out toward the glass on the way up
// (the side where more bow is longer: at least bow, the lie is about as long
// as the tube). The other runs beside it as a pair of tubes runs: as far off
// as their ports stand across their way out, then lying on it through the
// dip (`wide` above it, so between it and the shell's bottom), then turning
// to stand as the radiator's two ports stand. Each from its own port to its
// own port.
function roundLies(T, joins, room, length, n, lay) {
  const step = length / n, radius = TITAN_DIMENSIONS.tube.outer / 2, {shell} = room, wide = 2 * radius + lay.gap + 2;
  const inner = joins[0][0].position[1] <= joins[1][0].position[1] ? 0 : 1, [[from, to], [beside, besideTo]] = [joins[inner], joins[1 - inner]];
  const A = from.position, d0 = unit(from.direction), B = to.position, d3 = unit(to.direction);
  // Along the case toward the radiator's end; the dip; where its way out comes down to it.
  const way = Math.sign(B[0] - A[0]) || 1, y = (room.floor ?? shell.bottom - SECOND_COOLER_ESTIMATES.dip) + 2;
  const [near, far] = way > 0 ? [shell.left, shell.right] : [shell.right, shell.left];
  const D = add(A, d0, d0[1] < -.1 ? Math.max((A[1] - y) / -d0[1], 10) : 10);
  D[1] = y;
  const F = [near + 15 * way, y, D[2]], G = [far + 15 * way, y + 15, D[2]], J = add(B, d3, 50);
  const lie = bow => {
    const H = add(mean([G, J]), [0, -lay.sag, bow]);
    return new T.CatmullRomCurve3([A, add(A, d0, step), D, F, G, H, J, add(B, d3, step), B].map(p => new T.Vector3(...p)), false, 'centripetal');
  };
  let least = -60;
  for (let bow = -55; bow <= 200; bow += 5) if (lie(bow).getLength() < lie(least).getLength()) least = bow;
  let lo = least, hi = 200;
  for (let i = 0; i < 40; i++) {const bow = (lo + hi) / 2; if (lie(bow).getLength() < length) lo = bow; else hi = bow;}
  const first = lie(lo).getSpacedPoints(n).map(v => v.toArray());
  // The other: off by `across` at its port, by the part of it square to the
  // way out soon after, by `wide` straight up through the dip, and by what
  // parts the radiator's ports at the end.
  const across = sub(beside.position, A);
  let square = sub(across, d0.map(v => v * dot(across, d0)));
  if (Math.hypot(...square) < wide) square = [0, 0, wide];
  const stack = [0, wide, 0], ends = sub(besideTo.position, B);
  const smooth = (a, b, t) => {const u = Math.min(1, Math.max(0, (t - a) / (b - a))); return u * u * (3 - 2 * u);};
  const second = first.map((p, k) => {
    const t = k / n, off = add(add(add(across, sub(square, across), smooth(0, .12, t)), sub(stack, square), smooth(.12, .28, t)), sub(ends, stack), smooth(.45, .92, t));
    return add(p, off);
  });
  return joins.map((_, i) => i === inner ? first : second);
}

// How far settled tubes fall short, in millimetres: the deepest any point is
// inside a keep (half the clearance allowed), how far they are into each
// other, off their length, and short of the tightest bend.
function shortfall(tubes, {radius, clear, gap, bend, length}) {
  const n = tubes[0].points.length / 3 - 1, out = [0, 0, 0];
  let worst = 0;
  for (const {points: P, keeps, step} of tubes) {
    let real = 0;
    for (let i = 0; i < n; i++) real += Math.hypot(P[3 * i + 3] - P[3 * i], P[3 * i + 4] - P[3 * i + 1], P[3 * i + 5] - P[3 * i + 2]);
    worst = Math.max(worst, Math.abs(real - length));
    for (let i = 2; i < n - 1; i++) for (const keep of keeps) worst = Math.max(worst, radius + clear / 2 - keep(P[3 * i], P[3 * i + 1], P[3 * i + 2], out));
    for (let i = 1; i < n; i++) {
      const a = [P[3 * i] - P[3 * i - 3], P[3 * i + 1] - P[3 * i - 2], P[3 * i + 2] - P[3 * i - 1]], b = [P[3 * i + 3] - P[3 * i], P[3 * i + 4] - P[3 * i + 1], P[3 * i + 5] - P[3 * i + 2]];
      const turn = Math.acos(Math.min(1, Math.max(-1, dot(a, b) / Math.hypot(...a) / Math.hypot(...b))));
      if (turn > 1e-9) worst = Math.max(worst, (bend - step / turn) / 4);
    }
  }
  if (tubes.length === 2) {
    const [A, B] = tubes.map(t => t.points);
    for (let i = 0; i <= n; i++) for (let j = 0; j <= n; j++)
      worst = Math.max(worst, 2 * radius + gap / 2 - Math.hypot(B[3 * j] - A[3 * i], B[3 * j + 1] - A[3 * i + 1], B[3 * j + 2] - A[3 * i + 2]));
  }
  return worst;
}

// The two tubes between the head's ports and the radiator's: the pair of
// joins whose straight lines pass furthest apart (so they do not cross).
// Each pair of tubes is first laid one way (firstLie), settled together and
// measured (shortfall); if they fall short anywhere they are laid the other
// way (hangingLies), and the better of the two is kept: {fit: {short, way},
// tubes}. Then each is drawn where it settled, in createTitanTube's own
// sleeve.
function layTubes(T, {pump, radiator, keeps, room, lay, frame}) {
  const length = TITAN_DIMENSIONS.tube.length, radius = TITAN_DIMENSIONS.tube.outer / 2, n = lay.steps, step = length / n;
  const heads = pump.ports.map(port => ({...portInWorld(T, pump.root, port), name: port.name}));
  const ends = radiator.ports.map(port => ({...portInWorld(T, radiator.root, port), name: port.name}));
  const apart = joins => {
    let least = Infinity;
    for (let i = 0; i <= 16; i++) for (let j = 0; j <= 16; j++) {
      const [[a0, a1], [b0, b1]] = joins.map(([from, to]) => [from.position, to.position]);
      least = Math.min(least, Math.hypot(...sub(add(a0, sub(a1, a0), i / 16), add(b0, sub(b1, b0), j / 16))));
    }
    return least;
  };
  const [straight, crossed] = [[0, 1], [1, 0]].map(([a, b]) => [[heads[0], ends[a]], [heads[1], ends[b]]]);
  const joins = apart(straight) >= apart(crossed) ? straight : crossed;
  const start = lies => joins.map(([from, to], i) => {
    const points = new Float64Array(3 * (n + 1));
    lies[i].forEach((p, k) => points.set(p, 3 * k));
    points.set(from.position, 0); points.set(add(from.position, unit(from.direction), step), 3);
    points.set(add(to.position, unit(to.direction), step), 3 * (n - 1)); points.set(to.position, 3 * n);
    // Clear of the other tube's ferrule on the head, as of everything else.
    const other = joins[1 - i][0], d = unit(other.direction), w = TITAN_DIMENSIONS.tube.outer;
    return {from, to, points, step, keeps: [...keeps, capsuleKeep(add(other.position, d, -2 * w), add(other.position, d, -1), .75 * w)]};
  });
  const ways = [['curve', () => joins.map(([from, to]) => firstLie(T, from, to, length, lay.reach).getSpacedPoints(n).map(v => v.toArray()))],
    ['hanging', () => hangingLies(T, joins, room, length, n)]];
  // Tubes that leave the head away from the radiator's end and bend down out
  // of their elbows go round the shell's foot first.
  const away = dot(sub(mean(ends.map(end => end.position)), mean(heads.map(port => port.position))), frame.x) < 0;
  if (away && heads.every(port => port.direction[1] < 1e-6)) ways.unshift(['round', () => roundLies(T, joins, room, length, n, lay)]);
  let best = null;
  for (const [name, way] of ways) {
    const tubes = start(way());
    settle(tubes, {rounds: lay.rounds, radius, clear: lay.clear, gap: lay.gap, bend: lay.firm});
    const short = shortfall(tubes, {radius, clear: lay.clear, gap: lay.gap, bend: lay.bend, length});
    if (!best || short < best.short) best = {tubes, short, way: name};
    if (short < .5) break;
  }
  const fit = Object.freeze({short: +best.short.toFixed(2), way: best.way});
  return {fit, tubes: best.tubes.map(({from, to, points}) => {
    const first = createTitanTube(T, from, to, {segments: 8});
    // Through the settled points, a smooth curve whose bend changes without
    // jumps (a cubic spline: each point's tangent such that the bend runs on
    // smoothly from one piece into the next), leaving and reaching the ports
    // straight along them.
    const P = Array.from({length: n + 1}, (_, i) => new T.Vector3(points[3 * i], points[3 * i + 1], points[3 * i + 2]));
    const m = Array.from({length: n + 1}, () => new T.Vector3());
    m[0].set(...unit(from.direction)); m[n].set(...unit(to.direction)).negate();
    {
      const c = new Float64Array(n + 1), d = Array.from({length: n + 1}, () => new T.Vector3());
      for (let i = 1; i < n; i++) {
        const rhs = P[i + 1].clone().sub(P[i - 1]).multiplyScalar(3 / step);
        if (i === 1) rhs.sub(m[0]);
        if (i === n - 1) rhs.sub(m[n]);
        const w = 4 - (i > 1 ? c[i - 1] : 0);
        c[i] = 1 / w; d[i] = rhs.sub(i > 1 ? d[i - 1] : new T.Vector3()).multiplyScalar(1 / w);
      }
      for (let i = n - 1; i >= 1; i--) m[i].copy(d[i]).sub(i < n - 1 ? m[i + 1].clone().multiplyScalar(c[i]) : new T.Vector3());
    }
    const curve = new T.CurvePath();
    for (let i = 0; i < n; i++) curve.add(new T.CubicBezierCurve3(P[i], P[i].clone().addScaledVector(m[i], step / 3), P[i + 1].clone().addScaledVector(m[i + 1], -step / 3), P[i + 1]));
    const real = curve.getLength(), {radialSegments} = first.mesh.geometry.parameters;
    first.mesh.geometry.dispose();
    first.mesh.geometry = new T.TubeGeometry(curve, 3 * n, radius, radialSegments, false);
    // The braid as close-woven along it as createTitanTube made it.
    first.mesh.material.bumpMap.repeat.x *= real / first.length;
    first.mesh.name = `TITAN · Tube from the ${from.name}`;
    return {mesh: first.mesh, curve, length: real, from: from.name, to: to.name};
  })};
}

// What every tube keeps clear of: the head (its shell, the cap's rounded
// square, from the copper up to the top), the radiator's body and ferrules, the fans' frames (both rows,
// the front's and the back's, the back's at its biggest), the glass's inner
// face, the board, and the dip's floor: no tube's middle lower than `dip`
// below the bottom of the head's shell. And the room a hanging lie has
// (hangingLies): the free middle of the depth between the parts and the
// glass, a height under the fans' frames and one over the head, and the
// head's middle along the case; and the room round the shell (roundLies):
// the shell's sides along the case, its bottom and its front toward the
// glass, and the floor.
function keepsFor(T, {pump, radiator, rows, datum, board, at, frame, lay, dip}) {
  const box = b => boxKeep(b.min.toArray(), b.max.toArray()), spare = TITAN_DIMENSIONS.tube.outer / 2 + lay.clear + 6;
  const head = boxOf(T, named(pump.root, 'TITAN · Cap side light'));
  head.expandByPoint(new T.Vector3(...at)).expandByPoint(new T.Vector3(...add(at, frame.y, TITAN_DIMENSIONS.pump.height)));
  const middle = head.getCenter(new T.Vector3()), size = head.getSize(new T.Vector3());
  const keeps = [shellKeep([middle.x, middle.y], [size.x / 2, size.y / 2], SHELL_CORNER, [head.min.z, head.max.z]),
    box(boxOf(T, named(radiator.root, 'TITAN radiator · Body'))), box(boxOf(T, named(radiator.root, 'TITAN radiator · Ferrules')))];
  const fan = (middle, facing, size) => {
    const min = middle.map((v, k) => v - (facing[k] ? FAN_DEPTH : size) / 2), max = middle.map((v, k) => v + (facing[k] ? FAN_DEPTH : size) / 2);
    keeps.push(boxKeep(min, max));
    return min;
  };
  const out = unit(sub(mean(rows.outer), mean(rows.inner))).map(v => Math.abs(v) > .5 ? 1 : 0);
  rows.outer.forEach(middle => fan(middle, out, 120));
  const under = Math.min(...rows.inner.map(middle => fan(middle, out, 120)[1])) - spare;
  for (const middle of CASE_7000D_MOUNTS.front.fans[120]) fan(middle, CASE_7000D_MOUNTS.front.facing, 120);
  for (const middle of CASE_7000D_MOUNTS.rear.fans[140]) fan(middle, CASE_7000D_MOUNTS.rear.facing, 140);
  const footprint = boxOf(T, pump.root), glass = GLASS_7000D.outer - GLASS_7000D.thickness;
  const heights = board ? boardHeights(T, board, datum.face, TITAN_DIMENSIONS.tube.outer / 2) : null;
  keeps.push(glassKeep(glass), boardKeep(datum.face, SECOND_COOLER_BOARD, [footprint.min.x, footprint.max.x, footprint.min.y, footprint.max.y], heights));
  const floor = Number.isFinite(dip) ? head.min.y - dip : null;
  if (floor !== null) keeps.push(floorKeep(floor - TITAN_DIMENSIONS.tube.outer / 2 - lay.clear));
  // The memory over its four slots.
  const slots = Object.values(B550_DIMM_SLOTS), [v0, v1] = B550_DIMM_RUN;
  keeps.push(boxKeep(b550Point(datum, Math.min(...slots) - RIPJAWS.thickness / 2, v1, 0), b550Point(datum, Math.max(...slots) + RIPJAWS.thickness / 2, v0, SECOND_COOLER_BOARD.memory)));
  const room = {z: Math.min(glass - spare, Math.max(head.max.z, datum.face + SECOND_COOLER_BOARD.memory) + spare), under, over: head.max.y + spare, head: (head.min.x + head.max.x) / 2,
    floor, shell: {left: head.min.x, right: head.max.x, bottom: head.min.y, front: head.max.z}};
  return {keeps, room};
}

// Where its screen's picture is, for whoever asks where the screens stand (case-lights.js,
// screenPlaces). `screen` is createSecondCooler's: {of: the glass, grid: the corners of the
// square the round picture fills, in the glass's own frame (the pump's), [[top left, top
// right], [bottom left, bottom right]] of the picture as the drawing shows it: the picture
// as case-titan.js lays it, turned as case-second-screen.js turns its texture by
// `screen.turn` (the texture's own turn, about its middle; 0 and 180 are what a head is
// stood at); round: only the disc inside that square is seen; pixels: the real screen's}.
// Only read.
export function coolerScreenGrid(screen) {
  const r = TITAN_SCREEN.visibleDiameter / 2, a = screen.turn * Math.PI / 180, c = Math.cos(a), s = Math.sin(a);
  // the picture's own right and up on the glass: the glass's (u toward `right`, v toward `up`) turned with the texture
  const right = TITAN_SCREEN.right.map((v, k) => c * v + s * TITAN_SCREEN.up[k]), up = TITAN_SCREEN.up.map((v, k) => c * v - s * TITAN_SCREEN.right[k]);
  const at = (x, y) => TITAN_SCREEN.centre.map((v, k) => v + r * (x * right[k] + y * up[k]));
  return {of: screen.mesh, round: true, pixels: [...TITAN_SCREEN.resolution], grid: [[at(-1, 1), at(1, 1)], [at(-1, -1), at(1, -1)]]};
}

// ---- the cooler in the case -------------------------------------------------------------
// The cooler in the case's own millimetres: {root, pump, radiator, tubes,
// fit, screen, seat, faults}. `pump` and `radiator` are createTitanPump's
// and createTitanRadiator's own results, their roots placed; `tubes` each
// {mesh, curve, length, from, to} (the ports' names); `fit` how far they
// fall short and which way they were laid ({short, way}: 'round', 'curve'
// or 'hanging'); `screen` where the screen is and which way its picture
// stands ({mesh, centre, normal, up, turn}); `seat` where the copper's
// middle is. The arrangement it was laid in is the root's
// `userData.arrangement`, and the estimated part of it `userData.estimates`.
// A part that cannot be built is left out and named in `faults`; the rest
// stand.
export function createSecondCooler(T, {datum = ATX_DATUM_7000D, board = null, rows = SECOND_COOLER_ROWS, tubesAt = SECOND_COOLER_ARRANGEMENT.tubesAt,
  head = SECOND_COOLER_ARRANGEMENT.head, swivel = SECOND_COOLER_ARRANGEMENT.swivel, dip = SECOND_COOLER_ARRANGEMENT.dip, anisotropy = 4} = {}) {
  const root = new T.Group(); root.name = 'The other PC · TITAN 360 cooler';
  root.userData = {units: 'mm', device: 'second-pc', info: SECOND_COOLER_INFO, arrangement: {tubesAt, head, swivel, dip}, estimates: {swivel, dip}};
  const faults = [];
  const attempt = (what, make) => {
    try {return make();} catch (error) {faults.push(what); console.warn(`The other PC's cooler: its ${what} could not be drawn`, error); return null;}
  };
  const stood = attempt('pump', () => standPump(T, {datum, head, swivel}));
  const laid = attempt('radiator', () => layRadiator(T, {rows, tubesAt, anisotropy}));
  if (stood) root.add(stood.pump.root);
  if (laid) root.add(laid.radiator.root);
  root.updateMatrixWorld(true);

  // The screen as the head stands it: its middle, the way it faces, its
  // picture's up as case-titan.js lays it, and how far a picture is to be
  // turned, in degrees clockwise to someone facing the screen, to stand upright
  // to them: 0 with the head turned to the front, 180 with it turned to the
  // back, where the picture's up as laid points down.
  let screen = null;
  if (stood) {
    const {x, y, z} = stood.frame, inCase = v => [0, 1, 2].map(k => v[0] * x[k] + v[1] * y[k] + v[2] * z[k]);
    const up = inCase(TITAN_SCREEN.up), normal = inCase(TITAN_SCREEN.normal), centre = add(stood.at, inCase(TITAN_SCREEN.centre));
    // Seen from in front, clockwise is about -normal.
    const turn = Math.round(Math.atan2(dot(cross(up, [0, 1, 0]), normal.map(v => -v)), dot(up, [0, 1, 0])) * 180 / Math.PI);
    screen = Object.freeze({mesh: stood.pump.screen, centre: Object.freeze(centre), normal: Object.freeze(normal), up: Object.freeze(up), turn: (turn % 360 + 360) % 360});
  }

  const laidTubes = stood && laid ? attempt('tubes', () => {
    if (dip !== null && !Number.isFinite(dip)) throw new Error('the dip is a number of millimetres, or null');
    const {keeps, room} = keepsFor(T, {pump: stood.pump, radiator: laid.radiator, rows, datum, board, at: stood.at, frame: stood.frame, lay: SECOND_COOLER_LAY, dip});
    return layTubes(T, {pump: stood.pump, radiator: laid.radiator, keeps, room, lay: SECOND_COOLER_LAY, frame: stood.frame});
  }) : null;
  const tubes = laidTubes?.tubes ?? [];
  for (const tube of tubes) root.add(tube.mesh);

  return {root, pump: stood?.pump ?? null, radiator: laid?.radiator ?? null, tubes, fit: laidTubes?.fit ?? null, screen,
    seat: stood ? Object.freeze({at: Object.freeze(stood.at), lid: AM4_LID}) : null, faults};
}
