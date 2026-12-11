/**
 * A Corsair ST100 RGB headset stand on the desk, with a 1 ft USB-C to
 * Micro-B cable run to the socket it is plugged into.
 * Units: case millimeters (+X front, +Y up, +Z glass side), as case-model.js;
 * the stand's own +Z is its logo side, its +X the right as you face the logo.
 *
 * Sources: LDLC's listing (120 × 120 × 250 mm, 700 g); Corsair's product
 * photos (CA-9011167 gallery) and quick start guide; the close-ups in Legit
 * Reviews' and Tech4Gamers' reviews. The aluminium J (foot plate, post and
 * hook arm), the base's corners and the ports are traced from the straight-on
 * front, rear and both side photos with their perspective worked out (camera
 * about 1 m away, 18 cm up), then scaled to the listing's height; the rubber
 * foot, light pipe and body from the side close-ups; the logo from the front
 * photo. The PC cable's Micro-B port is on the rear of the base under the post
 * (the guide's F), the 3.5 mm jack and a USB 3.1 port on its right side, the
 * other USB 3.1 port on the foot plate.
 * Checked by laying renders through cameras fitted to the four
 * straight-on photos over them: outlines, ports, screws, logo and light pipe
 * land within about half a millimeter. That check and the reviews' close-ups
 * (the arm from above, the logo and the base unlit) gave: the arm's tip has
 * its two front corners rounded in plan, the post's back corners are square;
 * the screws are 5 mm button heads in 6 mm counterbores; the side ports'
 * steel lips are 12.9 × 5.6 mm; the J is bead-blasted, so matte; unlit, the
 * logo is a smooth, lighter grey window. The arm has no pad. The round along
 * the base's top edge is dark polish: Corsair's renders light it up, the
 * reviews' photos show it dark.
 * Estimates: the tip's 3 mm corners (the pictures give 2.2 to 4.4), the
 * screws' heads, the base's height (the photos put its top 19.3 to 19.9 mm up
 * at the listing's width) and the tip's reach to about a millimeter. Unlit,
 * the real light pipe is a frosted white; it stays darker here, as a lighter
 * one washes out its lit colour on the page.
 * Its nine LEDs keep the order seen by eye on a real one: eight round the
 * light pipe from the back middle, clockwise seen from above, and the logo
 * fifth. Where it stands is the build's (below).
 * Pure geometry: no DOM, network or hardware access.
 */
import { mergeGeometries, pointAlong } from './case-model.js';
import { kneeScale } from './case-fans.js';
import { usbCPlug, seat } from './case-antenna.js';
import { BUILD } from './case-build.js';

export const STAND_DIMENSIONS = Object.freeze({width: 120, depth: 120, height: 250});
// Its USB 2.0 hub, straight in the root port (the LED driver, 0a34, is behind it).
export const STAND_USB = Object.freeze({vendor: '1b1c', product: '0a36'});
// Where it stands is this PC's own, said in its build (orchestratorgb/pc/build.py, `poses`):
// the base's centre on the desk and its turn about the upright, its logo toward
// the glass side with no turn.
const [STAND_X, STAND_Z, STAND_TURN] = BUILD.poses.stand;
export const STAND_POSE = Object.freeze({position: [STAND_X, 0, STAND_Z], rotationY: STAND_TURN});
export const STAND_INFO = Object.freeze({
  model: 'Corsair ST100 RGB',
  kind: 'Headset stand · Corsair',
  about: 'An aluminium headset stand with RGB lighting round its base and in its logo, a built-in 7.1 surround USB sound card with a 3.5 mm headset jack, and two USB 3.1 ports.',
});

// Its card's status, from the stream's `usb` reading and the socket it was
// placed in: whether the PC sees it, and where.
export function standStatus(reading, socket) {
  if (!Array.isArray(reading?.devices)) return {state: 'unknown', text: 'Checking', where: 'Waiting for the PC\'s USB report'};
  if (!reading.devices.some(d => d?.vendor === STAND_USB.vendor && d?.product === STAND_USB.product))
    return {state: 'missing', text: 'Not plugged in', where: 'The PC does not see it on USB'};
  return {state: 'connected', text: 'Connected', where: socket ? `In ${socket.name}` : 'In a USB port not mapped yet'};
}

