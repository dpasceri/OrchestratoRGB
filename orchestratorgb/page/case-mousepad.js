/**
 * A Corsair MM700 RGB Extended 3XL mouse pad (its LED controller is
 * 1b1c:1bc9, the Extended 3XL's id) flat on the desk, with the
 * NIGHTSWORD on it. Units: case millimeters
 * (+X front, +Y up, +Z glass side), as case-model.js. The pad's own +X is its
 * right as the owner sits at it and its +Z its front edge, toward them.
 *
 * Sources: Corsair's CH-9417080-WW gallery: 1,220 × 610 mm, 4 mm thick. The
 * outline (31 mm corners), the hub box's footprint (61 × 37 mm, 75 mm from the
 * right end) and the printed sails at the front-right corner are measured on
 * the straight-down product photos at 0.838 px/mm; how far the box reaches
 * over the back edge, its height (17.5 mm over the cloth), two tiers, rounded
 * cap, ports (USB-A on its front and right faces, USB-C and the push button on
 * its back) and the lit logo on top from the MM700 close-ups, with the camera
 * fitted to the pad's edges; the rim (an overlocked stitch over a translucent
 * light band round the side) from the rolled close-ups. Where it lies is the
 * build's (below).
 * Its three LEDs keep the order seen by eye on a real one: the long run of
 * the rim, the right end, the logo.
 * Pure geometry: no DOM, network or hardware access.
 */
import { mergeGeometries, roundedRectShape, pointAlong } from './case-model.js';
import { kneeScale } from './case-fans.js';
import { usbCPlug, seat } from './case-antenna.js';
import { SAILS } from './case-stand.js';
import { BUILD } from './case-build.js';

export const PAD_DIMENSIONS = Object.freeze({width: 1220, depth: 610, height: 4});
// Its RGB controller, behind the pad's own two-port USB hub.
export const PAD_USB = Object.freeze({vendor: '1b1c', product: '1bc9'});
const MOUSE_USB = Object.freeze({vendor: '1b1c', product: '1b5c'});
// Where it lies is this PC's own, said in its build (orchestratorgb/pc/build.py, `poses`):
// the pad's centre on the desk and its turn about the upright, its front edge
// toward the glass side with no turn. What lies on the pad or stands beside it
// (the mouse's height, the keyboard, the monitor, the other PC) is placed from
// this pose.
const [PAD_X, PAD_Z, PAD_TURN] = BUILD.poses.pad;
export const PAD_POSE = Object.freeze({position: [PAD_X, 0, PAD_Z], rotationY: PAD_TURN});
export const PAD_INFO = Object.freeze({
  model: 'Corsair MM700 RGB Extended 3XL',
  kind: 'Mouse pad · Corsair',
  about: 'An extended RGB cloth mouse pad, 1,220 × 610 mm, lit round its edge, with a two-port USB hub in the box at its back corner. The mouse plugs into it.',
});
export const PAD_LEDS = Object.freeze(['edge', 'right-end', 'logo']);

// The port of the pad's own hub the mouse is plugged into, from the stream's
// `usb` reading (it shares the controller's root port and every hub port but
// the last), or null when it is not in the pad's hub.
export function mousePadPort(reading) {
  const devices = Array.isArray(reading?.devices) ? reading.devices : [];
  const find = ({vendor, product}) => devices.find(d => d?.vendor === vendor && d?.product === product);
  const pad = find(PAD_USB), mouse = find(MOUSE_USB);
  if (!pad || !mouse || typeof pad.location !== 'string' || pad.location !== mouse.location) return null;
  const a = pad.hubs, b = mouse.hubs;
  if (!Array.isArray(a) || !Array.isArray(b) || !a.length || a.length !== b.length || !b.every(Number.isInteger)) return null;
  return a.slice(0, -1).every((port, i) => port === b[i]) && a.at(-1) !== b.at(-1) ? b.at(-1) : null;
}
// Which of the box's two USB-A sockets each port of the pad's hub is (port 1
// is the pad's own LED controller): port 3 is the socket in the box's right
// side, seen with a mouse in it on a real one; port 2, by elimination, is the
// one in its front face.
export const PAD_HUB_PORTS = Object.freeze({2: 'front', 3: 'side'});

