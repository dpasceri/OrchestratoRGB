// Corsair iCUE LINK QX and LX fans for the FRAME 5000D view. Units: mm.
// Mounts follow the channel assignments of the twelve fans' stage in
// linkmap.py. The rows of 140s use nominal 140 mm footprints; the floor's
// LX-Rs use 120 mm.
// Drawn from Corsair's product photos: a satin black rounded frame, light
// loops at the bore on the lit faces (QX both faces, LX the reference face F,
// local +Z), a light bar along one side, a ring round the hub, frosted blades
// that pick up the loops' light as they pass, and motor struts on the face a
// fan's air leaves by: the QX's X cover and Corsair hub on the side row the
// glass shows, from a photograph of real ones, plain ones elsewhere. LED positions keep the engine's protocol order and the
// editor's angular datum; each loop shows only observed colours, blended
// between neighbouring LEDs the way the diffuser blends them, and an
// unavailable fan is dark. Reference geometry, not manufacturing CAD.
// At the end of the file: the QX120, RX120, LX120, LX120-R and LX140 each
// traced from Corsair's pictures (FAN_KINDS), and createFan, a fan from its
// kind alone. The two floor fans are drawn from the LX120-R's trace, the three
// front fans from the LX140's, their lights as this drawing has them.
import { ledAngle } from './fan-layout.js';
import { mergeGeometries, roundedRectShape } from './case-model.js';

export const MM_PER_LAYOUT_UNIT = 65;
export const CASE_LAYOUT_ORIGIN = [0, 260, 0];
export const CASE_MOUNTS = Object.freeze({
  // The rear mount's center measured from straight-on photographs of the case;
  // case-model.js cuts the grille round the same point (REAR_FAN_MOUNT).
  'fan-1': {position: [-261, 392, 45], size: 140, location: 'Rear exhaust'},
  'fan-2': {position: [131, 117, 100], size: 140, location: 'Lower intake · front'},
  // The floor pair are iCUE LINK LX120-R RGB (the reverse-blade LX), drawn
  // from that kind's own trace (FAN_KINDS.LXR120) when the stream calls them LX.
  'fan-3': {position: [0, 55.5, 0], size: 120, location: 'Floor · rear / PSU end', kind: 'LXR120'},
  'fan-4': {position: [-9, 117, 100], size: 140, location: 'Lower intake · middle'},
  'fan-5': {position: [120, 55.5, 0], size: 120, location: 'Floor · front', kind: 'LXR120'},
  'fan-6': {position: [-149, 117, 100], size: 140, location: 'Lower intake · rear'},
  // The side row faces the glass, so only it shows the QX's X-shaped strut
  // cover and Corsair hub; every other fan keeps the plain struts.
  'fan-13': {position: [156, 162, -58.5], size: 140, location: 'Side · bottom', xCover: true},
  // The front three are iCUE LINK LX140 RGB, drawn from that kind's trace
  // (FAN_KINDS.LX140) when the stream calls them LX, their lights as this
  // drawing has them.
  'fan-14': {position: [239.5, 442, 0], size: 140, location: 'Front · top', kind: 'LX140'},
  'fan-15': {position: [156, 442, -58.5], size: 140, location: 'Side · top', xCover: true},
  'fan-16': {position: [239.5, 302, 0], size: 140, location: 'Front · middle', kind: 'LX140'},
  'fan-17': {position: [239.5, 162, 0], size: 140, location: 'Front · bottom', kind: 'LX140'},
  'fan-18': {position: [156, 302, -58.5], size: 140, location: 'Side · middle', xCover: true},
});
export function layoutToCase(position) {return position.map((n,i)=>n*MM_PER_LAYOUT_UNIT+CASE_LAYOUT_ORIGIN[i]);}
export function caseToLayout(position) {return position.map((n,i)=>(n-CASE_LAYOUT_ORIGIN[i])/MM_PER_LAYOUT_UNIT);}

export const FAN_DEPTH = 25;
// Rows of a fan's light texture: the outer loop and the hub ring on the
// reference face and on the back. Every row runs once round the fan,
// clockwise from local +Y seen from +Z, which is the angle ledAngle measures.
export const LIGHT_ROWS = 4;
export const LIGHT_TEXELS = 64;
export const LED_GAIN = 5.5;
// [first protocol index, count, light row]. The QX's two physical faces keep
// their own rows; no LED is duplicated or synthesized.
// FAN is a plain fan (the map's kinds.PLAIN: one on a plug of a board's light
// chip): nobody has drawn one from a real fan, so it is a fan of its size with
// seven blades and one loop of light on its lit face F, where the map puts its
// one ring. Its lights are as many as it has (createFan's ledCount), all on
// that loop: its segments are made for each fan (plainSegments).
export const FAN_MODELS = Object.freeze({
  QX: {blades: 7, hub: .165, span: [.56, .86], pitch: [15, 10], segments: [[0, 12, 0], [12, 12, 1], [24, 6, 2], [30, 4, 3]]},
  LX: {blades: 9, hub: .158, span: [.4, .62], pitch: [13, 8.5], segments: [[0, 12, 0], [12, 6, 2]]},
  FAN: {blades: 7, hub: .16, span: [.5, .8], pitch: [14, 9.5], segments: null},
});
// A plain fan's lights: one loop on F (light row 0), as many as it has.
export const plainSegments = count => [[0, count, 0]];
// The sizes a fan of FAN_MODELS is drawn at, in mm (createFan): the three a fan's owner
// can say it is. Where no kind of that size is traced (FAN_KINDS), it is drawn from
// FAN_MODELS' proportions at that size, as the twelve fans' QX140s are.
export const FAN_SIZES = Object.freeze([120, 140, 200]);
const TAU = Math.PI * 2;
const LINEAR = Float32Array.from({length: 256}, (_, i) => {const c = i / 255; return c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4;});
const encode = v => Math.round(255 * Math.min(1, Math.max(0, v <= .0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - .055)));
// The diffuser's display knee: up to KNEE (about 140 of 255, the brightness
// the loops were drawn at) a colour shows as observed; above it brightness
// grows only logarithmically, all three channels by the same factor, so a
// fan at full brightness stays its own saturated colour in its loop and
// blades instead of blowing out to white. The hue is never changed.
export const KNEE = .27;
export function kneeScale(peak) {return peak <= KNEE ? 1 : KNEE * (1 + .5 * Math.log(peak / KNEE)) / peak;}
const wrap = a => ((a % TAU) + TAU) % TAU;

// A standard fan takes air in through the face with the hub cap and pushes
// it out past the struts. LX fans are lit on F: drawn standard when air
// leaves away from F and as the reverse-blade LX-R when it leaves through F.
// QX fans are lit on both faces and are always standard. A plain fan is lit
// on F and drawn as an LX is.
export function fanVariant(model, airflow) {
  const exit = airflow === 1 ? 1 : -1;
  if (model === 'LX' || model === 'FAN') return {exit, hubFace: 1, spin: 1};
  return {exit, hubFace: -exit, spin: -exit};
}

// Observed colours only. Each texel blends its two neighbouring LEDs in
// linear light, brightest at an LED and softer between, like the diffuser.
// Returns the linear mean of every LED, the colour the fan throws around it.
// Where each texel of a ring of `count` LEDs falls depends only on the fan
// and the count, so it is worked out once: the LEDs in angle order, and for
// each texel the two LEDs it lies between, the blend and the spot weight.
// A ring given as {start, turn} puts its first LED `start` degrees clockwise
// from local +Y seen from +Z and the next ones clockwise (turn 1) or
// anticlockwise (turn -1); without one, the order of the twelve fans' stage
// is used (ledAngle, with its calibrated datums).
const plans = new Map();
function ringPlan(fanId, count, given) {
  const key = given ? `ring:${given.start}:${given.turn}:${count}` : `${fanId}:${count}`;
  let plan = plans.get(key);
  if (plan) return plan;
  const angle = given ? i => given.start * Math.PI / 180 + given.turn * i * TAU / count : i => ledAngle(fanId, count, i);
  const ring = Array.from({length: count}, (_, i) => ({i, angle: wrap(angle(i))})).sort((a, b) => a.angle - b.angle);
  plan = {order: ring.map(led => led.i), a: new Int32Array(LIGHT_TEXELS), b: new Int32Array(LIGHT_TEXELS), w: new Float64Array(LIGHT_TEXELS), spot: new Float64Array(LIGHT_TEXELS)};
  for (let j = 0; j < LIGHT_TEXELS; j++) {
    const theta = (j + .5) / LIGHT_TEXELS * TAU;
    let k = ring.length - 1;
    for (let i = 0; i < ring.length; i++) if (ring[i].angle <= theta) k = i;
    const a = ring[k], b = ring[(k + 1) % ring.length];
    const f = wrap(theta - a.angle) / (wrap(b.angle - a.angle) || TAU);
    plan.a[j] = a.i; plan.b[j] = b.i; plan.w[j] = f * f * (3 - 2 * f); plan.spot[j] = .82 + .18 * Math.cos(f * TAU);
  }
  plans.set(key, plan);
  return plan;
}
export function fillFanLight(data, fanId, segments, colors, rings) {
  data.fill(0);
  if (!colors) return [0, 0, 0];
  let s0 = 0, s1 = 0, s2 = 0, leds = 0;
  for (const [k, [start, count, row]] of segments.entries()) {
    const plan = ringPlan(fanId, count, rings?.[k]);
    for (const i of plan.order) {const c = colors[start + i]; s0 += LINEAR[c[0]]; s1 += LINEAR[c[1]]; s2 += LINEAR[c[2]]; leds++;}
    for (let j = 0; j < LIGHT_TEXELS; j++) {
      const a = colors[start + plan.a[j]], b = colors[start + plan.b[j]], w = plan.w[j], spot = plan.spot[j], at = (row * LIGHT_TEXELS + j) * 4;
      const t0 = (LINEAR[a[0]] * (1 - w) + LINEAR[b[0]] * w) * spot, t1 = (LINEAR[a[1]] * (1 - w) + LINEAR[b[1]] * w) * spot,
        t2 = (LINEAR[a[2]] * (1 - w) + LINEAR[b[2]] * w) * spot, scale = kneeScale(Math.max(t0, t1, t2));
      data[at] = encode(t0 * scale); data[at + 1] = encode(t1 * scale); data[at + 2] = encode(t2 * scale); data[at + 3] = 255;
    }
  }
  return [s0 / leds, s1 / leds, s2 / leds];
}

// ---- geometry, shared by every fan of the same size and variant -----------
const kits = new WeakMap();
function kit(T) {
  if (!kits.has(T)) kits.set(T, {
    geometry: new Map(),
    frame: new T.MeshStandardMaterial({color: 0xffffff, vertexColors: true, roughness: .5, metalness: 0}),
    hub: new T.MeshStandardMaterial({color: 0x0f1114, roughness: .3, metalness: .2}),
    pick: new T.MeshBasicMaterial({visible: false}),
    // The traced kinds' rotor hubs: the cap and the logo printed on it.
    print: new T.MeshStandardMaterial({color: 0xffffff, vertexColors: true, roughness: .3, metalness: .2}),
  });
  return kits.get(T);
}
function cached(T, key, build) {
  const store = kit(T).geometry;
  if (!store.has(key)) store.set(key, build());
  return store.get(key);
}
const radii = size => ({bore: size * .455, tip: size * .438, ring: size * .49, housing: size * .16});
// The QX's strut side as a photograph of a real side row shows it: a flat X
// of struts from the hub out to the frame's corners, standing over the light
// loop, and the hub's dark cap inside its light ring with Corsair's three
// sails on it. Fractions of the fan's size.
const COVER = {cap: .107, ring: .143, strut: .079, logo: .085};
// Corsair's sails: the emblem of its logo, converted from "Corsair 2020
// logo.svg" on Wikimedia Commons to moves, lines and cubic curves in a box
// one wide, centred, y up. The three sails' pennants, then the hull with its
// three sails.
const SAILS = [
  'M.035,.474C.035,.474 .113,.315 .099,.249C.099,.249 .303,.183 .325,.074C.325,.074 .437,.221 .035,.474',
  'M-.044,.236C-.026,.193 -.013,.148 -.003,.103L-.119,.147C-.108,.217 -.177,.324 -.177,.324',
  'M-.25,.126C-.236,.089 -.224,.051 -.215,.012L-.32,.038C-.309,.109 -.376,.194 -.376,.194',
  'M-.022,.296C-.022,.296 .446,-.032 .477,-.16C.5,-.256 .432,-.344 .432,-.344C.432,-.344 .396,-.094 -.5,-.474'
    + 'C-.407,-.374 -.361,-.24 -.373,-.104C-.378,-.048 -.393,.006 -.417,.057L-.207,-.055C-.207,-.058 -.207,-.061 -.206,-.065'
    + 'C-.199,-.147 -.205,-.23 -.225,-.31C-.18,-.216 -.161,-.112 -.171,-.009C-.176,.054 -.192,.116 -.217,.173L.007,.024'
    + 'C.008,.016 .008,.009 .009,.001C.018,-.089 .01,-.181 -.015,-.268C.081,-.091 .078,.122 -.022,.296',
];
function sails(T, width) {
  const shapes = SAILS.map(path => {
    const shape = new T.Shape();
    for (const [, op, args] of path.matchAll(/([MLC])([^MLC]+)/g)) {
      const v = args.trim().split(/[ ,]/).map(Number);
      if (op === 'M') shape.moveTo(...v); else if (op === 'L') shape.lineTo(...v); else shape.bezierCurveTo(...v);
    }
    return shape;
  });
  return new T.ShapeGeometry(shapes, 8).scale(width, width, 1);
}

// Triangles turned so each faces the way its normal says.
function facing(T, pos, nor, uv) {
  for (let i = 0; i < pos.length; i += 9) {
    const e1 = [0, 1, 2].map(c => pos[i + 3 + c] - pos[i + c]), e2 = [0, 1, 2].map(c => pos[i + 6 + c] - pos[i + c]);
    const cross = [e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0]];
    if (cross[0] * nor[i] + cross[1] * nor[i + 1] + cross[2] * nor[i + 2] >= 0) continue;
    for (const [list, size, at] of [[pos, 3, i], [nor, 3, i], [uv, 2, i / 3 * 2]])
      for (let c = 0; c < size; c++) [list[at + size + c], list[at + 2 * size + c]] = [list[at + 2 * size + c], list[at + size + c]];
  }
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.Float32BufferAttribute(pos, 3));
  g.setAttribute('normal', new T.Float32BufferAttribute(nor, 3));
  g.setAttribute('uv', new T.Float32BufferAttribute(uv, 2));
  return g;
}

// An annulus or a band whose u runs round the fan the way the light rows do.
function loop(T, {r0, r1, z0, z1, row, normal, segments = 72}) {
  const pos = [], nor = [], uv = [], v = (row + .5) / LIGHT_ROWS;
  for (let i = 0; i < segments; i++) {
    const u0 = i / segments, u1 = (i + 1) / segments;
    const corner = [[u0, r0, z0], [u1, r0, z0], [u1, r1, z1], [u0, r0, z0], [u1, r1, z1], [u0, r1, z1]];
    for (const [u, r, z] of corner) {
      const a = u * TAU;
      pos.push(Math.sin(a) * r, Math.cos(a) * r, z); uv.push(u, v);
      nor.push(...(normal === 'in' ? [-Math.sin(a), -Math.cos(a), 0] : normal === 'out' ? [Math.sin(a), Math.cos(a), 0] : [0, 0, normal]));
    }
  }
  return facing(T, pos, nor, uv);
}