// ---- the base ---------------------------------------------------------------
// A rounded square (14 mm corners): a rubber foot set in under the light pipe,
// then the satin black body with a polished round along its top edge.
const HALF = 60, CORNER = 14, TOP = 19.4;
const FOOT = [[1.6, 0], [1.6, 1]];
const PIPE = [[.35, 1], [.35, 3.7], [.6, 3.9]];
const BODY = [[.6, 3.9], [.15, 4.2], [0, 4.8], [0, 18.6]], ROUND = [[0, 18.6], [.12, 19], [.35, 19.25], [.8, TOP]];
// Round the outline from the back middle: along the back to the right, up the
// right side, across the front and down the left; `s` is the distance along
// the full-size outline (0 to PERIMETER), the same for every inset.
const STRAIGHT = 2 * (HALF - CORNER), ARC = Math.PI / 2 * CORNER;
export const PERIMETER = 4 * (STRAIGHT + ARC);
function outline(inset) {
  const h = HALF - inset, r = Math.max(.5, CORNER - inset), c = h - r, points = [];
  // Straights as [from, to, length on the full-size outline, steps]; corners as [centre, start angle].
  const legs = [[[0, -h], [c, -h], STRAIGHT / 2, 8], [[c, -c], -Math.PI / 2], [[h, -c], [h, c], STRAIGHT, 16], [[c, c], 0],
    [[c, h], [-c, h], STRAIGHT, 16], [[-c, c], Math.PI / 2], [[-h, c], [-h, -c], STRAIGHT, 16], [[-c, -c], Math.PI], [[-c, -h], [0, -h], STRAIGHT / 2, 8]];
  let s = 0;
  for (const leg of legs) {
    if (leg.length === 4) {
      const [a, b, length, n] = leg;
      for (let i = 0; i < n; i++) points.push([a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n, s + length * i / n]);
      s += length;
    } else {
      const [[cx, cz], a0] = leg;
      for (let i = 0; i < 10; i++) {const a = a0 + i / 10 * Math.PI / 2; points.push([cx + r * Math.cos(a), cz + r * Math.sin(a), s + ARC * i / 10]);}
      s += ARC;
    }
  }
  points.push([0, -h, s]);
  return points;
}
// An indexed surface from rings of the outline, rows running up (or, `out`,
// outward on the desk), with the distance round the outline as u; `color`
// gives a row its vertex colour.
function rings(T, edges, {color, out = false} = {}) {
  const rows = edges.map(([inset, y]) => outline(inset).map(([x, z, s]) => [x, y, z, s])), m = rows[0].length;
  const positions = [], uv = [], colors = [], index = [];
  rows.forEach((row, i) => row.forEach(([x, y, z, s]) => {positions.push(x, y, z); uv.push(s / PERIMETER, i / (rows.length - 1)); if (color) colors.push(...color(i));}));
  for (let i = 0; i < rows.length - 1; i++) for (let j = 0; j < m - 1; j++) {
    const a = i * m + j, b = a + m;
    index.push(...(out ? [a, b + 1, b, a, a + 1, b + 1] : [a, b, b + 1, a, b + 1, a + 1]));
  }
  const geometry = new T.BufferGeometry();
  geometry.setAttribute('position', new T.Float32BufferAttribute(positions, 3));
  geometry.setAttribute('uv', new T.Float32BufferAttribute(uv, 2));
  if (color) geometry.setAttribute('color', new T.Float32BufferAttribute(colors, 3));
  geometry.setIndex(index); geometry.computeVertexNormals();
  return geometry;
}
// The flat top or bottom, as a fan from the middle.
function cap(T, inset, y, up) {
  const ring = outline(inset), positions = [0, y, 0], index = [];
  ring.forEach(([x, z]) => positions.push(x, y, z));
  for (let j = 1; j < ring.length; j++) index.push(0, up ? j + 1 : j, up ? j : j + 1);
  const geometry = new T.BufferGeometry();
  geometry.setAttribute('position', new T.Float32BufferAttribute(positions, 3)); geometry.setIndex(index);
  geometry.computeVertexNormals();
  return geometry;
}

// ---- the aluminium J ----------------------------------------------------------
// Its profile seen from the left, [z, y]: the foot plate in a channel along
// the base's top (flush, its end on the front face), the 16 mm fillet into
// the post at the back (its back flush with the base's, down to 12.7 mm), the
// upper fillet into the hook arm, and the arm's top: raised 1.9 mm over the
// post and at the tip, a shallow saddle between. 40 mm wide, 6.5 mm thick.
// Seen from above, the tip's two front corners are rounded (`round`); the
// post's back corners are square.
const J = {width: 40, back: -60.3, front: 60.3, bottom: 12.7, plate: TOP + .3, inner: -53.5, low: 15.8, high: 16.4,
  under: 241.7, saddle: 248.1, top: 250, tip: 20, round: 3, cut: 14};