// Its card's status, from the stream's `usb` reading and the socket it was
// placed in: whether the PC sees it, and where.
export function padStatus(reading, socket) {
  if (!Array.isArray(reading?.devices)) return {state: 'unknown', text: 'Checking', where: 'Waiting for the PC\'s USB report'};
  if (!reading.devices.some(d => d?.vendor === PAD_USB.vendor && d?.product === PAD_USB.product))
    return {state: 'missing', text: 'Not plugged in', where: 'The PC does not see it on USB'};
  return {state: 'connected', text: 'Connected', where: socket ? `In ${socket.name}` : 'In a USB port not mapped yet'};
}

// ---- the outline -----------------------------------------------------------------
// A 1,220 × 610 mm rounded rectangle with 31 mm corners, its hub box centred
// 75 mm in from the right end on the back edge.
const HX = 610, HZ = 305, R = 31, HUB_X = HX - 75;
const ARC = Math.PI / 2 * R, SIDE_X = 2 * (HX - R), SIDE_Z = 2 * (HZ - R);
export const PAD_PERIMETER = 2 * (SIDE_X + SIDE_Z) + 4 * ARC;
// The rim's light, as seen by eye on a real one, by `t`: millimeters round
// the rim from the hub box the long way, along the back edge to the left,
// round the left end and along the front. The front-right corner is at
// FRONT_RIGHT; from there the right end runs back up to the box.
export const FRONT_RIGHT = (HX - R) + HUB_X + ARC + SIDE_Z + ARC + SIDE_X + ARC / 2;

// Pad millimeters to case millimeters, and back; `onPad` says whether a point
// on the desk lies under the pad (grown by `margin`).
const TURN = PAD_POSE.rotationY * Math.PI / 180, COS = Math.cos(TURN), SIN = Math.sin(TURN);
export function padToCase([x, y, z]) {
  const [X, Y, Z] = PAD_POSE.position;
  return [X + x * COS + z * SIN, Y + y, Z - x * SIN + z * COS];
}
export function caseToPad([x, y, z]) {
  const [X, Y, Z] = PAD_POSE.position, dx = x - X, dz = z - Z;
  return [dx * COS - dz * SIN, y - Y, dx * SIN + dz * COS];
}
export function onPad(x, z, margin = 0) {
  const [px, , pz] = caseToPad([x, 0, z]), qx = Math.abs(px) - (HX - R), qz = Math.abs(pz) - (HZ - R);
  return Math.hypot(Math.max(qx, 0), Math.max(qz, 0)) + Math.min(Math.max(qx, qz), 0) <= R + margin;
}