function frameGeometry(T, size, struts, cover) {
  const h = size / 2, r = radii(size), bevel = 1.2, shape = roundedRectShape(T, new T.Shape(), 0, 0, size, size, size * .085);
  const bore = new T.Path(); bore.absarc(0, 0, r.bore, 0, TAU, true); shape.holes.push(bore);
  for (const x of [-1, 1]) for (const y of [-1, 1]) {
    const hole = new T.Path(); hole.absarc(x * (h - size * .054), y * (h - size * .054), 2.3, 0, TAU, true); shape.holes.push(hole);
  }
  const body = new T.ExtrudeGeometry(shape, {depth: FAN_DEPTH - 2 * bevel, bevelEnabled: true, bevelThickness: bevel, bevelSize: .9, bevelOffset: -.9, bevelSegments: 2, curveSegments: 22});
  body.translate(0, 0, -(FAN_DEPTH - 2 * bevel) / 2);
  const black = [.0055, .0062, .0072], rubber = [.022, .024, .027], parts = [{geometry: body, color: black}];
  for (const x of [-1, 1]) for (const y of [-1, 1]) for (const z of [-1, 1]) {
    const pad = new T.CylinderGeometry(4.9, 4.9, .7, 20, 1, true); pad.rotateX(Math.PI / 2);
    pad.translate(x * (h - size * .054), y * (h - size * .054), z * (FAN_DEPTH / 2 + .1));
    parts.push({geometry: pad, color: rubber});
    const face = new T.RingGeometry(2.4, 4.9, 20); if (z < 0) face.rotateY(Math.PI);
    face.translate(x * (h - size * .054), y * (h - size * .054), z * (FAN_DEPTH / 2 + .45));
    parts.push({geometry: face, color: rubber});
  }
  // Motor housing and four struts on the face air leaves a standard fan by:
  // the X cover's, or plain ones inside the bore.
  if (cover) {
    const z = struts * (FAN_DEPTH / 2 - .9), r0 = size * COVER.ring - .3, r1 = (h - size * .054) * Math.SQRT2 - 6;
    const cap = new T.CylinderGeometry(size * COVER.cap, size * COVER.cap, 3.6, 48); cap.rotateX(Math.PI / 2); cap.translate(0, 0, z);
    parts.push({geometry: cap, color: black});
    for (let i = 0; i < 4; i++) {
      const strut = new T.BoxGeometry(size * COVER.strut, r1 - r0, 3.8);
      strut.translate(0, (r0 + r1) / 2, z); strut.rotateZ(Math.PI / 4 + i * Math.PI / 2);
      parts.push({geometry: strut, color: black});
    }
    return mergeGeometries(T, parts);
  }
  const z = struts * (FAN_DEPTH / 2 - 2.6);
  const housing = new T.CylinderGeometry(r.housing, r.housing, 5, 40); housing.rotateX(Math.PI / 2); housing.translate(0, 0, z);
  parts.push({geometry: housing, color: black});
  for (let i = 0; i < 4; i++) {
    const length = r.bore - r.housing + 1.5, strut = new T.BoxGeometry(5.5, length, 3.4);
    strut.translate(0, r.housing + length / 2 - .5, z); strut.rotateZ(Math.PI / 4 + i * Math.PI / 2);
    parts.push({geometry: strut, color: black});
  }
  return mergeGeometries(T, parts);
}

// Light loops and hub rings per face, and the side light bar sampling the
// outer loop of F at its own angle. On an X cover's face the hub ring sits
// round the cover's cap, level with its struts, and the sails on the cap glow
// with the hub's light, as in a photograph of real ones.
function lightGeometry(T, size, model, coverFace = 0) {
  const r = radii(size), faces = model === 'QX' ? [1, -1] : [1], parts = [];
  for (const f of faces) {
    const outer = f > 0 ? 0 : 1, inner = f > 0 ? 2 : 3, z = f * (FAN_DEPTH / 2 + .06);
    parts.push({geometry: loop(T, {r0: r.bore - 1.4, r1: r.ring, z0: z, z1: z, row: outer, normal: f})});
    parts.push({geometry: loop(T, {r0: r.bore - .15, r1: r.bore - .15, z0: f * FAN_DEPTH / 2, z1: f * (FAN_DEPTH / 2 - 6.5), row: outer, normal: 'in'})});
    if (model === 'FAN') continue;      // a plain fan: its one loop, and no hub ring or light bar
    const ri = size * FAN_MODELS[model].hub, hub = f === coverFace
      ? {r0: size * COVER.cap, r1: size * COVER.ring, z: f * (FAN_DEPTH / 2 + .9)} : {r0: ri - .6, r1: ri + 4.2, z: f * (FAN_DEPTH / 2 - .35)};
    parts.push({geometry: loop(T, {r0: hub.r0, r1: hub.r1, z0: hub.z, z1: hub.z, row: inner, normal: f, segments: 48})});
    if (f !== coverFace) continue;
    const logo = sails(T, size * COVER.logo), v = (inner + .5) / LIGHT_ROWS; if (f < 0) logo.rotateY(Math.PI);
    logo.setAttribute('uv', new T.Float32BufferAttribute(Array.from({length: logo.attributes.position.count}, () => [0, v]).flat(), 2));
    parts.push({geometry: logo.translate(0, 0, f * (FAN_DEPTH / 2 + 1))});
  }
  for (const z of model === 'QX' ? [-3.6, 3.6] : model === 'FAN' ? [] : [0]) {
    const pos = [], uv = [], nor = [], x = -size / 2 - .06, y0 = -size * .31, y1 = size * .31, w = 1.15, v = .5 / LIGHT_ROWS;
    const u = y => wrap(Math.atan2(x, y)) / TAU;
    for (const [py, pz] of [[y0, z - w], [y1, z + w], [y1, z - w], [y0, z - w], [y0, z + w], [y1, z + w]]) {pos.push(x, py, pz); uv.push(u(py), v); nor.push(-1, 0, 0);}
    parts.push({geometry: facing(T, pos, nor, uv)});
  }
  return mergeGeometries(T, parts);
}

// Twisted, swept, cambered blades: the leading edge sits on the intake side
// and leads the rotation, so the turning rotor visibly pushes air out of
// the exit face.
export function bladeGeometry(T, {count, rRoot, rTip, span, pitch, exit, spin, sweep = .34}) {
  const U = 7, V = 5, parts = [];
  for (let b = 0; b < count; b++) {
    const base = b / count * TAU, pos = [], index = [];
    for (let i = 0; i <= U; i++) {
      const t = i / U, r = rRoot + (rTip - rRoot) * t, chord = span[0] + (span[1] - span[0]) * t, h = pitch[0] + (pitch[1] - pitch[0]) * t;
      for (let j = 0; j <= V; j++) {
        const s = j / V, phi = base - spin * sweep * t ** 1.6 + spin * (s - .5) * chord;
        pos.push(r * Math.cos(phi), r * Math.sin(phi), exit * (.5 - s) * h - exit * 4 * s * (1 - s) * h * .16);
      }
    }
    for (let i = 0; i < U; i++) for (let j = 0; j < V; j++) {
      const a = i * (V + 1) + j, c = a + V + 1;
      index.push(a, c, a + 1, a + 1, c, c + 1);
    }
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setIndex(index); g.computeVertexNormals();
    parts.push({geometry: g});
  }
  return mergeGeometries(T, parts);
}

function rotorGeometry(T, size, model, variant) {
  const spec = FAN_MODELS[model], r = radii(size), rh = size * spec.hub;
  const blades = bladeGeometry(T, {count: spec.blades, rRoot: rh - .6, rTip: r.tip, span: spec.span, pitch: spec.pitch, exit: variant.exit, spin: variant.spin});
  const body = new T.CylinderGeometry(rh, rh, FAN_DEPTH * .66, 44); body.rotateX(Math.PI / 2); body.translate(0, 0, variant.hubFace * 1.6);
  const cap = new T.CylinderGeometry(rh - 1.3, rh - .2, 1.4, 44); cap.rotateX(variant.hubFace * Math.PI / 2);
  cap.translate(0, 0, variant.hubFace * (FAN_DEPTH * .33 + 2.3));
  return {blades, hub: mergeGeometries(T, [{geometry: body}, {geometry: cap}])};
}