// The profile, inset by `e`; the arm stops at `cut`, inside the tip (tipPiece),
// so the cut is not inset and the two meet without a seam.
function jProfile(T, e) {
  const {back, front, bottom, plate, inner, low, high, under, saddle, top, cut} = J, s = new T.Shape();
  s.moveTo(back + e, bottom + e); s.lineTo(front - e, bottom + e);
  s.lineTo(front - e, plate - .8); s.absarc(front - .8, plate - .8, .8 - e, 0, Math.PI / 2, false);
  s.lineTo(inner + low, plate - e); s.absarc(inner + low, plate + low, low + e, -Math.PI / 2, -Math.PI, true);
  s.lineTo(inner - e, under - high); s.absarc(inner + high, under - high, high + e, Math.PI, Math.PI / 2, true);
  s.lineTo(cut, under + e); s.lineTo(cut, top - e);
  s.lineTo(6.5, top - e); s.bezierCurveTo(4.25, top - e, 4.25, saddle - e, 2, saddle - e);
  s.lineTo(-50.5, saddle - e); s.bezierCurveTo(-52.5, saddle - e, -52.5, top - e, -54.5, top - e);
  s.lineTo(back + 1.5, top - e); s.absarc(back + 1.5, top - 1.5, 1.5 - e, Math.PI / 2, Math.PI, false);
  s.lineTo(back + e, bottom + e);
  return s;
}
// The tip's own profile from the cut, open there: under the arm, round its end
// and back along the raised top.
function tipSection(T, e) {
  const {under, top, tip, cut} = J, s = new T.Path();
  s.moveTo(cut, under + e); s.lineTo(tip - 2.5, under + e); s.absarc(tip - 2.5, under + 2.5, 2.5 - e, -Math.PI / 2, 0, false);
  s.lineTo(tip - e, top - 1.2); s.absarc(tip - 1.2, top - 1.2, 1.2 - e, 0, Math.PI / 2, false); s.lineTo(cut, top - e);
  return s.getPoints(6);
}
// The tip, swept across the arm in stand millimeters: rings at the J's
// rounded edges (`e` wide, as the extrusion's bevel) and round each front
// corner, the profile cut back to the corner's arc where it passes it.
function tipPiece(T, e) {
  const {width, tip, round} = J, half = width / 2, start = half - round, rings = [start];
  for (let k = 1; k <= 8; k++) rings.push(start + round * Math.sin(k / 16 * Math.PI));
  rings.push(half - e, half - e + e * Math.SQRT1_2);
  const xs = [...new Set(rings.map(x => Math.round(x * 50) / 50))].sort((a, b) => a - b), across = [...xs.map(x => -x).reverse(), ...xs];
  const inset = x => {const d = (Math.abs(x) - half + e) / e; return d > 0 ? e * (1 - Math.sqrt(Math.max(0, 1 - d * d))) : 0;};
  const reach = x => {const d = Math.abs(x) - start; return d > 0 ? tip - round + Math.sqrt(Math.max(0, round * round - d * d)) : tip;};
  const rows = across.map(x => tipSection(T, inset(x)).map(p => [x, p.y, Math.min(p.x, reach(x))]));
  const m = rows[0].length, positions = rows.flat(2), index = [];
  for (let i = 0; i < rows.length - 1; i++) for (let j = 0; j < m - 1; j++) {const a = i * m + j, b = a + m; index.push(a, b, b + 1, a, b + 1, a + 1);}
  const sweep = new T.BufferGeometry();
  sweep.setAttribute('position', new T.Float32BufferAttribute(positions, 3)); sweep.setIndex(index); sweep.computeVertexNormals();
  // The flat sides, closed along the cut.
  const caps = [], normals = [];
  for (const [row, sign] of [[rows[0], -1], [rows.at(-1), 1]]) {
    const ring = row.filter((p, j) => j === 0 || p[1] !== row[j - 1][1] || p[2] !== row[j - 1][2]);
    for (let j = 1; j < ring.length - 1; j++) {caps.push(...ring[0], ...(sign > 0 ? [...ring[j + 1], ...ring[j]] : [...ring[j], ...ring[j + 1]])); normals.push(sign, 0, 0, sign, 0, 0, sign, 0, 0);}
  }
  const sides = new T.BufferGeometry();
  sides.setAttribute('position', new T.Float32BufferAttribute(caps, 3)); sides.setAttribute('normal', new T.Float32BufferAttribute(normals, 3));
  return [sweep, sides];
}
// The Corsair sails on the post's face, traced from the lit logo in the front
// photo: [x, y] millimeters from its centre, x to the right facing it (19 mm
// wide); case-mousepad.js scales the same logo.
export const SAILS = [
  [[-0.2,5.5],[-0.2,5.4],[0.4,4],[0.8,3],[1.1,1.1],[1.1,-0.6],[0.9,-1.8],[0.6,-3.2],[0.2,-4.1],[0.1,-4.1],[0.1,-3.9],[0.3,-3],[0.3,-1.4],[0.2,0.4],[-2.6,2.4],[-4,3.2],[-4,3],[-3.4,1.1],[-3.2,-0.5],[-3.3,-2.4],[-3.5,-3.4],[-3.8,-4.6],[-3.9,-4.7],[-3.9,-4.4],[-3.8,-2.2],[-3.9,-1],[-6.7,0.5],[-7.7,1],[-7.9,1],[-8,0.9],[-7.6,0.1],[-7.3,-1.3],[-7.2,-2.7],[-7.3,-4.2],[-7.7,-5.6],[-8,-6.5],[-8.9,-8],[-9.5,-8.8],[-9.4,-8.9],[-5,-7.3],[-1.9,-6.3],[0.7,-5.6],[2.6,-5.2],[4.8,-5.1],[6.5,-5.2],[7.2,-5.4],[7.8,-5.7],[8.2,-6.1],[8.4,-6.4],[8.6,-6.4],[8.7,-6.3],[9,-5.8],[9.3,-5],[9.5,-3.9],[9.4,-2.8],[8.8,-1.9],[7.4,-0.4],[5.5,1.3],[1.7,4.3]],
  [[0.9,8.9],[0.8,8.8],[1.8,6.2],[2,4.7],[3.5,4],[4.7,3.4],[5.6,2.6],[6,2.2],[6.3,1.6],[6.5,1.5],[6.7,2.5],[6.6,3.4],[6.2,4.3],[5.5,5.3],[4.5,6.3],[3.3,7.4],[1.8,8.4]],
  [[-3.1,6],[-3.2,5.9],[-2.7,5],[-2.4,4],[-2.2,2.8],[-0.4,2.1],[-0.1,2.1],[-0,2.2],[-0.3,3.3],[-0.7,4.5],[-1.6,5.1]],
  [[-7,3.6],[-7.1,3.5],[-6.6,2.7],[-6.2,1.8],[-6.1,0.7],[-5.5,0.5],[-4.2,0.3],[-4.1,0.4],[-4.3,1.3],[-4.7,2.4],[-5.5,2.9]],
];
const LOGO_Y = 183.5;