// The outline `inset` inward (outward when negative) from the hub box's
// middle, along the back edge to the right, down the right end, across the
// front and up the left end; `s` is the distance along the full-size outline
// (the other way round from `t`: s = PERIMETER - t).
function outline(inset) {
  const hx = HX - inset, hz = HZ - inset, r = Math.max(.5, R - inset), cx = hx - r, cz = hz - r, points = [];
  const legs = [[[HUB_X, -hz], [cx, -hz], HX - R - HUB_X], [[cx, -cz], -Math.PI / 2], [[hx, -cz], [hx, cz], SIDE_Z], [[cx, cz], 0],
    [[cx, hz], [-cx, hz], SIDE_X], [[-cx, cz], Math.PI / 2], [[-hx, cz], [-hx, -cz], SIDE_Z], [[-cx, -cz], Math.PI], [[-cx, -hz], [HUB_X, -hz], HX - R + HUB_X]];
  let s = 0;
  for (const leg of legs) {
    if (leg.length === 3) {
      // A straight needs no inner points: the light along it is sampled per pixel.
      const [a, , length] = leg; points.push([a[0], a[1], s]); s += length;
    } else {
      const [[x0, z0], a0] = leg;
      for (let i = 0; i < 12; i++) {const a = a0 + i / 12 * Math.PI / 2; points.push([x0 + r * Math.cos(a), z0 + r * Math.sin(a), s + ARC * i / 12]);}
      s += ARC;
    }
  }
  points.push([HUB_X, -hz, s]);
  return points;
}
// An indexed surface from rings of the outline, rows running up or inward
// (or, `out`, outward on the desk), u the distance round it; `stitch` adds a
// second set of coordinates for the thread's pattern; `color` shades a row.
function rings(T, edges, {color, out = false, stitch = 0} = {}) {
  const rows = edges.map(([inset, y]) => outline(inset).map(([x, z, s]) => [x, y, z, s])), m = rows[0].length;
  const positions = [], uv = [], uv1 = [], colors = [], index = [];
  rows.forEach((row, i) => row.forEach(([x, y, z, s]) => {
    positions.push(x, y, z); uv.push(s / PAD_PERIMETER, i / (rows.length - 1));
    if (stitch) uv1.push(s / stitch, i / (rows.length - 1));
    if (color) colors.push(...color(i));
  }));
  for (let i = 0; i < rows.length - 1; i++) for (let j = 0; j < m - 1; j++) {
    const a = i * m + j, b = a + m;
    index.push(...(out ? [a, b + 1, b, a, a + 1, b + 1] : [a, b, b + 1, a, b + 1, a + 1]));
  }
  const geometry = new T.BufferGeometry();
  geometry.setAttribute('position', new T.Float32BufferAttribute(positions, 3));
  geometry.setAttribute('uv', new T.Float32BufferAttribute(uv, 2));
  if (stitch) geometry.setAttribute('uv1', new T.Float32BufferAttribute(uv1, 2));
  if (color) geometry.setAttribute('color', new T.Float32BufferAttribute(colors, 3));
  geometry.setIndex(index); geometry.computeVertexNormals();
  return geometry;
}
// The flat cloth, as a fan from the middle.
function cap(T, inset, y) {
  const ring = outline(inset), positions = [0, y, 0], index = [];
  ring.forEach(([x, z]) => positions.push(x, y, z));
  for (let j = 1; j < ring.length; j++) index.push(0, j + 1, j);
  const geometry = new T.BufferGeometry();
  geometry.setAttribute('position', new T.Float32BufferAttribute(positions, 3)); geometry.setIndex(index);
  geometry.computeVertexNormals();
  return geometry;
}
// The rim from the desk up, [inset, height]: the rubber base, the light band
// round the side, bulging a little, and the overlocked stitch over the top
// edge onto the cloth, 5.5 mm wide, a hair proud of it. The light shows
// through the stitch's outer loops, over the band, and hardly inside them.
const BASE = [[.45, 0], [.3, .6]];
const BAND = [[.3, .6], [0, 1.3], [0, 3], [.3, 3.6]];
const STITCH_OUT = [[.3, 3.6], [1.1, 4.05], [2.4, 4.05]], STITCH_IN = [[2.4, 4.05], [5.5, 4.05]], CLOTH = 5.5, TOP = 4;
const STITCH_PITCH = 2.2;

// ---- the light -------------------------------------------------------------------
// The band's brightness: the fans' display knee, then this gain, so a full
// white peaks just past the glow threshold; the stitch passes some of it and
// the desk takes a little.
const TEXELS = 256, BAND_GAIN = 3, STITCH_GAIN = [.9, .08], LOGO_GAIN = 4, DESK_GAIN = .5, FADE = 450;
const LINEAR = Float32Array.from({length: 256}, (_, i) => {const c = i / 255; return c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4;});
const encode = v => Math.round(255 * Math.min(1, Math.max(0, v <= .0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - .055)));
const smooth = k => {k = Math.min(1, Math.max(0, k)); return k * k * (3 - 2 * k);};
// LED 0 carries the long run and fades out over the front edge's last 45 cm;
// LED 1 takes over there, brightest at the front-right corner and a little
// softer up the right end to the box. Equal colours give an even rim.
export function rimWeights(t) {
  t = (t % PAD_PERIMETER + PAD_PERIMETER) % PAD_PERIMETER;
  const handover = smooth((t - (FRONT_RIGHT - FADE)) / (FADE + 30));
  const up = t > FRONT_RIGHT ? (t - FRONT_RIGHT) / (PAD_PERIMETER - FRONT_RIGHT) : 0;
  return [1 - handover, handover * (1 - .4 * up)];
}
// The rim's colour at `t` as drawn (sRGB bytes, before the band's gain).
export function padRimColor(colors, t) {
  const [w0, w1] = rimWeights(t);
  return rimColor(colors, w0, w1);
}
// The rim's colour for the two LEDs' weights there.
function rimColor(colors, w0, w1) {
  const c0 = LINEAR[colors[0][0]] * w0 + LINEAR[colors[1][0]] * w1, c1 = LINEAR[colors[0][1]] * w0 + LINEAR[colors[1][1]] * w1,
    c2 = LINEAR[colors[0][2]] * w0 + LINEAR[colors[1][2]] * w1, scale = kneeScale(Math.max(c0, c1, c2));
  return [encode(c0 * scale), encode(c1 * scale), encode(c2 * scale)];
}
// Texel j covers s = (j + 1/2) / TEXELS of the outline, that is t = PERIMETER - s.
// Its place fixes its weights, and most of the rim has the same ones (the long
// run's LED alone): each pair of weights is worked out once a frame.
const RIM = (() => {
  const weights = [], of = new Int32Array(TEXELS), seen = new Map();
  for (let j = 0; j < TEXELS; j++) {
    const w = rimWeights(PAD_PERIMETER * (1 - (j + .5) / TEXELS)), key = `${w[0]},${w[1]}`;
    if (!seen.has(key)) {seen.set(key, weights.length); weights.push(w);}
    of[j] = seen.get(key);
  }
  return {weights, of};
})();
function fillPadLight(data, colors) {
  data.fill(0);
  const rim = colors ? RIM.weights.map(([w0, w1]) => rimColor(colors, w0, w1)) : null;
  for (let j = 0; j < TEXELS; j++) {
    data[j * 4 + 3] = 255;
    if (rim) data.set(rim[RIM.of[j]], j * 4);
  }
}