// The blades glow with the loop light at their current place on the frame,
// so a blade passing a red LED turns red there and moves on.
function bladeMaterial(T, uniforms) {
  const material = new T.MeshStandardMaterial({color: 0xa9b0b7, roughness: .46, metalness: 0, side: T.DoubleSide});
  material.onBeforeCompile = shader => {
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = shader.vertexShader.replace('#include <common>', '#include <common>\nvarying vec2 vRotor;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvRotor = position.xy;');
    shader.fragmentShader = shader.fragmentShader.replace('#include <common>', `#include <common>
uniform sampler2D uLight; uniform float uRotor, uHub, uTip, uGlow; varying vec2 vRotor;`)
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
{
  float r = length(vRotor), u = fract((atan(vRotor.x, vRotor.y) - uRotor) / 6.28318530718);
  vec3 outer = max(texture2D(uLight, vec2(u, .125)).rgb, texture2D(uLight, vec2(u, .375)).rgb);
  vec3 inner = max(texture2D(uLight, vec2(u, .625)).rgb, texture2D(uLight, vec2(u, .875)).rgb);
  float t = smoothstep(uHub, uTip, r);
  totalEmissiveRadiance += mix(inner, outer, t) * (.3 + .7 * (t * t * t + (1. - t) * (1. - t) * .6)) * uGlow;
}`);
  };
  return material;
}

// A mount that names a traced kind draws it when the stream's model is that
// kind's; every light keeps its place round the fan in the twelve fans'
// stage (ledAngle).
export function createCaseFan(T, fan, pose) {
  const mount = CASE_MOUNTS[fan.id];
  if (!mount) throw new Error('Unknown case fan');
  const kind = FAN_KINDS[mount.kind];
  if (kind && kind.model === fan.model && kind.size === mount.size) return tracedFan(T, fan, mount, kind, pose);
  return drawnFan(T, fan, mount, pose);
}

// A fan drawn from FAN_MODELS' proportions at its mount's size, as the twelve
// fans' are. `rings` (createFan's) replaces their own LED order.
function drawnFan(T, fan, mount, pose, rings) {
  const spec = FAN_MODELS[fan.model];
  if (!spec) throw new Error('Unknown fan model');
  const size = mount.size, k = kit(T), root = new T.Group();
  root.name = `Fan ${fan.channel} · ${mount.location}`; root.userData.fanId = fan.id;
  const data = new Uint8Array(LIGHT_TEXELS * LIGHT_ROWS * 4);
  const texture = new T.DataTexture(data, LIGHT_TEXELS, LIGHT_ROWS, T.RGBAFormat, T.UnsignedByteType);
  Object.assign(texture, {colorSpace: T.SRGBColorSpace, wrapS: T.RepeatWrapping, wrapT: T.ClampToEdgeWrapping, magFilter: T.LinearFilter, minFilter: T.LinearFilter, needsUpdate: true});
  const lights = new T.Mesh(cached(T, `light:${size}:${fan.model}`, () => lightGeometry(T, size, fan.model)),
    new T.MeshStandardMaterial({color: 0x15181c, roughness: .32, metalness: 0, emissive: 0xffffff, emissiveMap: texture, emissiveIntensity: 0, side: T.DoubleSide}));
  lights.name = 'Light loops';
  const uniforms = {uLight: {value: texture}, uRotor: {value: 0}, uHub: {value: size * spec.hub}, uTip: {value: radii(size).tip}, uGlow: {value: 0}};
  const frame = new T.Mesh(undefined, k.frame), rotor = new T.Group(), blades = new T.Mesh(undefined, bladeMaterial(T, uniforms)), hub = new T.Mesh(undefined, k.hub);
  frame.name = 'Fan frame'; rotor.name = 'Fan rotor'; blades.name = 'Fan blades'; hub.name = 'Fan hub';
  for (const mesh of [frame, blades, hub]) {mesh.castShadow = true; mesh.receiveShadow = true;}
  rotor.add(blades, hub);
  const pick = new T.Mesh(cached(T, `pick:${size}`, () => new T.BoxGeometry(size, size, FAN_DEPTH)), k.pick);
  root.add(frame, lights, rotor, pick);
  const view = {root, frame, lights, rotor, blades, hub, pick, fan, mount, size, pose: null, exit: 0, spin: 1,
    segments: spec.segments ?? plainSegments(fan.led_count), ledCount: fan.led_count, light: {data, texture, uniforms}, average: [0, 0, 0],
    live: false, power: 1};
  if (rings) view.rings = rings;
  setCaseFanPose(T, view, pose);
  return view;
}

export function setCaseFanPose(T, view, pose) {
  view.pose = pose;
  view.root.position.fromArray(layoutToCase(pose.position));
  view.root.rotation.set(...pose.rotation.map(T.MathUtils.degToRad), 'XYZ');
  const variant = fanVariant(view.fan.model, pose.airflow);
  if (variant.exit === view.exit) return;
  if (view.kind) setTracedVariant(T, view, variant);
  else {
    const key = `${view.size}:${view.fan.model}:${variant.exit}`, cover = Boolean(view.mount.xCover);
    view.frame.geometry = cached(T, `frame:${key}:${cover}`, () => frameGeometry(T, view.size, -variant.hubFace, cover));
    if (cover) view.lights.geometry = cached(T, `light:${key}:cover`, () => lightGeometry(T, view.size, view.fan.model, -variant.hubFace));
    const rotor = cached(T, `rotor:${key}`, () => rotorGeometry(T, view.size, view.fan.model, variant));
    view.blades.geometry = rotor.blades; view.hub.geometry = rotor.hub;
  }
  Object.assign(view, {exit: variant.exit, spin: variant.spin, hubFace: variant.hubFace});
}

export function paintCaseFan(T, view, fan) {
  const available = fan?.status === 'ok' && Array.isArray(fan.colors) && fan.colors.length === view.ledCount
    && fan.colors.every(c => Array.isArray(c) && c.length === 3 && c.every(v => Number.isInteger(v) && v >= 0 && v <= 255));
  view.average = fillFanLight(view.light.data, view.fan.id, view.segments, available ? fan.colors : null, view.rings);
  view.light.texture.needsUpdate = true; view.live = available;
  setFanPower(view, view.power);
  return available;
}

// The loops' brightness; the view fades it in when the fans first appear.
export function setFanPower(view, power) {
  view.power = power;
  view.lights.material.emissiveIntensity = LED_GAIN * power;
  view.light.uniforms.uGlow.value = 1.6 * power;
}

// ---- the 120 mm kinds, each traced from Corsair's own pictures ---------------
// The QX120 RGB, RX120 RGB and LX120 RGB in black.
// Each is its own shape, not the drawing above scaled down: a real 120 differs
// from those proportions. Units mm. Local +Z is the face F and the light rows
// keep to ±Z as above; the cap (the rotor's face) is on the side fanVariant
// names. In the tables `cap` and `stator` name the physical faces: the one
// the air enters by (the rotor's cap) and the one it leaves by (the struts or
// vanes). Angles are degrees clockwise from up as a picture shows that face:
// the cap face for blades, the stator face for vanes and struts.
//
// Sources, each scaled from the frame's 120 mm (the picture's opaque box):
// - QX120: Corsair's gallery for CO-9051001-WW, assets.corsair.com
//   products/Fans/CO-9051001-WW/gallery/QX120_RGB_RENDER_nn.webp, 2400 px.
//   At 19.45 px/mm: 04, the cap face unlit (outline and corners, holes and
//   pads, loop, hub ring and cap, the seven blades by radius); 03, the same
//   lit (where the loop and ring glow); 06, the strut face unlit (the X of
//   struts, the plate, cap and ring, the temperature sensor); 05, the same
//   lit. At 19.52 px/mm from the side's 120 mm: 08 and 07, a light-bar side
//   (the pocket, both bars), 17 and 18, the two connector edges (the slots).
//   16 and 21, at an angle, show which face is which and, by the moulded
//   arrows, that air enters by the cap and the rotor turns anticlockwise seen
//   from it.
// - LX120: Corsair's article pictures, d1q3zw97enxzq2.cloudfront.net
//   original_images/LX120_RGB_RENDER_nn.png, 2400 px, at 19.44 px/mm: 02, the
//   cap face unlit (loop, hub ring and cap, seven blades), 01 lit, 08 the
//   stator face (the nine vanes, the back cap, the flare round the bore); 09,
//   a side lit, at 9.76 px/mm (the bar, the pocket, with the brightness
//   raised). Corsair's LX120 starter-kit gallery (products/Fans/lx-rgb/
//   gallery/120/...) shows the same fan lit from behind and at angles.
//   Laid over them (08, 02 and 09 straight on, 05 through
//   a camera fitted to its holes, cap and bar, and the gallery's single/black/
//   LX120_RGB_BLK_12, 08 lit, and BLK_05, the vanes close up at an angle):
//   the stator face carries the motor's wires out to the frame beside the vane
//   at ten o'clock seen from that face, on a shelf on its clockwise side and
//   under two clips, and they dive into the frame through a slot in the flare
//   (`cable`: the wires' middle, their spread at both ends and the clips traced
//   on 08 to about 0.3 mm); the motor's printed disc (18.45 round, not 19)
//   sits in a plain rim out to 20.25 that reaches into it with a rounded
//   tongue at the top; and each vane runs on over the flare, bending a little
//   anticlockwise, to a point where the flare meets the flat face, standing
//   on its slope all the way (the points 68.4 from the middle in the corners,
//   traced on vanes 1, 3 and 5 to about 1.5 mm; the flare's corners go out
//   to 68.5 with them, as BLK_05's shading and the LX-R's
//   ribs' points agree). The frame
//   looks the same turned half round, and the wires, the one thing that tells
//   which way round a fan is, are drawn where 08 has them: seen from the cap
//   face they are at two o'clock, where 02, taken with the fan turned half
//   round, shows them at eight. Estimates: the wires', shelf's and clips'
//   depths (the wires' middle 1.1 below the face, the shelf's top 1.45 and 1
//   thick, the clips' tops 0.15), the six wires' 0.5 thickness, the slot's
//   size and the wires' way inside the frame. Not drawn: the shelf's windows
//   under the clips, the caps' printed pattern, the label between an edge's
//   connector slots, and the step round the bar in the side's pocket (an
//   island about half a millimetre proud of the pocket's floor and flush with
//   the bar: drawing it would move the bar or hide part of its light).
// - RX120, the maker's pictures each laid over the drawing through a camera
//   fitted to its outline: Corsair's gallery for
//   CO-9051017-WW (assets.corsair.com products/Fans/rx-series/CO-9051017-WW/
//   Gallery/RX120_RGB_BLACK_RENDER_nn.webp; the same pictures are the store's
//   RX120_RGB_BLACK_RENDER_nn.png, 2400 px). 02, the cap face unlit, and 01
//   lit, are taken from about 3 m (18.20 px/mm at the face): the corner
//   pockets, the pads (3.1 to 5.45 on both faces; the plain RX120's 08 gives
//   the same on the stator's), the bore's mouth (the flat face ends at 58.6
//   and a rounded entry falls from there), the hub and its logo, and the
//   blades by radius, their tips out to 57.4. 12, a side lit, from 0.73 m
//   (18.81 px/mm on the plate): the plate, 75.4 × 18.3 with corners of 1 and
//   a notch 4.25 × 1.2 in each end where the seam meets it, in a channel 19
//   wide whose ends rise to the side in ramps 6.5 long; Corsair's word mark on
//   it, white, 46.9 long and centred. Which way up it stands on each plate:
//   seen from the cap face with the motor's
//   wires on the right (02, 03 and 06 show them through the blades), 03 has
//   the left plate's word reading downward, the tops of its letters toward the
//   cap face, as APH Networks' photograph of the lit fan from its stator face
//   has it (the review's 016: the wires to the left, that plate to the right);
//   05 and 06 have the right plate's reading upward, its tops toward the cap
//   face too. Corsair's pictures of the fans in a case (13, 20 and the
//   gallery's G05, which calls it a "Detachable Decorative Side Plate") have
//   every plate in sight with its tops toward the stator face, the fans in the
//   top blowing up and reading the right way up, as seen by eye on real ones.
//   No photograph found shows the right plate's word (APH's 013 and 016
//   show it lit too bright to read). It is drawn as a guess, not as a picture
//   shows it: the right plate's word stands
//   the other way up, its tops toward the stator face (rxSides, rxWordTops),
//   and a fan turned half round about its axis keeps its airflow and shows
//   the other plate the right way up.
//   The mark is the word of "Corsair 2020 logo.svg" on Wikimedia Commons, as
//   the sails are; its letters fall on the plate's within about 0.1 mm. 06
//   also shows the corner pockets shallow, their floors in sight: about 5.5
//   deep by their walls. G09, the box's contents from 0.58 m, and APH
//   Networks' photographs (aphnetworks.com, the RX review's 006 and 007): each
//   edge with the slots has a board with gold contacts in its slot at the +X
//   end and an empty slot at the other, each slot in a shallow surround with a
//   dimple 25.7 from the middle beside it, the moulded arrows of the airflow
//   (toward the stator) and of the rotation between them in the cap's half,
//   and the seam along the middle of the depth. The stator face is the plain
//   RX120's RX120_BLACK_RENDER_08.png (no straight-on picture of the RGB
//   one's was found; APH: both have the nine thin arms): the arms by radius
//   (6.4° clockwise of the LX's vanes seen from that face, not the LX's
//   trace), the housing they rise from (22.7 round the 20.8 cap), and the
//   motor's wires, two bundles along two arms out to the frame on the +X side,
//   each held by a clip (also in APH's 006, and through the blades in 02). APH
//   gives what glows: eight LEDs inside the impeller light it from the centre
//   to the blade tips; seven blades.
//   Estimates: the pockets' depth and their floors (flat here, contoured in
//   06), the bore's wall (57.7, between the tips and the mouth) and its
//   entry's curve, the channel's depth (0.5) and the ramps' curve, the arms
//   over the flare (radial on from 57.6), each bundle drawn as one flat band
//   (its depth, width and path between its traced points), the boards',
//   surrounds' and dimples' sizes and the arrows' shapes. Not drawn: the
//   triangle pattern on both caps (some 400 marks each), the printed words and
//   the label on an edge, the latch in the empty slot, the plates' light
//   guides where they show inside the bore at 3 and 9 o'clock (they glow with
//   the impeller: drawing them would add glowing surface), and the frosted
//   white of the unlit rim and plates (the lights' own material, which paints
//   them).
// - LX120-R: the same store's LX120-R_RGB_RENDER_nn.png, 2400 px, at the
//   LX120's 19.46 px/mm and from the same rig (the frame on the same pixels):
//   01, the lit face straight on (the face the air leaves by, with the loop,
//   the hub ring and the rotor's cap), 08, the strut face straight on (air
//   enters there), 03, 04, 06 and 14 at angles. Laid over the LX120's: on the
//   lit face the frame, holes, pads, loop and hub ring's outside fall on the
//   LX's 01 and the cap is wider (17.75, the LX's 16.4); the seven blades are
//   the LX's own plan, not its mirror (round each ring from 24 to 51 the
//   brightness of 01 matches the LX's 01 at one turn, 24 to 27°, and that of
//   08 matches the LX's 02 mirrored at one turn, 25.8 to 26.5°); on the strut
//   face the flare, the bore and the motor's cap fall on the LX's 08, but in
//   place of the nine vanes stand four straight struts, each 8.1 wide, its
//   middle line 16.2 from the fan's middle and turned 17.9° clockwise from
//   up plus each quarter turn, running past the cap's side; over the flare
//   only its two edges go on, as ribs about 1.3 wide that end in points 64.5
//   along it. Corsair's pages ("Reverse rotor design ... keep your lighting
//   in the spotlight with LX-R RGB reverse fans on your intake") put the lit
//   face on the side the air leaves by. The strut that carries the cable is
//   drawn as the other three (its clips and cable are not). Which way the
//   rotor turns no picture shows; it is drawn turning as the LX does.
// - LX140, laid over the maker's pictures: Corsair's gallery
//   for the black LX140 (assets.corsair.com products/Fans/lx-rgb/gallery/140/
//   single/black/LX140_RGB_BLK_nn), 10, the cap face lit, and 12, the stator
//   face lit from behind, both straight on at 16.53 px/mm from the frame's 140
//   mm; 01 at an angle. Hardware Busters' photographs of the 140 mm LX
//   (hwbusters.com, its LX RGB 140 mm review): fan_front and fan_rear, both
//   faces unlit and straight on, laid flat on the frame's outline at 10 px/mm,
//   and fan_side1 and fan_side2, the two edges with the connector slots. Seven
//   blades (fan_front; the review: "The fan has seven blades"), the LX120's
//   plan at 7/6 of each radius with its angles and widths: over fan_front's
//   frosted blades from 26 to 58 out it covers 0.97 of what either covers, and
//   ring by ring the best turn is within 0.5° of it. Nine vanes, 4.4 wide seen
//   straight on as the LX120's, traced round circles on 12 from 21.8 to 59.5
//   out (the nine's median, each less 40°) to about 0.2°; over the flare each
//   bends on to a point where the flare meets the flat face, 79.5 out in the
//   corners (two corners' points to about 0.3 mm, the bend between them from
//   the vanes' shading to about 1.5 mm). The flare starts at 60.7 and meets the
//   face 3 in from the edges. The motor's printed disc 20.2 round in a plain
//   rim to 21.75 (on 12 the disc's edge and the rim's lie 1.75 and 1.5 further
//   out than on the LX120's own BLK_12, laid onto the LX120's traced 18.45 and
//   20.25). The wires run out beside the vane at ten o'clock, on its clockwise
//   side, under two clips 36.3 and 49 out, and into the frame at about 302.5°:
//   their far edge traced round circles on 12 (6.2 to 6.4 past the vane's
//   middle, 7.4 to 7.8 at the clips) to about 0.5 mm. The rotor's cap 19 round
//   in its ring of light out to 21.95 (10 and fan_front within 0.1); Corsair's
//   sails 13.5 wide on it, 14.5 on the motor's disc. Corners of 7.5, holes 62.5
//   from the middle each way and 5 across, pads 3.8 to 6.65 on both faces
//   (circles fitted in all four corners of 10 and 12, within 0.1); the
//   connector slots 51 from the middle, 19 in from each end as the 120's
//   (fan_side1, fan_side2). Its lights are the first drawing's
//   (`lights`, lightGeometry: the outer loop 62.3 to 68.6, the hub ring
//   21.52 to 26.32, one bar on -X), where the pictures put the loop at 62.5 to
//   66.7, the ring at 19.1 to 21.95 and a bar in a pocket on each side. So the
//   cap face stays flat (the real loop sits in a shallow dish), the bore there
//   stays 63.7 so the loop's lip shows (the real one about 62.5), the cap
//   reaches out to the drawn ring, the sides have no pockets, and the blades
//   take the loops' light from the first drawing's radii. Estimates: the depths, as
//   the LX120's (vanes 5, blades 13 to 8.5 and 1.5 toward the cap, the flare
//   8.5 deep, the motor 5), the cap's tongue, the wires' depths and spread, the
//   shelf, the clips' size and the slot.
// Corsair's product pages give 120 × 120 × 25 mm and the lights: QX 34 in four
// rings (two loops, two hub rings), RX 8, LX 18 (a loop and a hub ring). The
// sides measure 25.4 deep (pads 26.4); the frame here keeps FAN_DEPTH.
// Traced straight on, to about 0.3 mm where the pictures are sharp: the
// outline (corners of 7.5), holes and pads, every radius of loops, rims, hub
// rings and caps, the dishes' and flares' outer edges, the RX's pockets, the
// blades' and vanes' plan by radius, the struts, the sensor, the logos' size
// and place, the bars, pockets, slots and the RX's plate on the sides.
// Estimates: every depth no straight-on picture shows (how far blades, vanes,
// struts, pockets, slots, dishes and recesses reach along the axis, the
// flare's curve between its traced ends, the heights of caps and pads), the
// blades' camber, the slots' place in the depth on the LX and RX (the QX's
// measured), and the grey of the LX's and RX's caps (a printed texture).
const DEG = Math.PI / 180, HALF = FAN_DEPTH / 2, BEVEL = .9, CAP = HALF - .2;
const BLACK = [.0055, .0062, .0072], RUBBER = [.022, .024, .027], SHADOW = [.002, .0022, .0026], GREY = [.04, .042, .047], PRINT = [.55, .56, .58];
const SENSOR = [.012, .013, .015];
// The gold of the RX's connector boards.
const GOLD = [.3, .2, .045];
// All three: corners of 7.5 (a circle fitted to each picture's outline at
// the corner, 7.46 to 7.54), mounting holes 52.5 from the middle each way (105
// apart) and 4.4 across. A 140 (the LX140) has the same corners; its holes and
// slots are its kind's `frame`.
const CORNER = 7.5, HOLE_AT = 52.5, HOLE_R = 2.2;
const holesAt = at => [[1, 1], [-1, 1], [-1, -1], [1, -1]].map(([x, y]) => [x * at, y * at]);
// The RX's corner pocket above the diagonal of the top-right corner, traced on
// its cap face; 'arc' is the bore ring's outer edge, a circle of 60.45. The
// other seven are its mirror images.
const RX_POCKET = [[27.23, 58.16], [26.46, 57.88], [25.47, 56.62], [25.41, 55.58], [25.74, 54.81], 'arc', [40.69, 44.7], [41.62, 44.53],
  [42.77, 45.03], [46.13, 48.43], [46.46, 50.03], [46.02, 51.84], [46.02, 56.29], [45.69, 57.23], [45.14, 57.83], [43.87, 58.21], [30.91, 58.21]];
// The nine vanes of the LX's stator, seen from that face: [r, centre]; each
// 4.4 wide seen straight on. Past 51.5 they run over the flare to the rim.
const VANES = [[18.5, 38], [21, 35.5], [24.5, 32.2], [27.5, 29.8], [30.5, 27.8], [33.5, 26], [36.5, 24], [39.5, 22.5], [42.5, 21],
  [45.5, 19.6], [48.5, 18.4], [51.5, 17], [54.5, 16.9], [57.6, 16.8]];
// The connector slots, two on each edge the light bars are not on, 40.8 from
// the middle, in the stator's half of the depth (QX 17 and 18): an opening
// 15.2 × 5.75 centred 7.43 from the middle of the depth.
const SLOT = {at: 40.8, half: [7.6, 2.875], z: 7.43, corner: 1.2, depth: 3.5};
// The RX's nine arms, seen from the stator face: [r, centre], traced on the
// plain RX120's 08 (the arms' smooth tops found on circles round its middle).
const RX_VANES = [[21, 41.6], [24, 39], [27, 36.4], [30, 34.4], [33, 32.35], [36, 30.7], [39, 29.15], [42, 27.65], [45, 26.2],
  [48, 25], [51, 23.6], [54, 22.4], [55.5, 21.8], [57.6, 21]];
// Corsair's word mark: the seven letters of "Corsair 2020 logo.svg" on
// Wikimedia Commons (its arcs made cubic curves) in a box one long, centred,
// y up; each letter's contours each start with M, its first the outline and
// the others its holes. Its round letters stand 0.1327 of the length tall.
const WORDMARK = [
  'M-.4996,-.0004L-.4996,0C-.5,.0176 -.4931,.0347 -.4806,.0472C-.4681,.0598 -.4511,.0667 -.4334,.0663C-.4146,.067 -.3964,.0598 -.3833,.0463L-.3977,.0296C-.4071,.0395 -.42,.0452 -.4336,.0455C-.458,.0455 -.4759,.0254 -.4759,.0003L-.4759,-.0001C-.4759,-.0254 -.4582,-.0455 -.4336,-.0455C-.4196,-.0454 -.4062,-.0394 -.3968,-.029L-.3823,-.0437C-.3954,-.0587 -.4145,-.067 -.4344,-.0664C-.4519,-.0666 -.4687,-.0597 -.481,-.0472C-.4933,-.0348 -.5,-.0179 -.4996,-.0004',
  'M-.3433,-.0004L-.3433,0C-.3423,.0362 -.3127,.0651 -.2765,.0652C-.2403,.0653 -.2105,.0366 -.2093,.0003L-.2093,0C-.2103,-.0363 -.2399,-.0651 -.2762,-.0652C-.3124,-.0653 -.3422,-.0366 -.3433,-.0004M-.2329,-.0004L-.2329,0C-.2325,.0118 -.2369,.0233 -.2451,.0319C-.2533,.0405 -.2646,.0454 -.2765,.0456C-.2883,.0456 -.2996,.0407 -.3078,.0322C-.3159,.0237 -.3202,.0121 -.3197,.0003L-.3197,0C-.3202,-.0119 -.3158,-.0234 -.3075,-.032C-.2993,-.0406 -.288,-.0454 -.2761,-.0455C-.2643,-.0455 -.253,-.0407 -.2448,-.0322C-.2367,-.0236 -.2324,-.0121 -.2329,-.0004',
  'M-.1572,.0641L-.1001,.0641C-.0866,.0649 -.0733,.0604 -.0631,.0515C-.056,.044 -.0522,.034 -.0525,.0236L-.0525,.0233C-.0519,.0046 -.0647,-.0117 -.0829,-.0156L-.0482,-.0641L-.075,-.0641L-.1066,-.0194L-.1346,-.0194L-.1346,-.0641L-.157,-.0641M-.1018,.0005C-.0856,.0005 -.0754,.009 -.0754,.022L-.0754,.0223C-.0754,.0361 -.0852,.0436 -.1019,.0436L-.1346,.0436L-.1346,.0005',
  'M-.0088,-.0455L.0048,-.0293C.0157,-.0399 .0301,-.046 .0453,-.0462C.0593,-.0462 .068,-.0399 .068,-.03L.068,-.03C.068,-.0209 .0629,-.0159 .0391,-.0104C.0118,-.0041 -.0036,.0042 -.0036,.0279L-.0036,.0282C-.0036,.0502 .0147,.0654 .0402,.0654C.057,.0659 .0734,.0603 .0865,.0498L.0743,.0328C.0645,.0409 .0523,.0455 .0396,.046C.0264,.046 .0186,.0392 .0186,.0308L.0186,.0304C.0186,.0205 .0245,.0161 .0493,.0102C.0764,.0039 .0903,-.006 .0903,-.0273L.0903,-.0277C.0903,-.0517 .0714,-.066 .0445,-.066C.0248,-.066 .0058,-.0587 -.0088,-.0455',
  'M.1845,.065L.2054,.065L.2618,-.0641L.238,-.0641L.225,-.0332L.1644,-.0332L.1512,-.0641L.1282,-.0641M.2168,-.0132L.1946,.0381L.1726,-.0132',
  'M.3098,.0641L.3323,.0641L.3323,-.0641L.3098,-.0641',
  'M.3913,.0641L.4484,.0641C.4619,.0649 .4752,.0604 .4854,.0515C.4925,.044 .4963,.0341 .496,.0238L.496,.0233C.4966,.0046 .4837,-.0118 .4654,-.0156L.5,-.0641L.4732,-.0641L.4416,-.0194L.4134,-.0194L.4134,-.0641L.3909,-.0641M.4468,.0005C.4629,.0005 .4732,.009 .4732,.022L.4732,.0223C.4732,.0361 .4632,.0436 .4466,.0436L.4138,.0436L.4138,.0005'];

// What each kind is: its lights (FAN_MODELS' rings for the QX and LX; the
// RX's eight in its hub, row 2) and its traced shape. faces: on each face, the
// loop [inner, outer radius] and the dish round it, or the flare round the
// bore: it sinks `depth` from the face's flat rim, which begins `edge` in
// from the frame's edge and outside a circle of `circle` (traced where the
// dark of the dish meets the lit rim), to its inner edge (the loop's outer
// radius, or `from`); `curve` 1 is a straight slope with a crease, 2 a flare
// that meets the rim smoothly. bore: [radius, depth from the cap face], from
// the cap face's loop or opening to the stator face's. blades.trace: [r,
// centre, width] seen from the cap face, by radius from the hub to the tip.
// logo: Corsair's sails on a cap, [width, how far above the cap's middle].
const deepFreeze = o => {if (o && typeof o === 'object' && !Object.isFrozen(o)) {Object.freeze(o); Object.values(o).forEach(deepFreeze);} return o;};
// The LX's stator (lxStatorParts): over the flare each vane bends on to a
// point, `tips` as [r, centre] for vane 0 past the trace; the motor's printed
// `disc` sits in a plain `rim`, whose tongue (`notch`: [centre, radius], round
// a point on the circle `cap`) reaches into the disc; `cable`, the wires from
// the motor to the frame: the vane they run beside, `path` [r, centre, depth
// below the face, spread] along their middle, `wires` side by side `pitch`
// apart (times the spread) and `wire` thick, the shelf they lie on [from r, to
// r, depth of its top, thickness], two clips [r, centre] each `clip` [length,
// width, depth of its top and of its foot], and the slot they dive into the
// frame by [from r, to r, from centre, to centre].
const LX120 = {model: 'LX', size: 120, ledCount: 18, segments: FAN_MODELS.LX.segments.map(s => [...s]),
  pads: {cap: [3.85, 6.4], stator: [3.85, 6.4]},
  faces: {cap: {loop: [53.2, 57.6], dish: {depth: 2, edge: 1.4, circle: 65.3, curve: 1}},
    stator: {dish: {from: 51.7, depth: 8.5, edge: 2, circle: 68.5, curve: 2}}},
  bore: [[53.2, 2], [53.2, 15.5], [51.7, 16.5]],
  hub: {r: 20.05, cap: 16.4, ring: [16.5, 20.05], logo: [11.2, 1.45], color: GREY, print: SHADOW},
  stator: {vanes: VANES, width: 4.4, depth: 5, cap: 19, logo: [13.3, 1.25], print: SHADOW,
    tips: [[60, 16.4], [64, 15.2], [68.4, 13.8]], disc: 18.45, rim: 20.25, notch: [0, 1.05],
    cable: {vane: 7, path: [[18.6, 332, 1.3, 1.6], [21, 330, 1.2, 1.5], [24, 326.8, 1.1, 1.3], [28, 319.9, 1.1, 1], [32, 316.1, 1.1, 1],
      [36, 312.5, 1.1, 1], [40, 309.9, 1.1, 1], [44, 307.1, 1.1, 1], [48, 305.3, 1.2, 1.1], [50.5, 305.6, 2.2, 1.5], [52.2, 306.2, 4.8, 2],
      [53.6, 306.6, 9, 2.2]], wires: 6, pitch: .44, wire: .5, shelf: [21, 48, 1.45, 1],
      clips: [[41.9, 310.9], [30.9, 320.3]], clip: [5.3, 1.4, .15, 1.25], slot: [52.2, 54.2, 302.5, 310]}},
  blades: {count: 7, tip: 52.9, depth: [13, 8.5], shift: 1.5, trace: [[20, 29.1, 39.9], [23.5, 25.98, 39.86], [26.5, 23.29, 39.91],
    [29.5, 20.73, 40.04], [32.5, 18.07, 39.93], [35.5, 15.46, 39.91], [38.5, 12.8, 39.82], [41.5, 10.19, 39.88], [44.5, 7.48, 39.82],
    [47.5, 4.65, 39.98], [49.5, 2.4, 39.59], [50.5, .88, 38.66], [51.5, -2.07, 33.93], [52.5, -8.18, 21.14], [52.9, -11.5, 11]]},
  side: {pocket: {half: [50, 9.35], corner: 3, depth: 1}, bars: [{z: 0, row: 0}], bar: [44.3, 1.7]}};
export const FAN_KINDS = deepFreeze({
  QX120: {model: 'QX', size: 120, ledCount: 34, segments: FAN_MODELS.QX.segments.map(s => [...s]),
    pads: {cap: [3.95, 6.5], stator: [3.95, 6.5]},
    faces: {cap: {loop: [50.45, 57.6], dish: {depth: 2, edge: 1.35, circle: 64.8, curve: 1}},
      stator: {loop: [50.5, 57.5], dish: {depth: 2, edge: 1.35, circle: 64.8, curve: 1}}},
    bore: [[50.45, 2], [50.45, FAN_DEPTH - 2]],
    hub: {r: 20.15, cap: 16.35, ring: [16.4, 20.15], logo: [14.85, .18], color: BLACK, print: PRINT},
    stator: {struts: {width: 10, to: 66, depth: 3.4}, plate: 20.15, cap: 14.85, ring: [14.9, 18.65], logo: [14.9, .18], print: PRINT,
      sensor: {r: 33.7, angle: 46.7, size: [8.5, 5.5]}},
    blades: {count: 7, tip: 50.2, depth: [15, 10], shift: 0, trace: [[20, 44.3, 35.6], [20.5, 43.71, 35.59], [23.5, 40.16, 35.68],
      [26.5, 36.61, 35.61], [29.5, 33.13, 35.48], [32.5, 29.67, 35.38], [35.5, 26.21, 35.29], [38.5, 22.71, 35.18], [41.5, 19.15, 35.05],
      [44.5, 15.47, 34.95], [46.5, 12.91, 34.82], [47.5, 11.47, 34.45], [48.5, 9.8, 33.71], [49.5, 8.12, 31.38], [50.2, 6.9, 26]]},
    side: {pocket: {half: [50, 9.35], corner: 3, depth: 1}, bars: [{z: 4.8, row: 0}, {z: -4.8, row: 1}], bar: [44.1, 1.7]}},
  // The RX: the bore's mouth falls in a rounded entry from 58.6 to its wall,
  // which narrows to the throat behind the blades. The blades' `tip` is where
  // the impeller's glow reaches its tip level; `rows`:
  // draw a row of the blade at every traced radius, so the sickle tips out
  // to 57.4 keep their traced shape. The stator's arms rise from a housing
  // round its cap; `cables`: the motor's two bundles of wires (the second
  // turned 80° from the first), each along its traced `line` [r, centre] seen
  // from that face, `width` wide and `thick` thick from `top` under the face,
  // with the clip that holds it to its arm. side: the plate's channel
  // (`pocket`, its walls `depth` deep), the plate in it (its outline with a
  // notch in each end, bulging `bulge` at the middle on a radius of `radius`
  // and lying on the channel's floor elsewhere), the ramps that lift the
  // channel's ends to the side, and the word mark's length. edge: on each
  // edge with the slots, the board in the slot at +X (`half` along the edge
  // and across, from `top` to `bottom` under the edge), the surround round
  // each slot, the dimples and the arrows.
  RX120: {model: 'RX', size: 120, ledCount: 8, segments: [[0, 8, 2]],
    pads: {cap: [3.1, 5.45], stator: [3.1, 5.45]},
    faces: {cap: {}, stator: {dish: {from: 55.3, depth: 7.5, edge: 1, circle: 63.8, curve: 2}}},
    bore: [[58.6, 0], [57.95, .4], [57.7, 1.3], [57.7, 16.5], [55.3, 17.5]],
    pockets: {outline: RX_POCKET, ring: 60.45, depth: 5.5},
    hub: {r: 22.85, cap: 20, rim: [20.15, 22.85], logo: [14.1, 1.4], color: GREY, print: SHADOW},
    stator: {vanes: RX_VANES, width: 4.4, depth: 5, cap: 20.8, housing: 22.7, logo: [14.65, 1.37], print: SHADOW,
      cables: {turns: [0, 80], width: 3.4, top: .5, thick: 1.2, line: [[22.8, 257], [25, 255], [27, 252.5], [29, 247.5], [31, 243.5],
        [34, 240], [38, 237], [42, 235], [46, 233], [50, 230.6], [54, 229], [57, 229]], clip: {line: [[36.7, 243], [44, 237.3]], width: 1.6, thick: 1.6}}},
    blades: {count: 7, tip: 56.3, depth: [15, 11], shift: 1.5, rows: true, trace: [[22.6, 32.1, 37.6], [26.5, 29.47, 37.45], [29.5, 27.17, 38.05],
      [32.5, 24.84, 38.39], [35.5, 22.51, 38.59], [38.5, 20.19, 38.77], [41.5, 17.93, 38.79], [44.5, 15.63, 38.88], [47.5, 13.29, 38.86],
      [50.5, 10.88, 38.95], [52.5, 9.31, 38.88], [53.5, 8.42, 38.73], [54.5, 7.41, 38.1], [55, 6.5, 37.1], [55.5, 4.4, 33.4], [56, 1.8, 28.2],
      [56.5, -1.6, 21.1], [57, -5.7, 12.2], [57.4, -10.4, 1.5]]},
    side: {pocket: {half: [44.2, 9.5], corner: 1.5, depth: .5},
      plate: {half: [37.7, 9.15], corner: 1, notch: [2.125, 1.2], bulge: 1.55, radius: 62, row: 2}, ramp: 6.5, mark: 46.9},
    edge: {board: {half: [5.5, .9], top: .8, bottom: 1.7}, surround: .8, dimple: {at: 25.7, r: .9}, arrows: {flow: [2.2, 3.6], turn: [-2.6, 4.6], z: 6.3}}},
  LX120,
  // The LX120-R: the LX120's frame, lights and blades, with its own wider cap
  // on the lit face and its own four struts. arms, seen from the strut face:
  // how many, the first one's direction (clockwise from up), the distance of
  // each one's middle line from the fan's middle (on its clockwise side), its
  // width, the width of the two ribs that carry its edges on over the flare,
  // and how far along its middle line they end.
  // How deep the struts and ribs reach is an estimate.
  LXR120: {...LX120, hub: {...LX120.hub, cap: 17.75, ring: [17.8, 20.05]},
    stator: {arms: {count: 4, angle: 17.9, offset: 16.17, width: 8.1, depth: 5, rib: 1.3, to: 64.5, ribDepth: 8.5},
      cap: LX120.stator.cap, depth: LX120.stator.depth, logo: LX120.stator.logo, print: SHADOW}},
  // The LX140: the LX120's blades at 7/6 of each radius, on a frame, vanes,
  // wires and motor of its own, each as the LX120's tables say them. frame:
  // its holes' distance from the middle each way and their radius, and its
  // connector slots' distance from the middle. lights 'drawn': its loops, hub
  // ring and bar are the first drawing's (lightGeometry),
  // and its rotor's cap reaches out to that hub ring (tracedHub). The blades'
  // first row, inside the hub, is the plan carried on to it.
  LX140: {model: 'LX', size: 140, ledCount: 18, segments: FAN_MODELS.LX.segments.map(s => [...s]), lights: 'drawn',
    frame: {holes: 62.5, hole: 2.5, slot: 51},
    pads: {cap: [3.8, 6.65], stator: [3.8, 6.65]},
    faces: {cap: {}, stator: {dish: {from: 60.7, depth: 8.5, edge: 3, circle: 79.5, curve: 2}}},
    bore: [[63.7, 0], [63.7, 15.5], [60.7, 16.5]],
    hub: {r: 21.95, cap: 19, ring: [19.1, 21.95], logo: [13.5, 1.2], color: GREY, print: SHADOW},
    stator: {vanes: [[20, 36.25], [21.8, 34.6], [24, 32.55], [27, 30.15], [30, 28], [33, 26.2], [36, 24.3], [39, 22.7], [42, 21.4],
      [45, 19.8], [48, 18.5], [51, 17.2], [54, 16], [57, 14.8], [59.5, 13.8]], width: 4.4, depth: 5, cap: 20.6, logo: [14.5, 1.33], print: SHADOW,
      tips: [[63.8, 13.7], [67.3, 13.55], [70, 13], [74.5, 11.5], [79.5, 9.7]], disc: 20.2, rim: 21.75, notch: [0, 1.05],
      cable: {vane: 7, path: [[20.4, 331.5, 1.3, 1.6], [22.5, 329, 1.2, 1.5], [25, 324.4, 1.1, 1.3], [28, 319.6, 1.1, 1], [31, 316.45, 1.1, 1],
        [34, 313.85, 1.1, 1], [37, 311.3, 1.1, 1], [40, 309.5, 1.1, 1], [43, 307.65, 1.1, 1], [46, 305.6, 1.1, 1], [49, 304.35, 1.1, 1],
        [52, 303.1, 1.1, 1], [56, 302.3, 1.2, 1.1], [59.5, 302.1, 2.2, 1.5], [61.2, 302.5, 4.8, 2], [62.6, 302.7, 9, 2.2]],
        wires: 6, pitch: .44, wire: .5, shelf: [23.5, 57, 1.45, 1], clips: [[49, 306.4], [36.3, 315.2]], clip: [5.8, 1.4, .15, 1.25],
        slot: [61.2, 63.2, 299.5, 305.4]}},
    blades: {...LX120.blades, tip: LX120.blades.tip * 7 / 6, trace: [[21.9, 30.2, 39.9], ...LX120.blades.trace.map(([r, c, w]) => [r * 7 / 6, c, w])]},
    side: {}},
});

// Triangles from quads of points, each with its normal, turned to face it.
function surface(T, quads, uvOf) {
  const pos = [], nor = [], uv = [];
  for (const q of quads) for (const i of [0, 1, 2, 0, 2, 3]) {
    pos.push(...q[i][0]); nor.push(...q[i][1]); uv.push(...(uvOf ? uvOf(q[i][0]) : [0, 0]));
  }
  return facing(T, pos, nor, uv);
}
const unit = v => {const l = Math.hypot(...v) || 1; return v.map(n => n / l);};
// The frame's outline: a square of half-width h with corners of radius r, as
// points with their outward normals, anticlockwise; n steps a corner.
function outline(h, r, n = 8) {
  const c = h - r, pts = [];
  for (const [x, y, a0] of [[c, c, 0], [-c, c, 90], [-c, -c, 180], [c, -c, 270]])
    for (let i = 0; i <= n; i++) {const a = (a0 + 90 * i / n) * DEG; pts.push([x + r * Math.cos(a), y + r * Math.sin(a), Math.cos(a), Math.sin(a)]);}
  return pts;
}
const circle = (x, y, r, n) => Array.from({length: n}, (_, i) => [x + r * Math.cos(i / n * TAU), y + r * Math.sin(i / n * TAU)]);
function roundedRect(cx, cy, hx, hy, r, n = 4) {
  const pts = [];
  for (const [sx, sy, a0] of [[1, 1, 0], [-1, 1, 90], [-1, -1, 180], [1, -1, 270]])
    for (let i = 0; i <= n; i++) {const a = (a0 + 90 * i / n) * DEG; pts.push([cx + sx * (hx - r) + r * Math.cos(a), cy + sy * (hy - r) + r * Math.sin(a)]);}
  return pts;
}
// The eight pockets of the RX's cap face, from the traced one.
function rxPockets(pockets) {
  const one = [];
  for (let i = 0; i < pockets.outline.length; i++) {
    const p = pockets.outline[i];
    if (p !== 'arc') {one.push(p); continue;}
    const [a, b] = [pockets.outline[i - 1], pockets.outline[i + 1]].map(([x, y]) => Math.atan2(x, y)), n = Math.ceil((b - a) / DEG / 2);
    for (let k = 1; k < n; k++) {const t = a + (b - a) * k / n; one.push([pockets.ring * Math.sin(t), pockets.ring * Math.cos(t)]);}
  }
  const all = [];
  for (const mirror of [false, true]) for (let q = 0; q < 4; q++) {
    const c = Math.cos(q * Math.PI / 2), s = Math.sin(q * Math.PI / 2);
    const pts = one.map(([x, y]) => mirror ? [y, x] : [x, y]).map(([x, y]) => [x * c - y * s, x * s + y * c]);
    all.push(mirror ? pts.reverse() : pts);
  }
  return all;
}
// A flat face at z = f·HALF: the outline (half-width `half`) inset by the
// bevel, with holes.
function facePlate(T, holes, f, half = 60) {
  const shape = new T.Shape(outline(half - BEVEL, CORNER - BEVEL).map(([x, y]) => new T.Vector2(x, y)));
  for (const h of holes) shape.holes.push(new T.Path(h.map(([x, y]) => new T.Vector2(x, y))));
  const g = new T.ShapeGeometry(shape);
  if (f < 0) g.rotateY(Math.PI);
  return g.translate(0, 0, f * HALF);
}
// A ring of `n` steps: an annulus at z (facing f) and its outer wall down to z0.
function padGeometry(T, x, y, r0, r1, z0, z1, f, n = 20) {
  const quads = [];
  for (let i = 0; i < n; i++) {
    const a = i / n * TAU, b = (i + 1) / n * TAU, at = (r, t, z) => [x + r * Math.cos(t), y + r * Math.sin(t), z];
    quads.push([[at(r0, a, z1), [0, 0, f]], [at(r1, a, z1), [0, 0, f]], [at(r1, b, z1), [0, 0, f]], [at(r0, b, z1), [0, 0, f]]]);
    quads.push([[at(r1, a, z0), [Math.cos(a), Math.sin(a), 0]], [at(r1, b, z0), [Math.cos(b), Math.sin(b), 0]], [at(r1, b, z1), [Math.cos(b), Math.sin(b), 0]], [at(r1, a, z1), [Math.cos(a), Math.sin(a), 0]]]);
  }
  return surface(T, quads);
}
// A surface of revolution through [r, z] points, facing the axis side the
// profile's turn gives (inward for a bore walked from +Z to -Z).
function lathe(T, profile, n = 96) {
  const quads = [];
  for (let j = 0; j + 1 < profile.length; j++) {
    const [r0, z0] = profile[j], [r1, z1] = profile[j + 1], [nr, nz] = unit([z1 - z0, -(r1 - r0)]);
    for (let i = 0; i < n; i++) {
      const a = i / n * TAU, b = (i + 1) / n * TAU, p = (r, t, z) => [r * Math.sin(t), r * Math.cos(t), z], m = t => [nr * Math.sin(t), nr * Math.cos(t), nz];
      quads.push([[p(r0, a, z0), m(a)], [p(r0, b, z0), m(b)], [p(r1, b, z1), m(b)], [p(r1, a, z1), m(a)]]);
    }
  }
  return surface(T, quads);
}
// A planar outline (anticlockwise [u, v]) set into the plane origin + U·u + V·v
// facing N, sunk `depth` along -N with walls: a recess with its floor.
function recess(T, pts, origin, U, V, N, depth) {
  const at = ([u, v], d) => origin.map((o, i) => o + U[i] * u + V[i] * v - N[i] * d), quads = [];
  for (let i = 0; i < pts.length; i++) {
    const p = pts[i], q = pts[(i + 1) % pts.length], [du, dv] = unit([q[0] - p[0], q[1] - p[1]]);
    const inward = U.map((_, k) => -dv * U[k] + du * V[k]);
    quads.push([[at(p, 0), inward], [at(q, 0), inward], [at(q, depth), inward], [at(p, depth), inward]]);
  }
  const shape = new T.Shape(pts.map(([u, v]) => new T.Vector2(u, v))), flat = new T.ShapeGeometry(shape), pos = flat.attributes.position;
  const index = flat.index.array, tri = [];
  for (const i of index) tri.push(at([pos.getX(i), pos.getY(i)], depth));
  const floor = [], fn = [];
  for (const p of tri) {floor.push(...p); fn.push(...N);}
  return [surface(T, quads), facing(T, floor, fn, new Array(tri.length * 2).fill(0))];
}

// Where a face's flat rim begins, `t` degrees clockwise from up: `edge` in
// from the frame's edge (`half` from the middle), and no nearer the middle
// than `circle`.
const rimAt = (dish, t, half = 60) => Math.min(dish.circle, (half - dish.edge) / Math.max(Math.abs(Math.sin(t * DEG)), Math.abs(Math.cos(t * DEG))));
// The dish or flare: from its inner edge `depth` down to the rim at the face.
function dishGeometry(T, dish, r0, f, n = 96, half = 60) {
  const m = dish.curve === 1 ? 1 : 5, quads = [];
  const at = (i, j) => {
    const t = i / n * 360, rim = rimAt(dish, t, half), u = j / m, r = r0 + (rim - r0) * u, a = t * DEG;
    const slope = dish.depth * dish.curve * (1 - u) ** (dish.curve - 1) / (rim - r0), [nr, nz] = unit([-slope, 1]);
    return [[r * Math.sin(a), r * Math.cos(a), f * (HALF - dish.depth * (1 - u) ** dish.curve)], [nr * Math.sin(a), nr * Math.cos(a), f * nz]];
  };
  for (let i = 0; i < n; i++) for (let j = 0; j < m; j++) quads.push([at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)]);
  return surface(T, quads);
}

// ---- the RX's sides and edges ------------------------------------------------
// The word mark stands this far off the plate, clear of its curve between the
// letters' corners.
const PRINT_LIFT = .06;
// How far the RX's plate stands out of the side at `y`: its bulge in the
// middle, and on the channel's floor elsewhere.
const plateOut = (side, y) => Math.max(.02 - side.pocket.depth, side.plate.bulge - (side.plate.radius - Math.sqrt(side.plate.radius ** 2 - y * y)));
// The plate flat, in the side's own [y, z], as triangles' corners: its body
// in strips at most 1.5 long (so it follows its bulge), and at each end the
// two tabs beside the notch, their outer corners rounded.
function plateFlat(T, side) {
  const {half: [hy, hz], corner: c, notch: [nh, nd]} = side.plate, inner = hy - nd, n = Math.ceil(2 * inner / 1.5), out = [];
  for (let i = 0; i < n; i++) {
    const y0 = -inner + 2 * inner * i / n, y1 = -inner + 2 * inner * (i + 1) / n;
    out.push([y0, -hz], [y1, -hz], [y1, hz], [y0, -hz], [y1, hz], [y0, hz]);
  }
  for (const e of [1, -1]) for (const k of [1, -1]) {
    const pts = [[e * inner, k * nh], [e * hy, k * nh]];
    for (let j = 0; j <= 3; j++) {const a = j * 30 * DEG; pts.push([e * (hy - c + c * Math.cos(a)), k * (hz - c + c * Math.sin(a))]);}
    pts.push([e * inner, k * hz]);
    const g = new T.ShapeGeometry(new T.Shape(pts.map(([y, z]) => new T.Vector2(y, z)))), p = g.attributes.position;
    for (const i of g.index.array) out.push([p.getX(i), p.getY(i)]);
  }
  return out;
}
// Shapes from moves, lines and cubic curves (each M a new contour); the
// first contour of each string is the outline, the rest its holes.
function outlines(T, paths, curveSegments) {
  const shapes = paths.map(path => {
    const contours = [];
    for (const [, op, args] of path.matchAll(/([MLC])([^MLC]+)/g)) {
      const v = args.trim().split(/[ ,]/).map(Number);
      if (op === 'M') {contours.push(contours.length ? new T.Path() : new T.Shape()); contours.at(-1).moveTo(...v);}
      else if (op === 'L') contours.at(-1).lineTo(...v); else contours.at(-1).bezierCurveTo(...v);
    }
    const [shape, ...holes] = contours; shape.holes.push(...holes);
    return shape;
  });
  return new T.ShapeGeometry(shapes, curveSegments);
}
// Which way the tops of Corsair's word point on the RX's side plate at the
// fan's local x = side (1 or -1): toward local Z times this, whichever face the
// cap is on (rxSides). A frame turned half round about the fan's axis carries
// each plate, and its word, to the other side.
export const rxWordTops = side => -side;
// On each side the channel's ramps up to the side, the seam along its middle
// from each notch, and Corsair's word mark printed on the plate.
function rxSides(T, kind, hubFace) {
  const side = kind.side, {half: [hy], notch: [, nd]} = side.plate, d0 = side.pocket.depth, w = side.pocket.half[1], L = side.ramp, parts = [];
  const mark = outlines(T, WORDMARK, 3), mp = mark.attributes.position, mi = mark.index.array;
  for (const x of [1, -1]) {
    const ramps = [], seam = [], at = (y, z, d) => [x * (60 - d), y, z], n = [x, 0, 0];
    for (const e of [1, -1]) {
      const depth = t => d0 * (1 - t) ** 2;
      for (let i = 0; i < 4; i++) {
        const t0 = i / 4, t1 = (i + 1) / 4, y0 = e * (hy + L * t0), y1 = e * (hy + L * t1);
        const slope = d0 * 2 * (1 - (t0 + t1) / 2) / L, nn = unit([x, -e * slope, 0]);
        ramps.push([[at(y0, -w, depth(t0)), nn], [at(y1, -w, depth(t1)), nn], [at(y1, w, depth(t1)), nn], [at(y0, w, depth(t0)), nn]]);
        seam.push([[at(y0, -.15, depth(t0) - .02), nn], [at(y1, -.15, depth(t1) - .02), nn], [at(y1, .15, depth(t1) - .02), nn], [at(y0, .15, depth(t0) - .02), nn]]);
      }
      seam.push([[at(e * (hy - nd), -.15, d0 - .02), n], [at(e * hy, -.15, d0 - .02), n], [at(e * hy, .15, d0 - .02), n], [at(e * (hy - nd), .15, d0 - .02), n]]);
    }
    parts.push({geometry: surface(T, ramps), color: BLACK}, {geometry: surface(T, seam), color: SHADOW});
    // The mark: along the plate, the tops of its letters toward the cap face,
    // but on the plate on the wires' side (statorParts: +X when the cap is on
    // +Z) turned half round, its tops toward the stator face (a guess,
    // FAN_KINDS). Seen from the cap face with the wires on the right it
    // reads downward on both plates.
    const k = x === hubFace ? -1 : 1, pos = [], nor = [];
    for (const i of mi) {
      const u = k * mp.getX(i) * side.mark, v = k * mp.getY(i) * side.mark, y = x * hubFace * u, z = hubFace * v, out = plateOut(side, y) + PRINT_LIFT;
      const slope = (plateOut(side, y + .01) - plateOut(side, y - .01)) / .02;
      pos.push(x * (60 + out), y, z); nor.push(...unit([x, -slope, 0]));
    }
    parts.push({geometry: facing(T, pos, nor, new Array(pos.length / 3 * 2).fill(0)), color: PRINT});
  }
  return parts;
}
// On each edge with the slots (±Y): the board with its contacts in the slot
// at +X (the fan turned round carries it to -X), the surround of each slot,
// a dimple beside each, and on the +Y edge the arrows of the airflow and the
// rotation (anticlockwise seen from the cap face).
function rxEdges(T, kind, hubFace) {
  const {board, surround, dimple, arrows} = kind.edge, s = -hubFace, zs = s * SLOT.z, parts = [], gold = [], marks = [], dots = [], dotNormals = [];
  for (const e of [1, -1]) {
    const y = d => e * (60 - d), up = [0, e, 0];
    // The board: its top `top` under the edge, down to `bottom` (clear of the
    // corner pocket behind the slot).
    const bx = hubFace * SLOT.at, [bh, bt] = board.half, top = board.top;
    const box = (x0, x1, z0, z1, d0, d1) => {
      const c = (x, z, d) => [x, y(d), z];
      gold.push([[c(x0, z0, d0), up], [c(x1, z0, d0), up], [c(x1, z1, d0), up], [c(x0, z1, d0), up]]);
      for (const [p, q, nrm] of [[[x0, z0], [x1, z0], [0, 0, -1]], [[x1, z0], [x1, z1], [1, 0, 0]], [[x1, z1], [x0, z1], [0, 0, 1]], [[x0, z1], [x0, z0], [-1, 0, 0]]])
        gold.push([[c(p[0], p[1], d0), nrm], [c(q[0], q[1], d0), nrm], [c(q[0], q[1], d1), nrm], [c(p[0], p[1], d1), nrm]]);
    };
    box(bx - bh, bx + bh, zs - bt, zs + bt, top, board.bottom);
    // A thin line on the edge's face along [x, z] points.
    const line = (pts, closed, width) => {
      for (let i = 0; i + 1 < pts.length + (closed ? 1 : 0); i++) {
        const p = pts[i], q = pts[(i + 1) % pts.length], [du, dv] = unit([q[0] - p[0], q[1] - p[1]]), h = width / 2;
        const c = (a, b) => [a, y(-.02), b];
        marks.push([[c(p[0] - dv * h, p[1] + du * h), up], [c(q[0] - dv * h, q[1] + du * h), up], [c(q[0] + dv * h, q[1] - du * h), up], [c(p[0] + dv * h, p[1] - du * h), up]]);
      }
    };
    for (const u of [-1, 1]) {
      line(roundedRect(u * SLOT.at, zs, SLOT.half[0] + surround, SLOT.half[1] + surround, SLOT.corner + surround, 3), true, .25);
      const cx = u * dimple.at, c = t => [cx + dimple.r * Math.cos(t), y(-.02), zs + dimple.r * Math.sin(t)];
      for (let i = 0; i < 12; i++) {dots.push(cx, y(-.02), zs, ...c(i / 12 * TAU), ...c((i + 1) / 12 * TAU)); dotNormals.push(...up, ...up, ...up);}
    }
    if (e < 0) continue;
    // The arrows, in the cap's half: the airflow toward the stator, the
    // rotation along the edge; each a shaft and a head of two strokes.
    const za = hubFace * arrows.z, arrow = (x0, z0, x1, z1) => {
      line([[x0, z0], [x1, z1]], false, .3);
      const [du, dv] = unit([x1 - x0, z1 - z0]);
      for (const k of [-1, 1]) {const c = Math.cos(140 * DEG), sn = k * Math.sin(140 * DEG); line([[x1, z1], [x1 + 1.2 * (du * c - dv * sn), z1 + 1.2 * (du * sn + dv * c)]], false, .3);}
    };
    const [fx, fl] = arrows.flow, [tx, tl] = arrows.turn;
    arrow(hubFace * fx, za + hubFace * fl / 2, hubFace * fx, za - hubFace * fl / 2);
    arrow(hubFace * (tx + tl / 2), za, hubFace * (tx - tl / 2), za);
  }
  parts.push({geometry: surface(T, gold), color: GOLD}, {geometry: surface(T, marks), color: SHADOW},
    {geometry: facing(T, dots, dotNormals, new Array(dots.length / 3 * 2).fill(0)), color: SHADOW});
  return parts;
}

function tracedFrame(T, kind, hubFace) {
  const parts = [], s = -hubFace, face = f => f === hubFace ? 'cap' : 'stator';
  // The 120s' holes and slots, or a 140's own.
  const half = kind.size / 2, frame = kind.frame ?? {holes: HOLE_AT, hole: HOLE_R, slot: SLOT.at}, holeCentres = holesAt(frame.holes);
  // The two faces, each with its dish or flare (or, on the RX's cap face, the
  // bore ring and its eight pockets), the corner holes and the pads.
  for (const f of [1, -1]) {
    const {loop, dish} = kind.faces[face(f)];
    const opening = dish ? Array.from({length: 96}, (_, i) => {const t = i / 96 * 360, r = rimAt(dish, t, half); return [r * Math.sin(t * DEG), r * Math.cos(t * DEG)];})
      : circle(0, 0, kind.bore[0][0], 96);
    if (dish) parts.push({geometry: dishGeometry(T, dish, loop ? loop[1] : dish.from, f, 96, half), color: BLACK});
    const holes = [opening, ...holeCentres.map(([x, y]) => circle(x, y, frame.hole, 16))];
    const pockets = kind.pockets && f === hubFace ? rxPockets(kind.pockets) : [];
    parts.push({geometry: facePlate(T, [...holes, ...pockets], f, half), color: BLACK});
    const [p0, p1] = kind.pads[face(f)];
    for (const [x, y] of holeCentres) parts.push({geometry: padGeometry(T, x, y, p0, p1, f * HALF, f * (HALF + .45), f), color: RUBBER});
    for (const pts of pockets) {
      const [walls, floor] = recess(T, pts, [0, 0, f * HALF], f > 0 ? [1, 0, 0] : [-1, 0, 0], [0, 1, 0], [0, 0, f], kind.pockets.depth);
      parts.push({geometry: walls, color: BLACK}, {geometry: floor, color: SHADOW});
    }
  }
  // The bevel round both faces and the four sides between them.
  const inner = outline(half - BEVEL, CORNER - BEVEL), outer = outline(half, CORNER), quads = [];
  for (const f of [1, -1]) for (let i = 0; i + 1 < inner.length; i++) {
    const n = j => unit([outer[j][2], outer[j][3], f]);
    quads.push([[[inner[i][0], inner[i][1], f * HALF], n(i)], [[inner[i + 1][0], inner[i + 1][1], f * HALF], n(i + 1)],
      [[outer[i + 1][0], outer[i + 1][1], f * (HALF - BEVEL)], n(i + 1)], [[outer[i][0], outer[i][1], f * (HALF - BEVEL)], n(i)]]);
  }
  for (const f of [1, -1]) {
    const a = inner.at(-1), b = inner[0], c = outer[0], d = outer.at(-1), n = unit([1, 0, f]);
    quads.push([[[a[0], a[1], f * HALF], n], [[b[0], b[1], f * HALF], n], [[c[0], c[1], f * (HALF - BEVEL)], n], [[d[0], d[1], f * (HALF - BEVEL)], n]]);
  }
  for (let k = 0; k < 4; k++) for (let i = k * 9; i < k * 9 + 8; i++) {
    const p = outer[i], q = outer[i + 1], z = HALF - BEVEL;
    quads.push([[[p[0], p[1], z], [p[2], p[3], 0]], [[q[0], q[1], z], [q[2], q[3], 0]], [[q[0], q[1], -z], [q[2], q[3], 0]], [[p[0], p[1], -z], [p[2], p[3], 0]]]);
  }
  parts.push({geometry: surface(T, quads), color: BLACK});
  // The flat sides: light-bar pockets on ±X, connector slots on ±Y.
  const z1 = HALF - BEVEL, run = half - CORNER;
  for (let k = 0; k < 4; k++) {
    const N = [[1, 0, 0], [0, 1, 0], [-1, 0, 0], [0, -1, 0]][k], U = [-N[1], N[0], 0], V = [0, 0, 1], origin = N.map(n => n * half);
    const holes = k % 2 === 0
      ? (kind.side.pocket ? [roundedRect(0, 0, kind.side.pocket.half[0], kind.side.pocket.half[1], kind.side.pocket.corner)] : [])
      : [-1, 1].map(u => roundedRect(u * frame.slot, s * SLOT.z, SLOT.half[0], SLOT.half[1], SLOT.corner, 3));
    const shape = new T.Shape([[-run, -z1], [run, -z1], [run, z1], [-run, z1]].map(([u, v]) => new T.Vector2(u, v)));
    for (const h of holes) shape.holes.push(new T.Path(h.slice().reverse().map(([u, v]) => new T.Vector2(u, v))));
    const flat = new T.ShapeGeometry(shape), pos = flat.attributes.position, tri = [], tn = [];
    for (const i of flat.index.array) {tri.push(...origin.map((o, j) => o + U[j] * pos.getX(i) + V[j] * pos.getY(i))); tn.push(...N);}
    parts.push({geometry: facing(T, tri, tn, new Array(tri.length / 3 * 2).fill(0)), color: BLACK});
    for (const h of holes) {
      const [walls, floor] = recess(T, h, origin, U, V, N, k % 2 === 0 ? kind.side.pocket.depth : SLOT.depth);
      parts.push({geometry: walls, color: BLACK}, {geometry: floor, color: k % 2 === 0 ? BLACK : SHADOW});
    }
    // The seam where the frame's two halves meet, at the middle of the depth
    // (QX 08, 17; LX 09; RX 12), broken by the light-bar pocket.
    const gap = k % 2 === 0 && kind.side.pocket ? kind.side.pocket.half[0] : 0, at = (u, v) => origin.map((o, j) => o + U[j] * u + V[j] * v + N[j] * .02);
    const seam = (gap ? [[-run, -gap], [gap, run]] : [[-run, run]]).map(([u0, u1]) => [[at(u0, -.15), N], [at(u1, -.15), N], [at(u1, .15), N], [at(u0, .15), N]]);
    parts.push({geometry: surface(T, seam), color: SHADOW});
  }
  const arcs = [];
  for (let k = 0; k < 4; k++) for (let i = k * 9; i < k * 9 + 8; i++) {
    const p = outer[i], q = outer[i + 1], out = (o, z) => [o[0] + o[2] * .02, o[1] + o[3] * .02, z];
    arcs.push([[out(p, -.15), [p[2], p[3], 0]], [out(q, -.15), [q[2], q[3], 0]], [out(q, .15), [q[2], q[3], 0]], [out(p, .15), [p[2], p[3], 0]]]);
  }
  parts.push({geometry: surface(T, arcs), color: SHADOW});
  // The bore, walked from the cap face to the stator face, and the holes.
  parts.push({geometry: lathe(T, kind.bore.map(([r, d]) => [r, hubFace * (HALF - d)]).sort((a, b) => b[1] - a[1])), color: BLACK});
  for (const [x, y] of holeCentres) {
    const tube = [];
    for (let i = 0; i < 16; i++) {
      const a = i / 16 * TAU, b = (i + 1) / 16 * TAU, p = (t, z) => [x + frame.hole * Math.cos(t), y + frame.hole * Math.sin(t), z], m = t => [-Math.cos(t), -Math.sin(t), 0];
      tube.push([[p(a, HALF), m(a)], [p(b, HALF), m(b)], [p(b, -HALF), m(b)], [p(a, -HALF), m(a)]]);
    }
    parts.push({geometry: surface(T, tube), color: SHADOW});
  }
  parts.push(...statorParts(T, kind, s));
  if (kind.side.plate) parts.push(...rxSides(T, kind, hubFace));
  if (kind.edge) parts.push(...rxEdges(T, kind, hubFace));
  return mergeGeometries(T, parts);
}

// What stands on the stator face: the QX's X of struts on its plate, with the
// temperature sensor; the LX's and RX's nine vanes round the motor's cap.
function statorParts(T, kind, s) {
  const st = kind.stator, parts = [], face = s * HALF, mirror = a => s * a * DEG;
  const logo = sails(T, st.logo[0]).translate(0, st.logo[1], 0); if (s < 0) logo.rotateY(Math.PI);
  if (st.struts) {
    const {width, to, depth} = st.struts, from = st.plate - 1;
    for (let i = 0; i < 4; i++) {
      const strut = new T.BoxGeometry(width, to - from, depth);
      strut.translate(0, (from + to) / 2, s * (HALF - depth / 2)); strut.rotateZ(-mirror(45 + i * 90));
      parts.push({geometry: strut, color: BLACK});
    }
    const plate = new T.CylinderGeometry(st.plate, st.plate, depth, 48); plate.rotateX(Math.PI / 2); plate.translate(0, 0, s * (HALF - depth / 2));
    const cap = new T.CircleGeometry(st.cap, 48); if (s < 0) cap.rotateY(Math.PI);
    parts.push({geometry: plate, color: BLACK}, {geometry: cap.translate(0, 0, s * (HALF + .02)), color: BLACK});
    // The sensor: a flat window on the strut, a little lighter than the black.
    const {r, angle, size: [along, across]} = st.sensor, a = mirror(angle);
    const patch = new T.ShapeGeometry(new T.Shape(roundedRect(0, 0, across / 2, along / 2, 1.5).map(([x, y]) => new T.Vector2(x, y))));
    if (s < 0) patch.rotateY(Math.PI);
    patch.translate(0, r, s * (HALF + .02)); patch.rotateZ(-a);
    parts.push({geometry: patch, color: SENSOR});
  } else if (st.arms) {
    // The LX-R's four struts: each a straight bar from under the motor's cap,
    // past the cap's side, to where its middle line meets the bore; from
    // there its two edges run on over the flare as ribs that end in points.
    const {count, angle, offset, width, depth, rib, to, ribDepth} = st.arms, bore = kind.bore.at(-1)[0], quads = [];
    const body = new T.CylinderGeometry(st.cap, st.cap, st.depth, 48, 1, true); body.rotateX(Math.PI / 2); body.translate(0, 0, s * (HALF - st.depth / 2));
    const cap = new T.CircleGeometry(st.cap, 48); if (s < 0) cap.rotateY(Math.PI);
    parts.push({geometry: body, color: BLACK}, {geometry: cap.translate(0, 0, s * (HALF + .02)), color: GREY});
    for (let i = 0; i < count; i++) {
      const t = (angle + i * 360 / count) * DEG, d = [Math.sin(t), Math.cos(t)], n = [Math.cos(t), -Math.sin(t)];
      // A point `along` the middle line from its nearest to the fan's middle
      // and `across` it (to the clockwise side), as the strut face shows it.
      const at = (along, across, z) => [s * (n[0] * (offset + across) + d[0] * along), n[1] * (offset + across) + d[1] * along, z];
      const end = Math.sqrt(bore * bore - offset * offset), top = s * HALF;
      const prism = (a0, a1, [p0, p1], [q0, q1], bottom) => {
        const c = [[a0, p0], [a1, q0], [a1, q1], [a0, p1]], up = [0, 0, s], down = [0, 0, -s];
        quads.push(c.map(([a, x]) => [at(a, x, top), up]), c.map(([a, x]) => [at(a, x, bottom), down]));
        for (let k = 0; k < 4; k++) {
          const [a, x] = c[k], [b, y] = c[(k + 1) % 4], mid = at((a + b) / 2, (x + y) / 2, 0), centre = at((a0 + a1) / 2, (p0 + p1 + q0 + q1) / 4, 0);
          const dir = unit([at(b, y, 0)[0] - at(a, x, 0)[0], at(b, y, 0)[1] - at(a, x, 0)[1]]);
          let nrm = [dir[1], -dir[0], 0]; if (nrm[0] * (mid[0] - centre[0]) + nrm[1] * (mid[1] - centre[1]) < 0) nrm = nrm.map(v => -v);
          quads.push([[at(a, x, top), nrm], [at(b, y, top), nrm], [at(b, y, bottom), nrm], [at(a, x, bottom), nrm]]);
        }
      };
      prism(0, end, [-width / 2, width / 2], [-width / 2, width / 2], s * (HALF - depth));
      for (const side of [-1, 1]) {
        const c = side * (width - rib) / 2, full = [c - rib / 2, c + rib / 2], point = [c - .05, c + .05];
        prism(end - 1, to - 6, full, full, s * (HALF - ribDepth));
        prism(to - 6, to, full, point, s * (HALF - ribDepth));
      }
    }
    parts.push({geometry: surface(T, quads), color: BLACK});
  } else if (st.cable) {
    parts.push(...lxStatorParts(T, kind, s));
  } else {
    // The motor's body; on the RX a housing round the cap, the arms' root.
    const round = st.housing ?? st.cap;
    const body = new T.CylinderGeometry(round, round, st.depth, 48, 1, true); body.rotateX(Math.PI / 2); body.translate(0, 0, s * (HALF - st.depth / 2));
    const cap = new T.CircleGeometry(st.cap, 48); if (s < 0) cap.rotateY(Math.PI);
    parts.push({geometry: body, color: BLACK}, {geometry: cap.translate(0, 0, face), color: GREY});
    if (st.housing) parts.push({geometry: loop(T, {r0: st.cap, r1: st.housing, z0: face, z1: face, row: 0, normal: s, segments: 48}), color: BLACK});
    // Each vane: an inclined strip from the stator face inward, swept along
    // its traced line; its edge at the face and its far edge are 4.4 apart
    // seen straight on, less its 1 mm thickness.
    // They start just off the cap's edge (the RX's housing's), the first point
    // found on the trace, and end where the flare meets the flat rim.
    const th = 1, quads = [], from = round + .1, j0 = st.vanes.findIndex(([r]) => r > from), [ra, ca] = st.vanes[j0 - 1], [rb, cb] = st.vanes[j0];
    const line = [[from, ca + (cb - ca) * (from - ra) / (rb - ra)], ...st.vanes.slice(j0)], [rl, cl] = line.at(-1);
    for (let v = 0; v < 9; v++) {
      // Into the rim, but every corner of the end inside the frame's edge.
      const reach = rimAt(kind.faces.stator.dish, cl + v * 40) + .3, a0 = mirror(cl + v * 40), w0 = s * (st.width - th) / 2 / reach, t0 = s * th / reach;
      const end = Math.min(reach, ...[a0 - w0, a0 - w0 + t0, a0 + w0 + t0, a0 + w0].map(phi => 59.9 / Math.max(Math.abs(Math.sin(phi)), Math.abs(Math.cos(phi)))));
      const ring = (end > rl ? [...line, [end, cl]] : line).map(([r, c]) => {
        const hw = (st.width - th) / 2 / r, a = mirror(c + v * 40), w = s * hw, t = s * th / r;
        const p = (ang, z) => [r * Math.sin(ang), r * Math.cos(ang), z];
        return [p(a - w, face), p(a - w + t, face), p(a + w + t, s * (HALF - st.depth)), p(a + w, s * (HALF - st.depth))];
      });
      for (let j = 0; j + 1 < ring.length; j++) for (let e = 0; e < 4; e++) {
        const a = ring[j][e], b = ring[j][(e + 1) % 4], c = ring[j + 1][(e + 1) % 4], d = ring[j + 1][e];
        const mid = [0, 1, 2].map(i => (a[i] + b[i]) / 2), across = [0, 1, 2].map(i => b[i] - a[i]), along = [0, 1, 2].map(i => d[i] - a[i]);
        let n = unit([across[1] * along[2] - across[2] * along[1], across[2] * along[0] - across[0] * along[2], across[0] * along[1] - across[1] * along[0]]);
        const centre = [0, 1, 2].map(i => (ring[j][0][i] + ring[j][1][i] + ring[j][2][i] + ring[j][3][i]) / 4);
        if (n[0] * (mid[0] - centre[0]) + n[1] * (mid[1] - centre[1]) + n[2] * (mid[2] - centre[2]) < 0) n = n.map(x => -x);
        quads.push([[a, n], [b, n], [c, n], [d, n]]);
      }
    }
    parts.push({geometry: surface(T, quads), color: BLACK});
    // The RX's wires (`cables`; the LX's own are `cable`, lxStatorParts): each
    // bundle a flat band along its line, `width` wide across it, between two
    // depths under the face, and its clip; in the wires' colour.
    if (st.cables) {
      const {turns, width, top, thick, line: path, clip} = st.cables, wires = [];
      const band = (pts, w, z0, z1) => {
        const across = pts.map((p, i) => {const a = pts[Math.max(0, i - 1)], b = pts[Math.min(pts.length - 1, i + 1)], [dx, dy] = unit([b[0] - a[0], b[1] - a[1]]); return [dy, -dx];});
        const v = (i, k, z) => [pts[i][0] + k * across[i][0] * w / 2, pts[i][1] + k * across[i][1] * w / 2, z];
        for (let i = 0; i + 1 < pts.length; i++) {
          const up = [0, 0, Math.sign(z0 - z1)], down = up.map(x => -x), left = [...across[i], 0], right = left.map(x => -x);
          wires.push([[v(i, 1, z0), up], [v(i + 1, 1, z0), up], [v(i + 1, -1, z0), up], [v(i, -1, z0), up]],
            [[v(i, 1, z1), down], [v(i + 1, 1, z1), down], [v(i + 1, -1, z1), down], [v(i, -1, z1), down]],
            [[v(i, 1, z0), left], [v(i + 1, 1, z0), left], [v(i + 1, 1, z1), left], [v(i, 1, z1), left]],
            [[v(i, -1, z0), right], [v(i + 1, -1, z0), right], [v(i + 1, -1, z1), right], [v(i, -1, z1), right]]);
        }
        for (const i of [0, pts.length - 1]) {
          const [dx, dy] = [-across[i][1], across[i][0]], n = [i ? dx : -dx, i ? dy : -dy, 0];
          wires.push([[v(i, 1, z0), n], [v(i, -1, z0), n], [v(i, -1, z1), n], [v(i, 1, z1), n]]);
        }
      };
      const flat = (r, c) => {const a = mirror(c); return [r * Math.sin(a), r * Math.cos(a)];};
      for (const turn of turns) {
        band(path.map(([r, c]) => flat(r, c + turn)), width, s * (HALF - top), s * (HALF - top - thick));
        band(clip.line.map(([r, c]) => flat(r, c + turn)), clip.width, s * (HALF - .1), s * (HALF - .1 - clip.thick));
      }
      parts.push({geometry: surface(T, wires), color: WIRE});
    }
  }
  parts.push({geometry: logo.translate(0, 0, s * (HALF + .04)), color: st.print});
  return parts;
}

// The LX's stator face: the motor's cap with its notch, the nine vanes and
// the wires. Each vane follows its trace and its bend on over the flare to
// where the flare meets the flat rim, and stands on the flare's slope all
// the way out; over the bore it is the inclined strip `depth` deep that the
// RX's vanes are too. The wires leave the motor from under its cap, run out
// on a shelf beside the vane `cable.vane`, on its clockwise side seen from
// this face, under two clips, and dive into the frame through a slot in the
// flare.
const WIRE = [.0032, .0035, .004];
function lxStatorParts(T, kind, s) {
  const st = kind.stator, dish = kind.faces.stator.dish, cable = st.cable, parts = [], face = s * HALF, mirror = a => s * a * DEG, half = kind.size / 2;
  const at = (r, t, d) => [r * Math.sin(mirror(t)), r * Math.cos(mirror(t)), s * (HALF - d)];
  // How far the flare lies below the face at r, `t` degrees round; null over the bore.
  const below = (r, t) => r < dish.from ? null : dish.depth * (1 - Math.min(1, (r - dish.from) / (rimAt(dish, t, half) - dish.from))) ** dish.curve;
  // The motor: its printed disc in a plain rim, the rim's tongue reaching into the disc at the top.
  const body = new T.CylinderGeometry(st.rim, st.rim, st.depth, 48, 1, true); body.rotateX(Math.PI / 2); body.translate(0, 0, s * (HALF - st.depth / 2));
  const disc = new T.CircleGeometry(st.disc, 48), rim = new T.RingGeometry(st.disc, st.rim, 48, 1);
  if (s < 0) {disc.rotateY(Math.PI); rim.rotateY(Math.PI);}
  parts.push({geometry: body, color: BLACK}, {geometry: disc.translate(0, 0, face), color: GREY}, {geometry: rim.translate(0, 0, face), color: BLACK});
  const [nt, nr] = st.notch, mid = at(st.cap, nt, -.03), inward = unit([-mid[0], -mid[1]]), across = [-inward[1], inward[0]], tongue = [];
  const edge = phi => [0, 1].map(i => mid[i] + nr * (Math.cos(phi) * across[i] + Math.sin(phi) * inward[i])).concat(mid[2]);
  for (let k = 0; k < 6; k++) tongue.push(...mid, ...edge(k / 6 * Math.PI), ...edge((k + 1) / 6 * Math.PI));
  parts.push({geometry: facing(T, tongue, tongue.map((_, i) => i % 3 === 2 ? s : 0), new Array(tongue.length / 3 * 2).fill(0)), color: BLACK});
  // A run of four-cornered sections joined side to side, each side facing out from the section's middle.
  const extrude = (rings, quads) => {
    for (let j = 0; j + 1 < rings.length; j++) for (let e = 0; e < 4; e++) {
      const a = rings[j][e], b = rings[j][(e + 1) % 4], c = rings[j + 1][(e + 1) % 4], d = rings[j + 1][e];
      const mid = [0, 1, 2].map(i => (a[i] + b[i]) / 2), across = [0, 1, 2].map(i => b[i] - a[i]), along = [0, 1, 2].map(i => d[i] - a[i]);
      let n = unit([across[1] * along[2] - across[2] * along[1], across[2] * along[0] - across[0] * along[2], across[0] * along[1] - across[1] * along[0]]);
      const centre = [0, 1, 2].map(i => (rings[j][0][i] + rings[j][1][i] + rings[j][2][i] + rings[j][3][i]) / 4);
      if (n[0] * (mid[0] - centre[0]) + n[1] * (mid[1] - centre[1]) + n[2] * (mid[2] - centre[2]) < 0) n = n.map(x => -x);
      quads.push([[a, n], [b, n], [c, n], [d, n]]);
    }
    return quads;
  };
  // The vanes, sampled each millimetre over the flare, the far edge reaching down to its slope.
  const th = 1, vanes = [], from = st.cap + .1, j0 = st.vanes.findIndex(([r]) => r > from), [ra, ca] = st.vanes[j0 - 1], [rb, cb] = st.vanes[j0];
  const line = [[from, ca + (cb - ca) * (from - ra) / (rb - ra)], ...st.vanes.slice(j0), ...st.tips];
  const bend = r => {
    let j = 0; while (j + 2 < line.length && line[j + 1][0] < r) j++;
    const [r0, c0] = line[j], [r1, c1] = line[j + 1]; return c0 + (c1 - c0) * (r - r0) / (r1 - r0);
  };
  for (let v = 0; v < 9; v++) {
    let end = line.at(-1)[0];
    for (let r = dish.from; r < end; r += .05) if (r >= rimAt(dish, bend(r) + v * 40, half)) {end = r; break;}
    const radii = line.map(([r]) => r).filter(r => r < dish.from);
    for (let r = dish.from; r < end + .3; r += 1) radii.push(r);
    radii.push(end + .3);
    extrude(radii.map(r => {
      const c = bend(r) + v * 40, hw = (st.width - th) / 2 / r, a = mirror(c), w = s * hw, t = s * th / r;
      const flare = below(r, c + hw / DEG), deep = flare === null ? st.depth : Math.max(st.depth, flare + .4);
      const p = (ang, z) => [r * Math.sin(ang), r * Math.cos(ang), z];
      return [p(a - w, face), p(a - w + t, face), p(a + w + t, s * (HALF - deep)), p(a + w, s * (HALF - deep))];
    }), vanes);
  }
  parts.push({geometry: surface(T, vanes), color: BLACK});
  // The wires, a five-sided tube each, side by side across the path.
  const path = cable.path.map(([r, t, d]) => at(r, t, d)), wires = [];
  const tangent = k => {const p = path[Math.max(0, k - 1)], q = path[Math.min(path.length - 1, k + 1)]; return unit([0, 1, 2].map(i => q[i] - p[i]));};
  for (let i = 0; i < cable.wires; i++) {
    const offset = (i - (cable.wires - 1) / 2) * cable.pitch, rings = path.map((p, k) => {
      const tan = tangent(k), side = unit([-tan[1], tan[0], 0]), up = unit([tan[1] * side[2] - tan[2] * side[1], tan[2] * side[0] - tan[0] * side[2], tan[0] * side[1] - tan[1] * side[0]]);
      const middle = p.map((c, n) => c + side[n] * offset * cable.path[k][3]);
      return Array.from({length: 5}, (_, f) => {
        const phi = f / 5 * TAU, n = [0, 1, 2].map(m => Math.cos(phi) * side[m] + Math.sin(phi) * up[m]);
        return [middle.map((c, m) => c + n[m] * cable.wire / 2), n];
      });
    });
    for (let k = 0; k + 1 < rings.length; k++) for (let f = 0; f < 5; f++)
      wires.push([rings[k][f], rings[k][(f + 1) % 5], rings[k + 1][(f + 1) % 5], rings[k + 1][f]]);
  }
  parts.push({geometry: surface(T, wires), color: WIRE});
  // The shelf under them, from the middle of the vane's slope out past the wires' far side.
  const along = r => {
    let k = 0; while (k + 2 < cable.path.length && cable.path[k + 1][0] < r) k++;
    const [r0, t0, , w0] = cable.path[k], [r1, t1, , w1] = cable.path[k + 1], f = (r - r0) / (r1 - r0);
    return [t0 + (t1 - t0) * f, w0 + (w1 - w0) * f];
  };
  const [from0, to0, top, thick] = cable.shelf, shelf = [], count = Math.ceil((to0 - from0) / 1.5);
  extrude(Array.from({length: count + 1}, (_, k) => {
    const r = from0 + (to0 - from0) * k / count, [t, spread] = along(r), c = bend(r) + cable.vane * 40, hw = (st.width - th) / 2 / r / DEG;
    const inner = c - .2 * hw, outer = t + ((cable.wires - 1) / 2 * cable.pitch * spread + cable.wire / 2 + .25) / r / DEG;
    return [at(r, inner, top), at(r, outer, top), at(r, outer, top + thick), at(r, inner, top + thick)];
  }), shelf);
  // The clips: a block each across the wires' far side, along their run there.
  const [length, width, clipTop, clipFoot] = cable.clip;
  for (const [r, t] of cable.clips) {
    const ahead = at(r + .5, along(r + .5)[0], 0), behind = at(r - .5, along(r - .5)[0], 0), dir = unit([ahead[0] - behind[0], ahead[1] - behind[1]]), side = [-dir[1], dir[0]];
    const middle = at(r, t, 0), corner = (u, w, d) => [middle[0] + dir[0] * u + side[0] * w, middle[1] + dir[1] * u + side[1] * w, s * (HALF - d)];
    const ends = [-length / 2, length / 2].map(u => [corner(u, -width / 2, clipTop), corner(u, width / 2, clipTop), corner(u, width / 2, clipFoot), corner(u, -width / 2, clipFoot)]);
    extrude(ends, shelf);
    ends.forEach((end, k) => {const n = [dir[0] * (2 * k - 1), dir[1] * (2 * k - 1), 0]; shelf.push(end.map(p => [p, n]));});
  }
  parts.push({geometry: surface(T, shelf), color: BLACK});
  // The slot in the flare the wires dive into, a dark patch just over the slope.
  const [near, far, first, last] = cable.slot, slot = [], cell = (i, j) => {
    const r = near + (far - near) * i / 3, t = first + (last - first) * j / 4, rim = rimAt(dish, t, half), u = Math.min(1, (r - dish.from) / (rim - dish.from));
    const [nr, nz] = unit([-dish.depth * dish.curve * (1 - u) ** (dish.curve - 1) / (rim - dish.from), 1]), a = mirror(t);
    return [at(r, t, below(r, t) - .06), [nr * Math.sin(a), nr * Math.cos(a), s * nz]];
  };
  for (let i = 0; i < 3; i++) for (let j = 0; j < 4; j++) slot.push([cell(i, j), cell(i + 1, j), cell(i + 1, j + 1), cell(i, j + 1)]);
  parts.push({geometry: surface(T, slot), color: SHADOW});
  return parts;
}

// The light: loops and their lips, hub rings, the light bars in the side
// pockets (each sampling its loop at its own angle) and the RX's hub rim and
// side plates (sampling its hub ring, the light that fills its impeller).
function tracedLights(T, kind, hubFace) {
  const parts = [], rowOf = (f, rows) => f > 0 ? rows[0] : rows[1], cap = hubFace;
  for (const f of [1, -1]) {
    const {loop: band, dish} = kind.faces[f === hubFace ? 'cap' : 'stator'];
    if (!band) continue;
    const row = rowOf(f, [0, 1]), deep = HALF - dish.depth;
    parts.push({geometry: loop(T, {r0: band[0], r1: band[1], z0: f * (deep + .02), z1: f * (deep + .02), row, normal: f})});
    parts.push({geometry: loop(T, {r0: band[0] - .15, r1: band[0] - .15, z0: f * deep, z1: f * (deep - 2.5), row, normal: 'in'})});
  }
  const hub = kind.hub, ringRow = kind.model === 'QX' ? rowOf(cap, [2, 3]) : 2, z = cap * (CAP + .03);
  const [r0, r1] = hub.ring ?? hub.rim;
  parts.push({geometry: loop(T, {r0, r1, z0: z, z1: z, row: ringRow, normal: cap, segments: 48})});
  if (hub.rim) parts.push({geometry: loop(T, {r0: hub.r + .05, r1: hub.r + .05, z0: cap * CAP, z1: cap * (CAP - 3), row: 2, normal: 'out', segments: 48})});
  if (kind.stator.ring) {
    const [q0, q1] = kind.stator.ring, zs = -cap * (HALF + .03);
    parts.push({geometry: loop(T, {r0: q0, r1: q1, z0: zs, z1: zs, row: rowOf(-cap, [2, 3]), normal: -cap, segments: 48})});
  }
  const u = (x, y) => wrap(Math.atan2(x, y)) / TAU;
  if (kind.side.bars) for (const side of [1, -1]) for (const {z: bz, row} of kind.side.bars) {
    const x = side * (60 - kind.side.pocket.depth + .05), [len, w] = kind.side.bar, v = (row + .5) / LIGHT_ROWS;
    const g = new T.ShapeGeometry(new T.Shape(roundedRect(0, 0, len, w, w, 6).map(([a, b]) => new T.Vector2(a, b)))), p = g.attributes.position;
    const pos = [], nor = [], uv = [];
    for (const i of g.index.array) {const y = side * p.getX(i), zz = bz + p.getY(i); pos.push(x, y, zz); nor.push(side, 0, 0); uv.push(u(x, y), v);}
    parts.push({geometry: facing(T, pos, nor, uv)});
  }
  // The RX's plates: each its own outline, bulging in the middle and lying on
  // the channel's floor elsewhere; each point samples the hub's ring at its
  // own angle round the fan.
  if (kind.side.plate) {
    const v = (kind.side.plate.row + .5) / LIGHT_ROWS, flat = plateFlat(T, kind.side);
    for (const side of [1, -1]) {
      const pos = [], nor = [], uv = [];
      for (const [y, z] of flat) {
        const x = side * (60 + plateOut(kind.side, y)), slope = (plateOut(kind.side, y + .01) - plateOut(kind.side, y - .01)) / .02;
        pos.push(x, y, z); nor.push(...unit([side, -slope, 0])); uv.push(u(x, y), v);
      }
      parts.push({geometry: facing(T, pos, nor, uv)});
    }
  }
  return mergeGeometries(T, parts);
}

// Blades from a planform traced straight on from the cap face: at each radius
// the blade's centre and angular width, the edge that leads the rotation on
// the intake side, cambered and reaching `depth` along the axis (root to tip).
function tracedBlades(T, kind, variant) {
  const {count, trace, depth, shift, rows} = kind.blades, {exit, hubFace} = variant, U = rows ? trace.length - 1 : 12, V = 5, parts = [];
  const r0 = trace[0][0], r1 = rows ? kind.blades.tip : trace.at(-1)[0];
  const at = r => {
    let j = 0; while (j + 2 < trace.length && trace[j + 1][0] < r) j++;
    const [ra, ca, wa] = trace[j], [rb, cb, wb] = trace[j + 1], t = Math.min(1, Math.max(0, (r - ra) / (rb - ra)));
    return [ca + (cb - ca) * t, wa + (wb - wa) * t];
  };
  for (let b = 0; b < count; b++) {
    const pos = [], index = [];
    for (let i = 0; i <= U; i++) {
      const t = rows ? Math.min(1, (trace[i][0] - r0) / (r1 - r0)) : i / U, r = rows ? trace[i][0] : r0 + (r1 - r0) * t;
      const [c, w] = at(r), h = depth[0] + (depth[1] - depth[0]) * t;
      for (let j = 0; j <= V; j++) {
        const sj = j / V, a = hubFace * (b * 360 / count + c + (sj - .5) * w) * DEG;
        pos.push(r * Math.sin(a), r * Math.cos(a), hubFace * shift - exit * (.5 - sj) * h - exit * 4 * sj * (1 - sj) * h * .16);
      }
    }
    for (let i = 0; i < U; i++) for (let j = 0; j < V; j++) {const a = i * (V + 1) + j, c = a + V + 1; index.push(a, c, a + 1, a + 1, c, c + 1);}
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(pos, 3)); g.setIndex(index); g.computeVertexNormals();
    parts.push({geometry: g});
  }
  return mergeGeometries(T, parts);
}
// The rotor's hub: its body, the cap on the face the air enters by and the
// logo printed on it, in the cap's own colours. With the first drawing's
// lights (an LX140's) the cap reaches out to that drawing's hub ring, which
// stands outside the real one.
function tracedHub(T, kind, hubFace) {
  const hub = kind.hub, length = CAP + HALF - 4, body = new T.CylinderGeometry(hub.r, hub.r, length, 48, 1, true);
  body.rotateX(Math.PI / 2); body.translate(0, 0, hubFace * (CAP - length / 2));
  const reach = kind.lights === 'drawn' ? kind.size * FAN_MODELS[kind.model].hub - .6 : hub.cap;
  const cap = new T.CircleGeometry(reach, 48), logo = sails(T, hub.logo[0]).translate(0, hub.logo[1], 0);
  if (hubFace < 0) {cap.rotateY(Math.PI); logo.rotateY(Math.PI);}
  return mergeGeometries(T, [{geometry: body, color: hub.color}, {geometry: cap.translate(0, 0, hubFace * CAP), color: hub.color},
    {geometry: logo.translate(0, 0, hubFace * (CAP + .02)), color: hub.print}]);
}

// The RX's blades carry its hub's light out to their tips: brightest near the
// hub, under half at the tip, through the same texture and knee. Its impeller
// is its lit surface (Corsair 01 lit: it glows nearly as bright as the rim
// near the hub), so it glows more than a QX's or LX's blades.
function hubLitBladeMaterial(T, uniforms) {
  const material = new T.MeshStandardMaterial({color: 0xa9b0b7, roughness: .46, metalness: 0, side: T.DoubleSide});
  material.onBeforeCompile = shader => {
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = shader.vertexShader.replace('#include <common>', '#include <common>\nvarying vec2 vRotor;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvRotor = position.xy;');
    shader.fragmentShader = shader.fragmentShader.replace('#include <common>', `#include <common>
uniform sampler2D uLight; uniform float uRotor, uHub, uTip, uGlow; varying vec2 vRotor;`)
      .replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
{
  float r = length(vRotor), u = fract((atan(vRotor.x, vRotor.y) - uRotor) / 6.28318530718);
  vec3 hub = max(texture2D(uLight, vec2(u, .625)).rgb, texture2D(uLight, vec2(u, .875)).rgb);
  totalEmissiveRadiance += hub * (2.2 - 1.2 * smoothstep(uHub, uTip, r)) * uGlow;
}`);
  };
  return material;
}