// ---- the lights ---------------------------------------------------------------
// The LEDs as seen by eye one at a time on a real one, facing the logo:
// where each sits round the light pipe, as its distance round the outline.
// The right one sits over the side USB port, not mid-side; the fifth is the logo.
const SIDE_PORT = 20.8;
export const STAND_LEDS = Object.freeze([
  {name: 'back', s: 0}, {name: 'back-right', s: STRAIGHT / 2 + ARC / 2},
  {name: 'right', s: STRAIGHT / 2 + ARC + STRAIGHT / 2 + SIDE_PORT}, {name: 'front-right', s: STRAIGHT * 1.5 + ARC * 1.5},
  {name: 'logo', s: null}, {name: 'front', s: STRAIGHT * 2 + ARC * 2}, {name: 'front-left', s: STRAIGHT * 2.5 + ARC * 2.5},
  {name: 'left', s: STRAIGHT * 3 + ARC * 3}, {name: 'back-left', s: STRAIGHT * 3.5 + ARC * 3.5},
]);
const LOGO = STAND_LEDS.findIndex(led => led.s === null);
// Light pipe brightness: the fans' display knee, then this gain, so a full
// white peaks just past the glow threshold; the desk takes a little of it.
const TEXELS = 128, PIPE_GAIN = 4, LOGO_GAIN = 4, DESK_GAIN = .5;
const LINEAR = Float32Array.from({length: 256}, (_, i) => {const c = i / 255; return c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4;});
const encode = v => Math.round(255 * Math.min(1, Math.max(0, v <= .0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - .055)));
// Each texel round the pipe blends its two neighbouring LEDs in linear light,
// brightest at an LED and softer between, as one diffuser.
const PLAN = (() => {
  const ring = STAND_LEDS.map((led, i) => ({i, s: led.s})).filter(led => led.s !== null).sort((a, b) => a.s - b.s);
  return Array.from({length: TEXELS}, (_, j) => {
    const s = (j + .5) / TEXELS * PERIMETER;
    let k = ring.length - 1;
    ring.forEach((led, i) => {if (led.s <= s) k = i;});
    const a = ring[k], b = ring[(k + 1) % ring.length], span = ((b.s - a.s) % PERIMETER + PERIMETER) % PERIMETER || PERIMETER;
    const f = ((s - a.s) % PERIMETER + PERIMETER) % PERIMETER / span;
    return {a: a.i, b: b.i, w: f * f * (3 - 2 * f), spot: .82 + .18 * Math.cos(f * Math.PI * 2)};
  });
})();
function fillStandLight(data, colors) {
  data.fill(0);
  for (let j = 0; j < TEXELS; j++) data[j * 4 + 3] = 255;
  if (!colors) return;
  for (let j = 0; j < PLAN.length; j++) {
    const {a, b, w, spot} = PLAN[j], ca = colors[a], cb = colors[b];
    const t0 = (LINEAR[ca[0]] * (1 - w) + LINEAR[cb[0]] * w) * spot, t1 = (LINEAR[ca[1]] * (1 - w) + LINEAR[cb[1]] * w) * spot,
      t2 = (LINEAR[ca[2]] * (1 - w) + LINEAR[cb[2]] * w) * spot, scale = kneeScale(Math.max(t0, t1, t2));
    data[j * 4] = encode(t0 * scale); data[j * 4 + 1] = encode(t1 * scale); data[j * 4 + 2] = encode(t2 * scale);
  }
}