// ---- the hub box -------------------------------------------------------------------
// Its footprint's middle and size; it sits on the pad, 16 mm of it over the
// cloth and 21 mm out behind the back edge, a lower body round its ports
// under a cap with a rounded top edge.
const BOX = {x: HUB_X, z: -HZ - 2.5, width: 61, depth: 37, corner: 7, base: TOP, body: 12, cap: 5.5, round: 1.8, inset: .6};
const BOX_TOP = BOX.base + BOX.body + BOX.cap, PORT_Y = BOX.base + BOX.body / 2;
const FRONT_FACE = BOX.z + BOX.depth / 2 - BOX.inset, BACK_FACE = BOX.z - BOX.depth / 2 + BOX.inset, RIGHT_FACE = BOX.x + BOX.width / 2 - BOX.inset;
// Its two USB-A ports: one in the front face, a little left of the middle,
// one in the right face (PAD_HUB_PORTS says which hub port is which).
const FRONT_PORT = [BOX.x - 4, PORT_Y, FRONT_FACE], SIDE_PORT = [RIGHT_FACE, PORT_Y, BOX.z + 1];
const USBC = [BOX.x, PORT_Y + .4, BACK_FACE], BUTTON = [BOX.x - 21, PORT_Y + .4, BACK_FACE];

// A flat part on a face: `n` its outward normal, `up` its up direction.
function onFace(T, geometry, center, n, up) {
  const N = new T.Vector3(...n), V = new T.Vector3(...up), U = new T.Vector3().crossVectors(V, N);
  return geometry.applyMatrix4(new T.Matrix4().makeBasis(U, V, N).setPosition(...center));
}
const roundedRect = (T, w, h, r) => roundedRectShape(T, new T.Shape(), 0, 0, w, h, r);
// A USB 2.0 Type-A socket lying flat: the shell's lip, the opening, the dark tongue.
function usbA(T, put, m, center, n) {
  const frame = roundedRect(T, 14.2, 6.6, .9); frame.holes.push(roundedRect(T, 12.4, 5, .5));
  put(m.steel, onFace(T, new T.ShapeGeometry(frame, 4), center, n, [0, 1, 0]));
  put(m.hole, onFace(T, new T.ShapeGeometry(roundedRect(T, 12.4, 5, .5), 4), center, n, [0, 1, 0]));
  const tongue = new T.ShapeGeometry(roundedRect(T, 10.8, 1.8, .2), 2); tongue.translate(0, 1.05, .05);
  put(m.tongue, onFace(T, tongue, center, n, [0, 1, 0]));
}
// The overlocked thread: loops across the band at its pitch, darker between.
function stitchTexture(T) {
  const w = 32, h = 8, data = new Uint8Array(w * h * 4);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const u = (x + .5) / w + (y + .5) / h * .35, loop = .5 + .5 * Math.cos(u * Math.PI * 2), v = Math.round(24 + 40 * loop ** 3);
    data.set([v, v, v + 3, 255], (y * w + x) * 4);
  }
  const texture = new T.DataTexture(data, w, h, T.RGBAFormat);
  Object.assign(texture, {colorSpace: T.SRGBColorSpace, wrapS: T.RepeatWrapping, wrapT: T.ClampToEdgeWrapping, magFilter: T.LinearFilter,
    minFilter: T.LinearMipmapLinearFilter, generateMipmaps: true, channel: 1, anisotropy: 4, needsUpdate: true});
  return texture;
}