function setTracedVariant(T, view, variant) {
  const kind = view.kind, name = Object.keys(FAN_KINDS).find(k => FAN_KINDS[k] === kind), h = variant.hubFace;
  view.frame.geometry = cached(T, `traced:${name}:frame:${h}`, () => tracedFrame(T, kind, h));
  // An LX140 keeps the first drawing's lights: the very geometry drawnFan gives an LX140.
  view.lights.geometry = kind.lights === 'drawn' ? cached(T, `light:${kind.size}:${kind.model}`, () => lightGeometry(T, kind.size, kind.model))
    : cached(T, `traced:${name}:light:${h}`, () => tracedLights(T, kind, h));
  view.blades.geometry = cached(T, `traced:${name}:blades:${variant.exit}:${h}`, () => tracedBlades(T, kind, variant));
  view.hub.geometry = cached(T, `traced:${name}:hub:${h}`, () => tracedHub(T, kind, h));
}

// A fan from its kind alone, without the case's mount table (CASE_MOUNTS):
// spec = {kind: 'QX' | 'RX' | 'LX' | 'LXR' | 'FAN', size: 120 (or 140 or 200 for the QX,
// the LX and a plain fan, FAN_SIZES: the LX140 its own trace, the others drawn from FAN_MODELS'
// proportions as the twelve fans' QX140s are), ledCount (checked against the kind's; a
// plain fan's, 1 or more, is its own: it has as many as it has), id,
// name, channel, rings}, pose as createCaseFan takes it (layout units for the
// position, degrees, airflow -1, 0 or 1). `rings`, one {start, turn} for each
// of the kind's rings in its segments' order, says where each ring's first LED
// sits and which way it runs (see ringPlan); until test colours on the real
// fan have been seen by eye, leave it out: every ring then starts at local +Y and runs
// clockwise seen from F. Returns the same view createCaseFan does, for
// paintCaseFan, setCaseFanPose, setFanPower and the motion code.
export function createFan(T, spec, pose) {
  const size = spec.size ?? 120, kind = FAN_KINDS[`${spec.kind}${size}`];
  if (!kind && !(FAN_MODELS[spec.kind] && FAN_SIZES.includes(size))) throw new Error(`No model of a ${spec.kind}${size}`);
  if (!kind && !FAN_MODELS[spec.kind].segments && !(Number.isInteger(spec.ledCount) && spec.ledCount > 0))
    throw new Error(`A ${spec.kind}${size} has as many lights as it has: say how many (ledCount)`);
  const segments = kind ? kind.segments : FAN_MODELS[spec.kind].segments ?? plainSegments(spec.ledCount);
  const ledCount = segments.reduce((n, [, count]) => n + count, 0);
  if (spec.ledCount !== undefined && spec.ledCount !== ledCount) throw new Error(`A ${spec.kind}${size} has ${ledCount} lights, not ${spec.ledCount}`);
  const rings = segments.map((_, i) => {
    const r = spec.rings?.[i] ?? {start: 0, turn: 1};
    if (!Number.isFinite(r.start) || (r.turn !== 1 && r.turn !== -1)) throw new Error('A ring needs a start in degrees and a turn of 1 or -1');
    return {start: r.start, turn: r.turn};
  });
  const fan = {id: spec.id ?? `${spec.kind}${size}`, model: kind ? kind.model : spec.kind, channel: spec.channel ?? 0, led_count: ledCount, name: spec.name};
  const mount = {size, location: spec.location ?? '', xCover: false};
  if (!kind) {
    const view = drawnFan(T, fan, mount, pose, rings);
    view.root.name = spec.name ?? `${spec.kind}${size}`;          // named as a traced one is
    return view;
  }
  return tracedFan(T, fan, mount, kind, pose, rings, spec.name ?? `${spec.kind}${size}`);
}