// ---- the ports and the plug ----------------------------------------------------
// A flat part on a face: `n` its outward normal, `up` its up direction.
function onFace(T, geometry, center, n, up) {
  const N = new T.Vector3(...n), V = new T.Vector3(...up), U = new T.Vector3().crossVectors(V, N);
  return geometry.applyMatrix4(new T.Matrix4().makeBasis(U, V, N).setPosition(...center));
}
const rounded = (T, w, h, r) => {
  const s = new T.Shape(), x = -w / 2, y = -h / 2;
  s.moveTo(x + r, y); s.lineTo(x + w - r, y); s.absarc(x + w - r, y + r, r, -Math.PI / 2, 0, false); s.lineTo(x + w, y + h - r);
  s.absarc(x + w - r, y + h - r, r, 0, Math.PI / 2, false); s.lineTo(x + r, y + h); s.absarc(x + r, y + h - r, r, Math.PI / 2, Math.PI, false);
  s.lineTo(x, y + r); s.absarc(x + r, y + r, r, Math.PI, Math.PI * 1.5, false);
  return s;
};
// A USB 3.1 Type-A socket: the steel shell's lip (12.9 × 5.6 mm), the
// opening, the blue tongue along its top (`up` points across the tongue).
function usbA(T, put, m, center, n, up) {
  const frame = rounded(T, 12.9, 5.6, .7); frame.holes.push(rounded(T, 12.3, 5.1, .5));
  put(m.steel, onFace(T, new T.ShapeGeometry(frame, 4), center, n, up));
  put(m.hole, onFace(T, new T.ShapeGeometry(rounded(T, 12.3, 5.1, .5), 4), center, n, up));
  const tongue = new T.ShapeGeometry(rounded(T, 11, 1.9, .2), 2); tongue.translate(0, 1, .05);
  put(m.blue, onFace(T, tongue, center, n, up));
}
// The USB 3 Micro-B plug in the back, drawn along +Z out of the socket: the
// steel shell's lip, the moulded body and the boot. The cable leaves the boot
// MICRO_REACH millimeters behind the base.
const MICRO_Y = 8.6, MICRO_REACH = 22;
function microBPlug(T, body, steel) {
  const plug = new T.Group(); plug.name = 'USB Micro-B plug';
  const shell = new T.ExtrudeGeometry(rounded(T, 12.6, 2.2, .5), {depth: 1.2, bevelEnabled: false}); shell.translate(0, 0, -.6);
  const block = new T.ExtrudeGeometry(rounded(T, 15.2, 6.4, 2), {depth: 13, bevelEnabled: true, bevelSize: .6, bevelThickness: .6, bevelSegments: 2, curveSegments: 6});
  block.translate(0, 0, 1.2);
  const boot = new T.CylinderGeometry(2.6, 2.2, 7.4, 16); boot.rotateX(Math.PI / 2); boot.translate(0, 0, 14.8 + 3.7);
  plug.add(new T.Mesh(shell, steel), new T.Mesh(block, body), new T.Mesh(boot, body));
  plug.traverse(o => {if (o.isMesh) o.castShadow = o.receiveShadow = true;});
  return plug;
}