export function createCaseMousepad(T) {
  const root = new T.Group(); root.name = 'Corsair MM700 RGB Extended 3XL';
  root.userData = {units: 'mm', dimensions: PAD_DIMENSIONS, accuracy: 'Traced from Corsair\'s photos; placed where this PC\'s build puts it'};
  root.position.fromArray(PAD_POSE.position); root.rotation.y = TURN;
  const material = (name, options) => {const m = new T.MeshStandardMaterial(options); m.name = name; return m;};
  const decal = (name, options, units) => material(name, {...options, polygonOffset: true, polygonOffsetFactor: units, polygonOffsetUnits: units});
  const data = new Uint8Array(TEXELS * 4), texture = new T.DataTexture(data, TEXELS, 1, T.RGBAFormat, T.UnsignedByteType);
  Object.assign(texture, {colorSpace: T.SRGBColorSpace, magFilter: T.LinearFilter, minFilter: T.LinearFilter, wrapS: T.RepeatWrapping, needsUpdate: true});
  fillPadLight(data, null);
  const thread = stitchTexture(T);
  const m = {
    cloth: material('Black cloth', {color: 0x0d0e0f, roughness: 1, metalness: 0, envMapIntensity: .6}),
    rubber: material('Rubber base', {color: 0x0a0a0b, roughness: .95, metalness: 0}),
    band: material('Light band', {color: 0x16171a, roughness: .6, metalness: 0, emissive: 0xffffff, emissiveMap: texture, emissiveIntensity: BAND_GAIN}),
    ...Object.fromEntries(['stitchOut', 'stitchIn'].map((key, i) => [key, material(i ? 'Stitch' : 'Stitch over the band',
      {color: 0xffffff, map: thread, roughness: .85, metalness: 0, emissive: 0xffffff, emissiveMap: texture, emissiveIntensity: STITCH_GAIN[i]})])),
    print: decal('Printed sails', {color: 0xc9cbcd, roughness: .8, metalness: 0}, -2),
    body: material('Satin black plastic', {color: 0x0f1012, roughness: .6, metalness: 0}),
    cap: material('Hub cap', {color: 0x1a1b1e, roughness: .42, metalness: 0}),
    hole: decal('Opening', {color: 0x030304, roughness: 1, metalness: 0}, -2),
    steel: decal('Steel', {color: 0x9aa2a8, roughness: .35, metalness: .85}, -3),
    tongue: decal('Tongue', {color: 0x1c1d20, roughness: .6, metalness: 0}, -4),
  };
  const batches = new Map(), put = (mat, geometry) => {if (!batches.has(mat)) batches.set(mat, []); batches.get(mat).push({geometry});};

  // ---- the pad ----
  put(m.rubber, rings(T, BASE)); put(m.band, rings(T, BAND)); put(m.stitchOut, rings(T, STITCH_OUT, {stitch: STITCH_PITCH})); put(m.stitchIn, rings(T, STITCH_IN, {stitch: STITCH_PITCH}));
  put(m.cloth, cap(T, CLOTH, TOP));
  // The white sails printed at the front-right corner, upright to the owner: 31 mm wide.
  const sails = (width, y, x, z) => {
    const k = width / 19, g = new T.ShapeGeometry(SAILS.map(points => new T.Shape(points.map(([u, v]) => new T.Vector2(u * k, v * k)))), 2);
    g.rotateX(-Math.PI / 2); g.translate(x, y, z); return g;
  };
  put(m.print, sails(31, TOP + .02, HX - 37, HZ - 32));

  // ---- the hub box ----
  {
    const {width, depth, corner, round, inset} = BOX;
    const body = new T.ExtrudeGeometry(roundedRect(T, width - 2 * inset, depth - 2 * inset, corner - inset), {depth: BOX.body, bevelEnabled: false, curveSegments: 6});
    body.rotateX(-Math.PI / 2); body.translate(BOX.x, BOX.base, BOX.z); put(m.body, body);
    const top = new T.ExtrudeGeometry(roundedRect(T, width - 2 * round, depth - 2 * round, corner - round),
      {depth: BOX.cap - 2 * round, bevelEnabled: true, bevelSize: round, bevelThickness: round, bevelSegments: 3, curveSegments: 6});
    top.rotateX(-Math.PI / 2); top.translate(BOX.x, BOX.base + BOX.body + round, BOX.z); put(m.cap, top);
    usbA(T, put, m, [FRONT_PORT[0], FRONT_PORT[1], FRONT_PORT[2] + .02], [0, 0, 1]);
    usbA(T, put, m, [SIDE_PORT[0] + .02, SIDE_PORT[1], SIDE_PORT[2]], [1, 0, 0]);
    // The back: the USB-C socket (its plug always in it) and the round button.
    const slot = roundedRect(T, 10.4, 4.4, 2.2); slot.holes.push(roundedRect(T, 8.9, 3.2, 1.6));
    put(m.steel, onFace(T, new T.ShapeGeometry(slot, 4), [USBC[0], USBC[1], USBC[2] - .02], [0, 0, -1], [0, 1, 0]));
    const button = new T.CylinderGeometry(2.6, 2.6, 1.2, 20); button.rotateX(Math.PI / 2); button.translate(BUTTON[0], BUTTON[1], BUTTON[2] - .6); put(m.body, button);
    put(m.hole, onFace(T, new T.RingGeometry(2.6, 3.2, 20), [BUTTON[0], BUTTON[1], BUTTON[2] - .02], [0, 0, -1], [0, 1, 0]));
  }
  for (const [mat, parts] of batches) {
    const mesh = new T.Mesh(mergeGeometries(T, parts), mat);
    mesh.name = `MM700 · ${mat.name}`; mesh.receiveShadow = true;
    mesh.castShadow = mat === m.body || mat === m.cap;
    root.add(mesh);
  }

  // ---- the lit logo on the box and the light on the desk ----
  const logo = material('Hub logo', {color: 0x1d1e21, roughness: .45, metalness: 0, emissive: 0x000000, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2});
  const logoMesh = new T.Mesh(sails(14, BOX_TOP + .02, BOX.x, BOX.z), logo); logoMesh.name = 'MM700 · Logo LED'; root.add(logoMesh);
  // A soft band round the pad in the rim's colours, fading over 4 cm.
  const fade = [1, .72, .4, .17, .05, 0], desk = rings(T, [[.45, .25], [-2, .25], [-6, .25], [-13, .25], [-24, .25], [-40, .25]], {color: i => [fade[i], fade[i], fade[i]], out: true});
  const glow = new T.Mesh(desk, new T.MeshBasicMaterial({map: texture, vertexColors: true, color: new T.Color(DESK_GAIN, DESK_GAIN, DESK_GAIN), transparent: true, depthWrite: false, blending: T.AdditiveBlending}));
  glow.name = 'MM700 · Light on the desk'; glow.renderOrder = 1; glow.raycast = () => {}; root.add(glow);

  // The USB-C cable's plug in the back of the box, always seated; setPadCable runs it on.
  const cableMaterial = new T.MeshStandardMaterial({color: 0x111214, roughness: .7});
  root.add(seat(T, usbCPlug(T, cableMaterial, m.steel), USBC, [0, 0, -1]));
  const cable = new T.Group(); cable.name = 'MM700 cable';
  // The sockets the mouse's cable plugs into when it is in the pad's hub, by
  // PAD_HUB_PORTS. Their long side lies level (`level`), unlike the I/O
  // shield's upright sockets; `lead` is how far the cable runs straight out
  // before it turns: the side socket is 4 mm in from the pad's right end.
  const sockets = {
    front: {position: padToCase(FRONT_PORT), outward: [SIN, 0, COS], kind: 'usb-a', level: true, lead: 16,
      name: 'the front USB port of the mouse pad\'s hub'},
    side: {position: padToCase(SIDE_PORT), outward: [COS, 0, -SIN], kind: 'usb-a', level: true, lead: 0,
      name: 'the side USB port of the mouse pad\'s hub'}};
  return {root, cable, cableMaterial, steel: m.steel, light: {data, texture}, logo, live: false, sockets};
}