// A fan drawn from a traced kind. Without `rings` its lights keep the twelve
// fans' own places round the fan (ledAngle), as a case fan's do.
function tracedFan(T, fan, mount, kind, pose, rings, name = `Fan ${fan.channel} · ${mount.location}`) {
  const size = kind.size, segments = kind.segments, ledCount = fan.led_count;
  const k = kit(T), root = new T.Group();
  root.name = name; root.userData.fanId = fan.id;
  const data = new Uint8Array(LIGHT_TEXELS * LIGHT_ROWS * 4);
  const texture = new T.DataTexture(data, LIGHT_TEXELS, LIGHT_ROWS, T.RGBAFormat, T.UnsignedByteType);
  Object.assign(texture, {colorSpace: T.SRGBColorSpace, wrapS: T.RepeatWrapping, wrapT: T.ClampToEdgeWrapping, magFilter: T.LinearFilter, minFilter: T.LinearFilter, needsUpdate: true});
  const lights = new T.Mesh(undefined,
    new T.MeshStandardMaterial({color: 0x15181c, roughness: .32, metalness: 0, emissive: 0xffffff, emissiveMap: texture, emissiveIntensity: 0, side: T.DoubleSide}));
  lights.name = 'Light loops';
  // The blades catch the loops' light between these radii; with the first
  // drawing's lights, between the ones that drawing's blades use.
  const glow = kind.lights === 'drawn' ? [size * FAN_MODELS[kind.model].hub, radii(size).tip] : [kind.hub.r, kind.blades.tip];
  const uniforms = {uLight: {value: texture}, uRotor: {value: 0}, uHub: {value: glow[0]}, uTip: {value: glow[1]}, uGlow: {value: 0}};
  const material = kind.model === 'RX' ? hubLitBladeMaterial(T, uniforms) : bladeMaterial(T, uniforms);
  const frame = new T.Mesh(undefined, k.frame), rotor = new T.Group(), blades = new T.Mesh(undefined, material), hub = new T.Mesh(undefined, k.print);
  frame.name = 'Fan frame'; rotor.name = 'Fan rotor'; blades.name = 'Fan blades'; hub.name = 'Fan hub';
  for (const mesh of [frame, blades, hub]) {mesh.castShadow = true; mesh.receiveShadow = true;}
  rotor.add(blades, hub);
  const pick = new T.Mesh(cached(T, `pick:${size}`, () => new T.BoxGeometry(size, size, FAN_DEPTH)), k.pick);
  root.add(frame, lights, rotor, pick);
  const view = {root, frame, lights, rotor, blades, hub, pick, fan, mount, size, kind, pose: null, exit: 0, spin: 1,
    segments, ledCount, light: {data, texture, uniforms}, average: [0, 0, 0], live: false, power: 1};
  if (rings) view.rings = rings;
  setCaseFanPose(T, view, pose);
  return view;
}