export function createCaseStand(T) {
  const root = new T.Group(); root.name = 'Corsair ST100 RGB';
  root.userData = {units: 'mm', dimensions: STAND_DIMENSIONS, accuracy: 'Traced from Corsair\'s photos and reviews\' close-ups; its place on the desk is an estimate'};
  root.position.fromArray(STAND_POSE.position); root.rotation.y = STAND_POSE.rotationY * Math.PI / 180;
  const material = (name, options) => {const m = new T.MeshStandardMaterial(options); m.name = name; return m;};
  const decal = (name, options, units) => material(name, {...options, polygonOffset: true, polygonOffsetFactor: units, polygonOffsetUnits: units});
  const m = {
    body: material('Satin black plastic', {color: 0x111215, roughness: .55, metalness: 0}),
    edge: material('Polished edge', {color: 0x2b2d31, roughness: .2, metalness: .35}),
    rubber: material('Rubber foot', {color: 0x09090a, roughness: .95, metalness: 0}),
    aluminium: material('Dark anodised aluminium', {color: 0x1d1e21, roughness: .62, metalness: .45}),
    hole: decal('Opening', {color: 0x030304, roughness: 1, metalness: 0}, -2),
    steel: decal('Steel', {color: 0x9aa2a8, roughness: .35, metalness: .85}, -3),
    blue: decal('USB 3 blue', {color: 0x1e5bd0, roughness: .5, metalness: 0}, -4),
  };
  const seam = new T.MeshBasicMaterial({color: 0x040405, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4});
  // Its cable: black USB-C to USB Micro-B, black plugs.
  const cableMaterial = new T.MeshStandardMaterial({color: 0x111214, roughness: .7});
  const batches = new Map(), put = (mat, geometry) => {if (!batches.has(mat)) batches.set(mat, []); batches.get(mat).push({geometry});};

  // ---- the base and the J ----
  put(m.rubber, rings(T, FOOT)); put(m.rubber, cap(T, FOOT[0][0], 0, false));
  put(m.body, rings(T, BODY)); put(m.edge, rings(T, ROUND)); put(m.body, cap(T, ROUND.at(-1)[0], TOP, true));
  {
    const e = .5, geometry = new T.ExtrudeGeometry(jProfile(T, e), {depth: J.width - 2 * e, bevelEnabled: true, bevelSize: e, bevelThickness: e, bevelSegments: 2, curveSegments: 16});
    // Profile x is the stand's z, extruded across it from its right to its left.
    put(m.aluminium, geometry.applyMatrix4(new T.Matrix4().makeBasis(new T.Vector3(0, 0, 1), new T.Vector3(0, 1, 0), new T.Vector3(-1, 0, 0)).setPosition(J.width / 2 - e, 0, 0)));
    for (const part of tipPiece(T, e)) put(m.aluminium, part);
  }
  // The post's back cover meets the J 2.5 mm in from its back, up to 226 mm.
  const strip = (w, h, d, at) => {const g = new T.BoxGeometry(w, h, d); g.translate(...at); return g;};
  for (const x of [-1, 1]) {
    put(seam, strip(.06, 226 - J.bottom - 6, .35, [x * (J.width / 2 + .01), (226 + J.bottom + 6) / 2, J.back + 2.5]));
    put(seam, strip(.06, .35, 2.5, [x * (J.width / 2 + .01), 226, J.back + 1.25]));
  }
  put(seam, strip(J.width - 1, .35, .06, [0, 226, J.back - .01]));
  // Two black hex-socket button-head screws at the plate's front, 5 mm heads
  // with a 2 mm socket, each in a 6 mm counterbore.
  for (const x of [-14, 14]) {
    const bore = new T.RingGeometry(2.5, 3, 28); bore.rotateX(-Math.PI / 2); bore.translate(x, J.plate + .01, 52.5); put(m.hole, bore);
    const head = new T.CylinderGeometry(2.25, 2.5, .3, 28); head.translate(x, J.plate + .14, 52.5); put(m.edge, head);
    const socket = new T.CircleGeometry(1.15, 6); socket.rotateX(-Math.PI / 2); socket.translate(x, J.plate + .3, 52.5); put(m.hole, socket);
  }
  // The ports: USB 3.1 on the plate in front of the post and on the right
  // side over the right LED, the headset jack in front of it.
  usbA(T, put, m, [0, J.plate + .02, -20], [0, 1, 0], [0, 0, 1]);
  usbA(T, put, m, [HALF + .02, 11.1, SIDE_PORT], [1, 0, 0], [0, 1, 0]);
  {
    const ring = new T.RingGeometry(1.75, 2.9, 24); put(m.edge, onFace(T, ring, [HALF + .03, 9.6, 37.3], [1, 0, 0], [0, 1, 0]));
    put(m.hole, onFace(T, new T.CircleGeometry(1.75, 20), [HALF + .03, 9.6, 37.3], [1, 0, 0], [0, 1, 0]));
  }
  for (const [mat, parts] of batches) {
    const mesh = new T.Mesh(mergeGeometries(T, parts), mat);
    mesh.name = `ST100 · ${mat.name || 'Seams'}`; mesh.castShadow = mesh.receiveShadow = mat !== seam;
    root.add(mesh);
  }

  // ---- the lights: the pipe, the logo and the light on the desk ----
  const data = new Uint8Array(TEXELS * 4), texture = new T.DataTexture(data, TEXELS, 1, T.RGBAFormat, T.UnsignedByteType);
  Object.assign(texture, {colorSpace: T.SRGBColorSpace, magFilter: T.LinearFilter, minFilter: T.LinearFilter, wrapS: T.RepeatWrapping, needsUpdate: true});
  fillStandLight(data, null);
  const pipe = new T.Mesh(rings(T, PIPE), material('Light pipe', {color: 0x5d6064, roughness: .32, metalness: 0, emissive: 0xffffff, emissiveMap: texture, emissiveIntensity: PIPE_GAIN}));
  pipe.name = 'ST100 · Light pipe'; pipe.receiveShadow = true; root.add(pipe);
  const logoMaterial = material('Logo', {color: 0x3a3c42, roughness: .3, metalness: 0, emissive: 0x000000, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2});
  const logo = new T.Mesh(new T.ShapeGeometry(SAILS.map(points => new T.Shape(points.map(([x, y]) => new T.Vector2(x, y)))), 2), logoMaterial);
  logo.position.set(0, LOGO_Y, J.inner + .03); logo.name = 'ST100 · Logo LED'; root.add(logo);
  // A soft pool round the foot in the pipe's colours, fading over 3 cm.
  const fade = [1, .72, .4, .17, .05, 0], desk = rings(T, [[1, .3], [-2, .3], [-6, .3], [-12, .3], [-20, .3], [-32, .3]], {color: i => [fade[i], fade[i], fade[i]], out: true});
  const glow = new T.Mesh(desk, new T.MeshBasicMaterial({map: texture, vertexColors: true, color: new T.Color(DESK_GAIN, DESK_GAIN, DESK_GAIN), transparent: true, depthWrite: false, blending: T.AdditiveBlending}));
  glow.name = 'ST100 · Light on the desk'; glow.renderOrder = 1; glow.raycast = () => {}; root.add(glow);

  // The cable's plug in the back, always seated; setStandCable runs the cable on.
  root.add(seat(T, microBPlug(T, cableMaterial, m.steel), [0, MICRO_Y, -HALF], [0, 0, -1]));
  const cable = new T.Group(); cable.name = 'ST100 cable';
  return {root, cable, cableMaterial, steel: m.steel, light: {data, texture}, logo: logoMaterial, live: false};
}