// The three colours on the rim and the logo, by the light's id in the frame;
// anything but three valid colours leaves it unlit. Returns whether it is live.
export function paintCaseMousepad(T, view, source) {
  const rgb = c => Array.isArray(c) && c.length === 3 && c.every(v => Number.isInteger(v) && v >= 0 && v <= 255);
  const live = source?.status === 'ok' && Array.isArray(source.colors) && source.colors.length === PAD_LEDS.length && source.colors.every(rgb);
  fillPadLight(view.light.data, live ? source.colors : null);
  view.light.texture.needsUpdate = true;
  const c = live ? source.colors[2].map(v => LINEAR[v]) : [0, 0, 0], scale = kneeScale(Math.max(...c)) * LOGO_GAIN;
  view.logo.emissive.setRGB(c[0] * scale, c[1] * scale, c[2] * scale);
  view.live = live;
  return live;
}

// Where each of its three lights shows, for its entry in the lights' layout (`device`):
// a list for each, in its own order, of its spots. The rim's two light a stretch of it
// each, so each has a spot every RIM_STEP millimetres round the rim where it is the
// brighter of the two (rimWeights), halfway up the light band's face ({of: the pad's
// root, at: a point in its frame}); the logo on the box at the middle of its drawing
// ({of: the logo}). None when the layout does not say three. Only read.
export const RIM_STEP = 100;
export function padLightSpots(view, device) {
  if (device?.led_count !== PAD_LEDS.length) return null;
  const band = outline(BAND[1][0]), y = (BAND[1][1] + BAND[2][1]) / 2, rim = [[], []], logo = [], n = Math.round(PAD_PERIMETER / RIM_STEP);
  for (let j = 0; j < n; j++) {
    const t = (j + .5) * PAD_PERIMETER / n, [w0, w1] = rimWeights(t), [x, z] = pointAlong(band, PAD_PERIMETER - t);
    rim[w0 >= w1 ? 0 : 1].push({of: view.root, at: [x, y, z]});
  }
  view.root.traverse(object => {if (object.isMesh && object.material === view.logo) logo.push({of: object});});
  return [...rim, logo];
}