// The nine colours on the pipe and the logo, by the light's id in the frame;
// anything but nine valid colours leaves it unlit. Returns whether it is live.
export function paintCaseStand(T, view, source) {
  const rgb = c => Array.isArray(c) && c.length === 3 && c.every(v => Number.isInteger(v) && v >= 0 && v <= 255);
  const live = source?.status === 'ok' && Array.isArray(source.colors) && source.colors.length === STAND_LEDS.length && source.colors.every(rgb);
  fillStandLight(view.light.data, live ? source.colors : null);
  view.light.texture.needsUpdate = true;
  const c = live ? source.colors[LOGO].map(v => LINEAR[v]) : [0, 0, 0], scale = kneeScale(Math.max(...c)) * LOGO_GAIN;
  view.logo.emissive.setRGB(c[0] * scale, c[1] * scale, c[2] * scale);
  view.live = live;
  return live;
}

// Where each of its nine lights shows, for its entry in the lights' layout (`device`):
// a list for each, in its own order, of its spots. The eight round the base each at its
// own place round the light pipe, halfway up the pipe's face ({of: the stand's root, at:
// a point in its frame}); the logo at the middle of its drawing ({of: the logo}). None
// when the layout does not say nine. Only read.
export function standLightSpots(view, device) {
  if (device?.led_count !== STAND_LEDS.length) return null;
  const pipe = outline(PIPE[0][0]), y = (PIPE[0][1] + PIPE[1][1]) / 2, logo = [];
  view.root.traverse(object => {if (object.isMesh && object.material === view.logo) logo.push({of: object});});
  return STAND_LEDS.map(led => {
    if (led.s === null) return logo;
    const [x, z] = pointAlong(pipe, led.s);
    return [{of: view.root, at: [x, y, z]}];
  });
}

// The cable from the Micro-B plug to a USB-C plug in `socket` (its opening's
// centre and outward direction, case millimeters), or with no known socket
// along the desk and under the case. Rebuilt only when the socket changes.
// The cord is 1 ft (305 mm) end to end; between the plugs' boots it
// lies in a curve of that length, slack on the desk toward the glass side.
const CABLE = 2, CORD = 305 - 28.3 - MICRO_REACH, REACH = 28.3;
export function setStandCable(T, view, socket) {
  const key = socket ? JSON.stringify([socket.position, socket.outward]) : 'floor';
  if (view.cable.userData.key === key) return;
  view.cable.userData.key = key;
  for (const child of [...view.cable.children]) {child.traverse(o => {if (o.isMesh) o.geometry.dispose();}); view.cable.remove(child);}
  view.root.updateMatrixWorld(true);
  const local = p => view.root.localToWorld(new T.Vector3(...p));
  // Out of the plug's boot, down onto the desk and round behind the base's
  // left back corner, clear of it.
  const start = local([0, MICRO_Y, -HALF - MICRO_REACH]), lead = local([0, 4.5, -HALF - MICRO_REACH - 9]), corner = local([-45, CABLE, -HALF - 26]);
  // The cable lies on the desk, never through it.
  const path = points => new T.CatmullRomCurve3(new T.CatmullRomCurve3(points, false, 'centripetal').getPoints(160).map(p => p.setY(Math.max(CABLE + .15, p.y))));
  let curve;
  if (!socket) {
    curve = path([start, lead, corner, local([-110, CABLE, -HALF - 28]), local([-210, CABLE, -HALF - 24]), local([-320, CABLE, -HALF - 20])]);
  } else {
    view.cable.add(seat(T, usbCPlug(T, view.cableMaterial, view.steel), socket.position, socket.outward));
    // From the socket's plug down to the desk and across to that corner; the
    // slack drops and bows out toward the glass side until the cord is its length.
    const out = new T.Vector3(...socket.outward).normalize(), tail = new T.Vector3(...socket.position).addScaledVector(out, REACH);
    const toward = corner.clone().sub(tail), side = new T.Vector3(-toward.z, 0, toward.x).normalize();
    if (side.z < 0) side.negate();
    const shape = k => path([tail, tail.clone().addScaledVector(out, 12), ...[.35, .7].map(f => tail.clone().lerp(corner, f).add(new T.Vector3(0, -k, 0)).addScaledVector(side, .45 * k)), corner, lead, start]);
    let lo = 0, hi = 160;
    for (let i = 0; i < 18; i++) {const k = (lo + hi) / 2; if (shape(k).getLength() < CORD) lo = k; else hi = k;}
    curve = shape(lo);
  }
  const tube = new T.Mesh(new T.TubeGeometry(curve, 160, CABLE, 10), view.cableMaterial);
  tube.name = 'Cable'; tube.castShadow = tube.receiveShadow = true; view.cable.add(tube);
}