// The pad's USB-C cable from the box's back to a plug in `socket` (its
// opening's centre and outward direction, case millimeters), or with no known
// socket round the pad's back-right corner, along the desk beside its right
// end and under the case. Rebuilt only when the socket changes.
const CABLE = 1.9, REACH = 28.3;
export function setPadCable(T, view, socket) {
  const key = socket ? JSON.stringify([socket.position, socket.outward]) : 'floor';
  if (view.cable.userData.key === key) return;
  view.cable.userData.key = key;
  for (const child of [...view.cable.children]) {child.traverse(o => {if (o.isMesh) o.geometry.dispose();}); view.cable.remove(child);}
  const at = p => new T.Vector3(...padToCase(p)), V = (...p) => new T.Vector3(...p);
  const start = at([USBC[0], USBC[1], USBC[2] - REACH]), lead = at([USBC[0], 4.5, USBC[2] - REACH - 12]);
  // Out of the plug, down behind the box, round the back-right corner and
  // along the desk a few centimetres off the right end, toward the case.
  const desk = [at([USBC[0] + 45, CABLE, USBC[2] - REACH - 30]), at([HX + 40, CABLE, -HZ - 30]), at([HX + 50, CABLE, -150]), V(-330, CABLE, 100)];
  let points;
  if (!socket) points = [start, lead, ...desk, V(-200, CABLE, 50), V(-60, CABLE, 20)];
  else {
    view.cable.add(seat(T, usbCPlug(T, view.cableMaterial, view.steel), socket.position, socket.outward));
    const out = V(...socket.outward).normalize(), tail = V(...socket.position).addScaledVector(out, REACH);
    points = [start, lead, ...desk, tail.clone().addScaledVector(out, 40).setY(CABLE), tail.clone().addScaledVector(out, 12), tail];
  }
  // The cable lies on the desk, or over the pad where it crosses it, never through either.
  const path = new T.CatmullRomCurve3(new T.CatmullRomCurve3(points, false, 'centripetal').getPoints(200)
    .map(p => p.setY(Math.max((onPad(p.x, p.z, 1) ? TOP : 0) + CABLE + .15, p.y))));
  const tube = new T.Mesh(new T.TubeGeometry(path, 200, CABLE, 10), view.cableMaterial);
  tube.name = 'Cable'; tube.castShadow = tube.receiveShadow = true; view.cable.add(tube);
}
