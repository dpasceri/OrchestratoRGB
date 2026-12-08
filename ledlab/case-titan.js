/**
 * The Corsair iCUE LINK TITAN 360 liquid cooler: its
 * pump head with the round-screen cap on it, its 360 mm radiator, and a
 * sleeved tube to join them once both stand in a case. The hub calls it
 * "iCUE LINK TITAN 360" (kind 17, model 2) with 20 lights, and 24 more for its
 * screen cap (kind 6); Corsair's program calls it "iCUE LINK TITAN 360 QX LCD";
 * the screen's own USB name is "iCUE LINK AIO LCD Screen Module". Corsair sells
 * that pump, radiator and cap together as the iCUE LINK TITAN 360 RX LCD
 * (CW-9061023-WW, black), and the cap alone as the iCUE LINK AIO LCD Screen
 * Module (CW-9061011-WW, black), which replaces the plain cap. Black only.
 * The fans are not drawn (case-fans.js has them). The
 * screen and the lights are shapes only: nothing is drawn on the screen and no
 * light is lit here.
 *
 * Units: millimetres. The head's frame: the origin is the middle of the cold
 * plate's contact face, +Y up out of the processor through the cap, +X toward
 * the side the tubes leave from, -Z the face with the two sockets (USB-C on
 * the collar, the iCUE LINK socket under it). The tubes leave through two 90°
 * swivel elbows low on the +X face, 26.9 mm apart in Z; as shipped their
 * outlets point +Y, so the tubes rise past the cap. The cap and the collar
 * sit 7.6 mm toward -X of the cold plate's middle: the body overhangs the
 * plate on the side away from the tubes. The radiator's frame: the origin is
 * the middle of its box, +X along its length toward the end tank the tubes
 * leave from, +Y out of the face they leave from (a face the fans screw to),
 * Z across its width (right-handed: seen from the tube end with that face up,
 * +Z is on the left); the fill plug sits toward -Z, on the right.
 *
 * Sources (all Corsair's unless named):
 * - Product pages: CW-9061023-WW (2.1-inch 480 x 480 IPS screen, "44
 *   individually addressable RGB LEDs on the pump and cap", 450 mm tubes);
 *   CW-9061011-WW (the cap alone: 2.1-inch 480 x 480 IPS, 600 cd/m², 30
 *   frames a second; it gives no LED count); CW-9061018-WW (the TITAN 360 RX
 *   RGB: "20 individually addressable RGB LEDs around the pump", radiator
 *   396 x 120 x 27 mm). The cap's 24 is retailers' listings of CW-9061011-WW
 *   ("encircled by 24" LEDs), and Corsair's 44 less the pump's 20. KitGuru's
 *   and overclocking.com's reviews: pump 78 x 78 x 69 mm with the plain cap,
 *   copper plate 55 mm. Corsair's store listings, units not stated: the plain
 *   cap kit 78 x 78 x 30 (the white CW-8960116; the black one's lists no
 *   height), the screen cap 75 x 75 x 36 (the drawings show its foot as wide
 *   as the 78 mm collar, narrowing to 76 at its rim).
 * - The quick start guide's side view of the head with the screen cap, its
 *   socket face square on (2160 px render), scaled to the 78 mm width: 4.79
 *   px/mm. Traced from it: every height and step of the body (copper, base,
 *   the bracket's ring, lower body and its band, shoulder, collar, cap, top),
 *   the body's overhang, both sockets' places and sizes, and the elbow, neck
 *   and ferrule in profile. At that scale the head is 75.6 mm high, which is
 *   the published 69 mm plus the screen cap's 6 mm over the plain cap; the
 *   copper comes out 56 mm (55 published).
 * - The guide's top view of the head between its AMD and Intel brackets
 *   (2160 px): 5.21 px/mm from the brackets' screws at the sockets' 54 and
 *   78 mm spacings, at which the head would be 79.4 mm, so 5.31 from
 *   Corsair's 78 mm is used for the head. Traced from it: the outline
 *   (a rounded square, corners a third of its width), the cold plate's offset
 *   (7.4 mm, 7.6 on the side view), the elbows' spacing (26.4 to 26.9 mm by
 *   the two scales; 26.9 is drawn, which Tech4Gamers' straight-down photo of
 *   the tubes' face gives too when scaled by its ferrules) and how far they
 *   stand out, the tubes' 11.5 mm width, and the AMD bracket's outline, which
 *   is the one drawn (for an AM4 board).
 * - The cap from above: Corsair's photograph of the module (1796 px) and the
 *   guide's line drawing (2160 px), both scaled to the 78 mm width: the
 *   screen's visible round (53.7 mm; the picture is drawn 53.3, the size of
 *   2.1-inch 480 x 480 round panels), the dark bezel, the lit ring round it,
 *   the frosted top and the clear rim. Corsair's angled renders of the head
 *   with and without its cap and of the module alone show how those stand:
 *   rim proud, top dished into a round well, ring on the well's wall.
 * - Tech4Gamers' photographs of a black TITAN 360 RX RGB: the elbows' flat end
 *   caps with their parting line, the ferrules' Y knurl, the port face's
 *   small step under the collar, the bracket's place over the base; the
 *   radiator's fan face, rectified to its 396 x 120 mm corners (5 px/mm):
 *   both end tanks, the fin field's 12 flat tubes 8.67 mm apart, the rail
 *   strips and their tabs, the fan holes, the two tube ferrules and the fill
 *   plug; its end tank from the tube end, for which side the plug is on.
 * - Corsair's rear render: the copper plate's eight screws.
 *
 * Estimates: the rim's and the well's depths (1 mm and 2.5 mm), how far the
 * lower body steps in on the ±Z faces (1.5 mm), the bracket's thickness and
 * how its hidden inner edges meet the ring, the radiator's ferrule height
 * and its ports' places to about 2 mm, the bracket screws' heads, and the
 * knurl's, braid's and fins' fine patterns (textures, not traced). Not
 * drawn: the radiator's side logos and labels, the paste on the copper, the
 * cap's latches (hidden), the openings in the bracket's ring, the cables.
 *
 * Pure geometry: three.js comes in as T; no DOM, network, storage or hardware.
 */
import { mergeGeometries, yLattice } from './case-model.js';

export const TITAN_INFO = Object.freeze({
  model: 'Corsair iCUE LINK TITAN 360',
  kind: 'Liquid CPU cooler · Corsair',
  about: 'An all-in-one liquid cooler: a pump on the processor with a round 2.1-inch screen in its cap, '
    + 'a 360 mm radiator for three 120 mm fans, and two 450 mm sleeved tubes between them. '
    + 'The pump and the cap are lit, and everything is wired through Corsair\'s iCUE LINK hub.',
});

// Sizes in mm. Corsair's: the pump's 78 x 78 (69 high with the plain cap),
// the radiator, the tubes' length, the fans' pitch and holes. The model's: the
// pump's 75.6 with the screen cap (69 plus the 6 by which that cap is
// taller), the copper's 56 (55 published) and the tubes' 11.5 thickness.
export const TITAN_DIMENSIONS = Object.freeze({
  pump: Object.freeze({width: 78, depth: 78, height: 75.6, heightPlainCap: 69}),
  coldPlate: 56,
  radiator: Object.freeze({length: 396, width: 120, thickness: 27}),
  tube: Object.freeze({outer: 11.5, length: 450}),
  fanPitch: 120, fanHoles: 105,
});

// ---- the head --------------------------------------------------------------
// The cap's and the collar's middle, from the cold plate's middle.
const CX = -7.6;
// Rounded rectangles in plan as [x0, x1, z0, z1, corner]. The collar and the
// cap's foot are 78 mm with corners a third of that; the lower body steps in
// 6 mm on -X (side view) and an estimated 1.5 mm on ±Z, flush on the tube side.
const COLLAR = [CX - 39, CX + 39, -39, 39, 26];
const LOWER = [-40.6, 31.3, -37.5, 37.5, 23], BAND = [-40, 31.3, -37, 37, 22.5];
// The thin ring the bracket hooks into (1.4 mm high, 2.8 mm in from the
// base's edge, with small openings for the bracket's tabs that are not
// drawn), the black base under it and the copper plate, all square on the
// cold plate.
const RING = [-28.2, 28.2, -28.2, 28.2, 5], BASE = [-31, 31, -31, 31, 6], COPPER = [-28, 28, -28, 28, 3.5];
// Heights, up from the contact face.
const H = {copper: 2.8, base: 7.8, ring: 9.2, band: 15.2, lower: 25.3, collar: 30.1, cap: 42.6, skirt: 74, rim: 75.6, top: 74.6, well: 74, bezel: 72.1};
// The top's rounds: the plateau's edge into the well, the lit ring down the
// well's wall [foot, top], and the screen's picture (radii).
const WELL = {edge: 31.7, ring: [28.2, 30.35], screen: 26.65};
// The cap's clear rim, in from the cap's foot and up: [inset, y].
const RIM = [[1, H.skirt], [1.12, 74.75], [1.45, 75.25], [2, 75.55], [2.3, H.rim], [2.6, 75.55], [2.85, 75.3], [3, 74.95], [3.1, H.top]];
// The two sockets on the -Z face: [x, y, width, height].
const USB_C = [-7.85, 33.2, 9.7, 3.6], LINK = [-7.7, 21.1, 19.5, 7.9];
// The elbows: the stub's axis on the +X face and its Z; along the stub from
// the face, the swivel nut [radius, length] and the elbow's body [radius,
// end]; the outlet's place along the stub, its neck [radius, from, to] and
// the knurled ferrule [radius, from, to] (heights over the stub's axis).
const ELBOW = {x: 31.3, y: 22.2, z: [-13.45, 13.45], nut: [8.25, 1.8], body: [6.9, 16.4], outlet: 8.6, neck: [5.5, 5, 9.1], ferrule: [8.15, 9.1, 22.5]};
// The copper's eight screws, [x, z].
const PLATE_SCREWS = [[-21.3, -21.3], [0, -24.9], [21.3, -21.3], [24.9, 0], [21.3, 21.3], [0, 24.9], [-21.3, 21.3], [-24.9, 0]];
// The AMD AM5/AM4 bracket, traced from the guide's top view at 5.21 px/mm:
// one half of its outline, [u, v]: u across from its notch, v from its screws
// toward the pump. Two of them slide in over the base from ±Z, their screws at
// the socket's 54 x 90 mm; their inner edges hook into the ring, hidden.
const BRACKET_HALF = [[0, 17.3], [1.5, 17.7], [2.5, 18.7], [2.81, 20.9], [24.1, 20.9], [24.1, 31.5], [26.2, 34.5], [29.7, 35.3], [29.7, 43.8],
  [30.4, 44.5], [32.2, 44.5], [32.9, 43.8], [32.9, -1.5], [32.4, -3.6], [31.1, -4.8], [29.4, -5], [24.3, -5], [22.3, -4.6], [21.1, -3.3], [20.8, -1.5],
  [20.8, 9.2], [20.4, 10.1], [19.4, 10.6], [0, 10.6]];
const BRACKET = {screws: [27, 45], y: [7.9, 9.1], head: [3.6, 2.6], shank: [1.5, -6]};

// What the screen is, for what shows a picture on it. Its glass is `screen` in
// createTitanPump's result: a disc facing +Y whose UVs run 0 to 1 across the
// picture, u toward +X (the tubes' side) and v toward -Z (the sockets' side),
// which is the picture's up in Corsair's photographs with the tubes leaving
// to the right. iCUE can turn the picture; this module does not.
export const TITAN_SCREEN = Object.freeze({
  visibleDiameter: 2 * WELL.screen, bezelDiameter: 2 * WELL.ring[0], panel: '2.1-inch round IPS', resolution: Object.freeze([480, 480]),
  brightness: 600, framesPerSecond: 30, centre: Object.freeze([CX, H.bezel, 0]), normal: Object.freeze([0, 1, 0]),
  up: Object.freeze([0, 0, -1]), right: Object.freeze([1, 0, 0]),
});

// The lit parts, each its own mesh in `lights`. `count` is what the hub
// reports for its group; which group lights which part comes from Corsair's
// wording and how the parts are built, not from a real one seen lit. Which
// light is where in a group is not known until test colours have been seen
// on a real one. Each lit mesh has u running once round the head, anticlockwise
// seen from above, starting on the +X side: a place, not a light order.
export const TITAN_LIGHTS = Object.freeze([
  Object.freeze({name: 'ring', mesh: 'TITAN · Screen ring light', group: 'cap', count: 24,
    about: 'The ring of light on the well\'s wall round the screen: the cap\'s 24 LEDs, as retailers list the cap (Corsair\'s 44 for pump and cap, less the pump\'s 20). v runs from its foot to its top.'}),
  Object.freeze({name: 'skirt', mesh: 'TITAN · Cap side light', group: 'cooler', count: 20,
    about: 'The cap\'s translucent sides. The pump\'s own 20 LEDs ("around the pump") light a frosted block under the cap, inside these sides: most likely theirs, not confirmed. u by distance round the outline, v from the foot to the top.'}),
  Object.freeze({name: 'top', mesh: 'TITAN · Cap top light', group: null, count: null,
    about: 'The frosted top between the clear rim and the well. Which group lights it is not known: it lies between the pump\'s LEDs below and the screen\'s ring. v runs from the well\'s edge to the rim.'}),
]);

const TAU = Math.PI * 2, N = 96;
// Signed distance from a rounded rectangle [x0, x1, z0, z1, r] in plan.
function rectDistance([x0, x1, z0, z1, r], x, z) {
  const qx = Math.abs(x - (x0 + x1) / 2) - (x1 - x0) / 2 + r, qz = Math.abs(z - (z0 + z1) / 2) - (z1 - z0) / 2 + r;
  return Math.hypot(Math.max(qx, 0), Math.max(qz, 0)) + Math.min(Math.max(qx, qz), 0) - r;
}
const inset = ([x0, x1, z0, z1, r], d) => [x0 + d, x1 - d, z0 + d, z1 - d, Math.max(.2, r - d)];
// An outline as N + 1 points [x, z] where rays from (cx, 0) at N even angles
// cross it, anticlockwise seen from above from +X; the last repeats the
// first. Every outline sampled so lines up with every other, ring to ring.
function rayOutline(rect, cx = CX) {
  return Array.from({length: N + 1}, (_, i) => {
    const a = i % N * TAU / N, dx = Math.cos(a), dz = -Math.sin(a);
    let lo = 0, hi = 200;
    for (let k = 0; k < 40; k++) {const t = (lo + hi) / 2; if (rectDistance(rect, cx + dx * t, dz * t) < 0) lo = t; else hi = t;}
    return [cx + dx * lo, dz * lo];
  });
}
const circle = (r, cx = CX) => Array.from({length: N + 1}, (_, i) => {const a = i % N * TAU / N; return [cx + r * Math.cos(a), -r * Math.sin(a)];});
// u for each point: the distance along the outline over its length.
function along(points) {
  const s = [0];
  for (let i = 1; i < points.length; i++) s.push(s[i - 1] + Math.hypot(points[i][0] - points[i - 1][0], points[i][1] - points[i - 1][1]));
  return s.map(v => v / s.at(-1));
}
// A surface through rings of equal length, each {points, y, v}: quads between
// neighbours. A ring under the next faces out; at one height an outer ring
// before an inner one faces up, an inner before an outer faces down. Shaded
// smooth within, so each crease is its own call. u by distance round each
// ring, or by angle (`angle`).
function rings(T, list, {angle = false} = {}) {
  const m = list[0].points.length, position = [], uv = [], index = [];
  for (const ring of list) {
    const u = angle ? ring.points.map((_, i) => i / (m - 1)) : along(ring.points);
    ring.points.forEach(([x, z], i) => {position.push(x, ring.y, z); uv.push(u[i], ring.v ?? 0);});
  }
  for (let r = 0; r < list.length - 1; r++) for (let i = 0; i < m - 1; i++) {const a = r * m + i; index.push(a, a + 1, a + m + 1, a, a + m + 1, a + m);}
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.Float32BufferAttribute(position, 3)); g.setAttribute('uv', new T.Float32BufferAttribute(uv, 2));
  g.setIndex(index); g.computeVertexNormals();
  return g;
}
// A flat face filling an outline from (cx, 0), facing up or down.
function fill(T, points, y, up, cx = CX) {
  const position = [cx, y, 0], index = [];
  points.forEach(([x, z]) => position.push(x, y, z));
  for (let i = 1; i < points.length; i++) index.push(0, up ? i : i + 1, up ? i + 1 : i);
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(position, 3));
  g.setIndex(index); g.computeVertexNormals();
  return g;
}
// A rounded rectangle as a Shape, centred, w x h, corner r.
function rounded(T, w, h, r) {
  const shape = new T.Shape(), x = -w / 2, y = -h / 2;
  shape.moveTo(x + r, y); shape.lineTo(x + w - r, y); shape.absarc(x + w - r, y + r, r, -Math.PI / 2, 0, false); shape.lineTo(x + w, y + h - r);
  shape.absarc(x + w - r, y + h - r, r, 0, Math.PI / 2, false); shape.lineTo(x + r, y + h); shape.absarc(x + r, y + h - r, r, Math.PI / 2, Math.PI, false);
  shape.lineTo(x, y + r); shape.absarc(x + r, y + r, r, Math.PI, Math.PI * 1.5, false);
  return shape;
}
// A part made in its own x–y plane (facing its +z) put in place: its x, y
// and z along U, V and W, at `at`. A mirrored basis keeps its normals right
// but turns its triangles inside out, so their corners are swapped back.
function place(T, g, U, V, W, at = [0, 0, 0]) {
  const basis = new T.Matrix4().makeBasis(new T.Vector3(...U), new T.Vector3(...V), new T.Vector3(...W)).setPosition(...at);
  g.applyMatrix4(basis);
  if (basis.determinant() > 0) return g;
  const flat = g.index ? g.toNonIndexed() : g;
  for (const {array, itemSize, count} of Object.values(flat.attributes)) for (let i = 0; i < count; i += 3) for (let c = 0; c < itemSize; c++) {
    const b = (i + 1) * itemSize + c, d = (i + 2) * itemSize + c;
    [array[b], array[d]] = [array[d], array[b]];
  }
  return flat;
}
// A flat shape on a face: centred at `at`, facing `n`, its y along `up`.
const onFace = (T, g, at, n, up) => place(T, g, new T.Vector3(...up).cross(new T.Vector3(...n)).toArray(), up, n, at);
// Grey-level tiles as repeating textures; value(x, y) in 0..1 over the tile.
function tile(T, w, h, value, {anisotropy = 4, srgb = false} = {}) {
  const data = new Uint8Array(w * h * 4);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) data.fill(Math.round(255 * Math.min(1, Math.max(0, value((x + .5) / w, (y + .5) / h)))), (y * w + x) * 4, (y * w + x) * 4 + 3);
  for (let i = 3; i < data.length; i += 4) data[i] = 255;
  const t = new T.DataTexture(data, w, h, T.RGBAFormat, T.UnsignedByteType);
  Object.assign(t, {wrapS: T.RepeatWrapping, wrapT: T.RepeatWrapping, magFilter: T.LinearFilter, minFilter: T.LinearMipmapLinearFilter,
    generateMipmaps: true, anisotropy, needsUpdate: true});
  if (srgb) t.colorSpace = T.SRGBColorSpace;
  return t;
}
const smoothstep = (a, b, x) => {const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t);};
const material = (T, name, options) => {const m = new T.MeshStandardMaterial(options); m.name = name; return m;};

export function createTitanPump(T, {swivel = 0, bracket = 'amd'} = {}) {
  const root = new T.Group(); root.name = 'iCUE LINK TITAN 360 pump';
  root.userData = {units: 'mm', dimensions: TITAN_DIMENSIONS.pump, info: TITAN_INFO,
    accuracy: 'Traced from Corsair\'s straight-on guide drawings and photographs; the rim\'s and well\'s depths and the side steps are estimates'};
  const lin = hex => new T.Color(hex).toArray();
  const m = {
    body: material(T, 'Satin black plastic', {color: 0xffffff, vertexColors: true, roughness: .58, metalness: 0}),
    gloss: material(T, 'Gloss black', {color: 0xffffff, vertexColors: true, roughness: .28, metalness: .3}),
    knurl: material(T, 'Knurled black', {color: 0x1a1b1e, roughness: .5, metalness: .2}),
    copper: material(T, 'Copper', {color: 0xd08a5c, roughness: .32, metalness: 1}),
    metal: material(T, 'Steel and gold', {color: 0xffffff, vertexColors: true, roughness: .3, metalness: 1}),
  };
  // The ferrules' knurl: Corsair's interlocking Y lattice standing proud, as
  // Tech4Gamers' close-up shows it, about 14 Ys round; its exact relief is a
  // pattern, not traced.
  {
    const d = yLattice({length: .3, radius: .09}), map = tile(T, 48, 28, (x, y) => 1 - smoothstep(-.03, .03, d(x, y * .58)));
    map.repeat.set(14, 6.3); Object.assign(m.knurl, {bumpMap: map, bumpScale: 1.2});
  }
  const BODY = lin(0x141518), DARK = lin(0x050506), SLOTC = lin(0x0a0a0b), GLOSS = lin(0x0f1012), STEEL = lin(0xb4b8bc), GOLD = lin(0xc9a13a), RECESS = lin(0x1a1b1d);
  const batches = new Map(), put = (mat, geometry, color) => {if (!batches.has(mat)) batches.set(mat, []); batches.get(mat).push({geometry, color});};
  const ring = (rect, y) => ({points: rayOutline(rect), y});

  // ---- the body, from the copper up to the collar ----
  {
    const face = inset(COPPER, .5);
    put(m.copper, rings(T, [ring(face, 0), ring(COPPER, .5), ring(COPPER, H.copper)]));
    put(m.copper, fill(T, rayOutline(face), 0, false));
    // The black base: rounded underneath, a small round on top, its top meeting the ring.
    put(m.body, rings(T, [ring(COPPER, H.copper), ring(inset(BASE, 1), H.copper)]), BODY);
    put(m.body, rings(T, [[1, H.copper], [.3, H.copper + .3], [0, H.copper + 1], [0, H.base - .5], [.15, H.base - .15], [.5, H.base]]
      .map(([d, y]) => ring(inset(BASE, d), y))), BODY);
    put(m.body, rings(T, [ring(inset(BASE, .5), H.base), ring(RING, H.base)]), BODY);
    // The ring the bracket hooks into, dark, and the band's underside over it.
    put(m.body, rings(T, [ring(RING, H.base), ring(RING, H.ring)]), SLOTC);
    put(m.body, rings(T, [ring(RING, H.ring), ring(inset(BAND, 1.3), H.ring)]), BODY);
    // The band, its foot rounded; the seam under the lower body; its wall, the shoulder and the collar.
    put(m.body, rings(T, [[1.3, H.ring], [.55, H.ring + .3], [.18, H.ring + .7], [0, H.ring + 1.3], [0, H.band]].map(([d, y]) => ring(inset(BAND, d), y))), BODY);
    put(m.body, rings(T, [ring(BAND, H.band), ring(LOWER, H.band)]), DARK);
    put(m.body, rings(T, [ring(LOWER, H.band), ring(LOWER, H.lower)]), BODY);
    put(m.body, rings(T, [ring(LOWER, H.lower), ring(COLLAR, H.collar)]), BODY);
    put(m.body, rings(T, [ring(COLLAR, H.collar), ring(COLLAR, H.cap)]), BODY);
  }
  // ---- the sockets on the -Z face ----
  {
    const stadium = (w, h) => rounded(T, w, h, h / 2 - .01);
    const flat = (mat, shape, [x, y], z, color) => put(mat, onFace(T, new T.ShapeGeometry(shape, 8), [x, y, z], [0, 0, -1], [0, 1, 0]), color);
    const [ux, uy, uw, uh] = USB_C, wall = COLLAR[2];
    const rim = stadium(uw, uh); rim.holes.push(stadium(uw - .8, uh - .8));
    flat(m.metal, rim, [ux, uy], wall - .03, STEEL);
    flat(m.body, stadium(uw - .8, uh - .8), [ux, uy], wall - .02, DARK);
    flat(m.body, rounded(T, uw - 3.2, .7, .3), [ux, uy], wall - .04, RECESS);
    const [lx, ly, lw, lh] = LINK, face = LOWER[2], opening = () => rounded(T, lw - 3.7, lh - 2, 1.6);
    const frame = rounded(T, lw, lh, 2.2); frame.holes.push(opening());
    put(m.gloss, onFace(T, new T.ExtrudeGeometry(frame, {depth: .25, bevelEnabled: false, curveSegments: 6}), [lx, ly, face], [0, 0, -1], [0, 1, 0]), GLOSS);
    flat(m.body, opening(), [lx, ly], face - .02, DARK);
    flat(m.metal, rounded(T, 12.9, 1.2, .2), [lx, ly], face - .04, GOLD);
  }
  // ---- the copper's screws, flush in its face ----
  for (const [x, z] of PLATE_SCREWS) {
    put(m.metal, onFace(T, new T.CircleGeometry(2.2, 20), [x, -.02, z], [0, -1, 0], [0, 0, 1]), STEEL);
    const star = new T.Shape(Array.from({length: 12}, (_, k) => {const a = k * Math.PI / 6, r = k % 2 ? .55 : .95; return new T.Vector2(r * Math.cos(a), r * Math.sin(a));}));
    put(m.body, onFace(T, new T.ShapeGeometry(star), [x, -.04, z], [0, -1, 0], [0, 0, 1]), DARK);
  }

  // ---- the elbows: built along their stub (+X) with the outlet up, then turned ----
  const turns = Array.isArray(swivel) ? swivel : [swivel, swivel], ports = [];
  ELBOW.z.forEach((z, k) => {
    const turn = new T.Matrix4().makeRotationX(turns[k] * Math.PI / 180), at = new T.Matrix4().makeTranslation(ELBOW.x, ELBOW.y, z).multiply(turn);
    const stub = (g, x0, x1) => {g.rotateZ(-Math.PI / 2); g.translate((x0 + x1) / 2, 0, 0); return g;};
    const [nr, nl] = ELBOW.nut, [br, bl] = ELBOW.body, [sr, s0, s1] = ELBOW.neck, [kr, k0, k1] = ELBOW.ferrule;
    // The swivel nut, the elbow's body (round-shouldered into its flat end cap) and the outlet's neck.
    const body = new T.LatheGeometry([[0, nl], [br, nl], [br, bl - 1.2], [br - .25, bl - .5], [br - .8, bl - .1], [br - 1.4, bl], [0, bl]].map(([r, x]) => new T.Vector2(r, x)), 40);
    body.rotateZ(-Math.PI / 2);
    const neck = new T.CylinderGeometry(sr, sr, s1 - s0, 32); neck.translate(ELBOW.outlet, (s0 + s1) / 2, 0);
    const under = new T.RingGeometry(sr, kr - .5, 40); under.rotateX(Math.PI / 2); under.translate(ELBOW.outlet, k0, 0);
    const lid = new T.RingGeometry(TITAN_DIMENSIONS.tube.outer / 2, kr - .5, 40); lid.rotateX(-Math.PI / 2); lid.translate(ELBOW.outlet, k1, 0);
    for (const g of [stub(new T.CylinderGeometry(nr, nr, nl - .3, 40), 0, nl - .3), stub(new T.CylinderGeometry(nr - .3, nr, .3, 40), nl - .3, nl), body, neck, under, lid])
      put(m.gloss, g.applyMatrix4(at), GLOSS);
    // The tube's end inside the ferrule, so a pump drawn without its tubes is not an open cup.
    const end = new T.CircleGeometry(TITAN_DIMENSIONS.tube.outer / 2, 32); end.rotateX(-Math.PI / 2); end.translate(ELBOW.outlet, k1 - .6, 0); put(m.body, end.applyMatrix4(at), DARK);
    // The parting line across the end cap, as the photographs show it.
    const split = new T.PlaneGeometry(.35, 2 * (br - 1.5)); split.rotateY(Math.PI / 2); split.translate(bl + .02, 0, 0); put(m.body, split.applyMatrix4(at), DARK);
    // The knurled ferrule round the tube's end, chamfered at both ends.
    const ferrule = new T.LatheGeometry([[kr - .5, k0], [kr, k0 + .5], [kr, k1 - .5], [kr - .5, k1]].map(([r, y]) => new T.Vector2(r, y)), 48);
    ferrule.translate(ELBOW.outlet, 0, 0); put(m.knurl, ferrule.applyMatrix4(at));
    const position = new T.Vector3(ELBOW.outlet, k1, 0).applyMatrix4(at), direction = new T.Vector3(0, 1, 0).applyMatrix4(turn);
    const round = (v, k) => Math.round(v * k) / k || 0;
    ports.push(Object.freeze({name: z < 0 ? 'tube nearer the sockets' : 'tube away from the sockets',
      position: Object.freeze(position.toArray().map(v => round(v, 1e3))), direction: Object.freeze(direction.toArray().map(v => round(v, 1e6)))}));
  });

  // ---- the AMD bracket over the base, and its screws ----
  if (bracket === 'amd') {
    const outline = [...BRACKET_HALF, ...BRACKET_HALF.slice(1, -1).reverse().map(([u, v]) => [-u, v])];
    const [sx, sz] = BRACKET.screws, [y0, y1] = BRACKET.y, [hr, hh] = BRACKET.head, [rr, bottom] = BRACKET.shank;
    for (const side of [-1, 1]) {
      // In the shape's plane x is X and y is Z (z = side · (45 − v)); extruded down from y1.
      const g = new T.ExtrudeGeometry(new T.Shape(outline.map(([u, v]) => new T.Vector2(u, side * (sz - v)))), {depth: y1 - y0, bevelEnabled: false});
      g.rotateX(Math.PI / 2); g.translate(0, y1, 0); put(m.gloss, g, GLOSS);
      for (const x of [-sx, sx]) {
        const head = new T.CylinderGeometry(hr - .3, hr, hh, 28); head.translate(x, y1 + hh / 2, side * sz); put(m.gloss, head, GLOSS);
        for (const [w, d] of [[2.8, .55], [.55, 2.8]]) put(m.body, onFace(T, new T.PlaneGeometry(w, d), [x, y1 + hh + .02, side * sz], [0, 1, 0], [0, 0, -1]), DARK);
        const shank = new T.CylinderGeometry(rr, rr, y0 - bottom, 16); shank.translate(x, (y0 + bottom) / 2, side * sz); put(m.metal, shank, STEEL);
      }
    }
  }

  for (const [mat, parts] of batches) {
    const mesh = new T.Mesh(mergeGeometries(T, parts), mat);
    mesh.name = `TITAN · ${mat.name}`; mesh.castShadow = mesh.receiveShadow = true;
    root.add(mesh);
  }

  // ---- the cap: its clear rim, the lit sides, top and ring, the bezel and the screen ----
  const lit = name => material(T, name, {color: 0x3a3d42, roughness: .3, metalness: 0, emissive: 0x000000, emissiveIntensity: 1});
  const capRing = (d, y, v) => ({points: rayOutline(inset(COLLAR, d)), y, v});
  const skirt = new T.Mesh(rings(T, [0, .5, 1].map(f => capRing(f, H.cap + (H.skirt - H.cap) * f, f))), lit('Cap side light'));
  const rim = new T.Mesh(rings(T, RIM.map(([d, y]) => capRing(d, y, 0))), material(T, 'Smoked clear acrylic', {color: 0x2b2e33, roughness: .16, metalness: 0}));
  // The top: the frosted plateau from the rim to the well, and its round edge down to the ring.
  const plateau = rings(T, [capRing(RIM.at(-1)[0], H.top, 1), {points: circle(WELL.edge), y: H.top, v: .12}], {angle: true});
  const edge = [[WELL.edge, H.top], [31.25, 74.55], [30.8, 74.38], [WELL.ring[1], H.well]];
  const lip = rings(T, edge.map(([r, y], i) => ({points: circle(r), y, v: .12 * (1 - i / (edge.length - 1))})), {angle: true});
  const top = new T.Mesh(mergeGeometries(T, [{geometry: plateau}, {geometry: lip}]), lit('Cap top light'));
  const ringLight = new T.Mesh(rings(T, [{points: circle(WELL.ring[1]), y: H.well, v: 1}, {points: circle(WELL.ring[0]), y: H.bezel, v: 0}], {angle: true}), lit('Screen ring light'));
  const bezel = new T.Mesh(rings(T, [{points: circle(WELL.ring[0]), y: H.bezel}, {points: circle(WELL.screen), y: H.bezel}], {angle: true}),
    material(T, 'Bezel', {color: 0x111215, roughness: .4, metalness: .1}));
  // The screen's glass: a disc whose UVs span its picture, u toward +X, v toward -Z.
  const glass = new T.CircleGeometry(WELL.screen, N); glass.rotateX(-Math.PI / 2); glass.translate(CX, H.bezel, 0);
  {
    const p = glass.attributes.position, uv = glass.attributes.uv;
    for (let i = 0; i < p.count; i++) uv.setXY(i, (p.getX(i) - CX + WELL.screen) / (2 * WELL.screen), (WELL.screen - p.getZ(i)) / (2 * WELL.screen));
  }
  const screen = new T.Mesh(glass, material(T, 'Screen glass', {color: 0x07090c, roughness: .06, metalness: .15, emissive: 0x000000, emissiveIntensity: 1}));
  for (const [mesh, name] of [[skirt, 'Cap side light'], [rim, 'Cap rim'], [top, 'Cap top light'], [ringLight, 'Screen ring light'], [bezel, 'Screen bezel'], [screen, 'Screen']]) {
    mesh.name = `TITAN · ${name}`; mesh.receiveShadow = true; mesh.castShadow = mesh === skirt || mesh === rim; root.add(mesh);
  }
  screen.userData = {...TITAN_SCREEN};
  const lights = TITAN_LIGHTS.map(light => ({...light, mesh: {ring: ringLight, skirt, top}[light.name]}));
  return {root, screen, lights, ports: Object.freeze(ports)};
}

// ---- the radiator -----------------------------------------------------------------
// Along X from -198 to 198: the short end tank, the fin core between the side
// plates, the end tank the tubes leave from; measured on the rectified photograph.
// Half sizes [X, Y, Z], the tanks' inner ends, the fin planes' height, and in
// from each long edge the rail strip and its tabs.
const RAD = {half: [198, 13.5, 60], tanks: [-187.4, 177.5], core: 12.9, rail: 6, tab: 12.6};
// The fans' middles along X; their screw holes are 105 mm apart round each.
export const TITAN_RADIATOR_FANS = Object.freeze([-123.2, -3.2, 116.8]);
const HOLES = TITAN_RADIATOR_FANS.flatMap(c => [c - 52.5, c + 52.5]);
// The flat tubes across the width, 8.67 mm apart, their width, and the fins' fold pitch.
const CORE = {pitch: 8.67, first: -47.7, tube: 1.8, fold: 1.45};
// The ports: two ferrules on the +X tank's +Y face [foot radius, radius,
// height], and the fill plug [x, z, radius].
const RAD_PORTS = {x: 187.75, z: [-17.75, 17.75], ferrule: [7.1, 6.75, 14], plug: [188, -45.5, 6.25]};

export function createTitanRadiator(T, {anisotropy = 4} = {}) {
  const root = new T.Group(); root.name = 'iCUE LINK TITAN 360 radiator';
  root.userData = {units: 'mm', dimensions: TITAN_DIMENSIONS.radiator, info: TITAN_INFO,
    accuracy: 'Traced from a rectified photograph at its published size; ferrule height and port places to about 2 mm'};
  const lin = hex => new T.Color(hex).toArray(), [L, Y, W] = RAD.half, [t0, t1] = RAD.tanks;
  const BLACK = lin(0x151618), HOLE = lin(0x040405), INSERT = lin(0x6c7076), PLUG = lin(0x0c0d0e);
  const parts = [], put = (geometry, color = BLACK) => parts.push({geometry, color});
  // End tanks: boxes the full width and thickness with rounded edges, extruded along X.
  for (const [x0, x1] of [[-L, t0], [t1, L]]) {
    const g = place(T, new T.ExtrudeGeometry(rounded(T, 2 * W - 2.4, 2 * Y - 2.4, 1.6), {depth: x1 - x0 - 2.4, bevelEnabled: true, bevelThickness: 1.2, bevelSize: 1.2, bevelSegments: 2, curveSegments: 4}),
      [0, 0, -1], [0, 1, 0], [1, 0, 0]);
    g.computeBoundingBox(); g.translate(x0 - g.boundingBox.min.x, 0, 0); put(g);
  }
  // The side plates.
  for (const side of [-1, 1]) {const g = new T.BoxGeometry(t1 - t0, 2 * Y - .4, 1.4); g.translate((t0 + t1) / 2, 0, side * (W - .7)); put(g);}
  // The rail strips along both long edges of both faces, with tabs round the
  // fan holes: at each end and over each pair where two fans meet. In the
  // shape's plane x runs along the radiator and y in from the edge.
  const rail = [[t0, 0], [t1, 0], [t1, RAD.tab]], r = 1.5;
  const corner = (cx, cy, a0, a1) => {for (let k = 0; k <= 4; k++) {const a = a0 + (a1 - a0) * k / 4; rail.push([cx + r * Math.cos(a), cy + r * Math.sin(a)]);}};
  corner(t1 - 15 + r, RAD.tab - r, Math.PI / 2, Math.PI); rail.push([t1 - 15, RAD.rail]);
  for (const c of [1, 0].map(k => (TITAN_RADIATOR_FANS[k] + TITAN_RADIATOR_FANS[k + 1]) / 2)) {
    rail.push([c + 12.5, RAD.rail]); corner(c + 12.5 - r, RAD.tab - r, 0, Math.PI / 2); corner(c - 12.5 + r, RAD.tab - r, Math.PI / 2, Math.PI); rail.push([c - 12.5, RAD.rail]);
  }
  rail.push([t0 + 15, RAD.rail]); corner(t0 + 15 - r, RAD.tab - r, 0, Math.PI / 2); rail.push([t0, RAD.tab]);
  const railShape = new T.Shape(rail.map(([x, y]) => new T.Vector2(x, y)));
  for (const side of [-1, 1]) for (const face of [-1, 1]) {
    put(place(T, new T.ExtrudeGeometry(railShape, {depth: Y - RAD.core, bevelEnabled: false}), [1, 0, 0], [0, 0, -side], [0, face, 0], [0, face * RAD.core, side * W]));
    // The fan holes: a threaded insert and its dark hole.
    for (const hx of HOLES) {
      put(onFace(T, new T.RingGeometry(1.45, 2.05, 18), [hx, face * (Y + .02), side * (W - 7.5)], [0, face, 0], [1, 0, 0]), INSERT);
      put(onFace(T, new T.CircleGeometry(1.45, 18), [hx, face * (Y + .03), side * (W - 7.5)], [0, face, 0], [1, 0, 0]), HOLE);
    }
  }
  // The fill plug, flush in the tube end's face.
  {const [px, pz, pr] = RAD_PORTS.plug; put(onFace(T, new T.CircleGeometry(pr, 32), [px, Y + .03, pz], [0, 1, 0], [1, 0, 0]), PLUG);}
  const body = new T.Mesh(mergeGeometries(T, parts), material(T, 'Satin black aluminium', {color: 0xffffff, vertexColors: true, roughness: .5, metalness: .25}));
  body.name = 'TITAN radiator · Body'; body.castShadow = body.receiveShadow = true; root.add(body);

  // The fin core: a plane on each face, its flat tubes and folded fins a
  // texture. As the photograph shows them: between two flat tubes the fin
  // strip runs in tall narrow loops from one tube to the next, two folds to a
  // wave. Its line width and shades are a pattern, not traced.
  {
    const amplitude = (CORE.pitch - CORE.tube) / 2 - .15, wave = 2 * CORE.fold;
    const fins = tile(T, 48, 128, (u, v) => {
      const z = v * CORE.pitch, x = u * wave, mid = CORE.pitch / 2;
      if (Math.abs(z - mid) < CORE.tube / 2) return .2 + .06 * Math.cos((z - mid) / CORE.tube * Math.PI);
      // The loop's line: z = row's middle + amplitude · sin, its distance over the slope.
      const zc = z < mid ? 0 : CORE.pitch, a = TAU * x / wave, f = z - zc - amplitude * Math.sin(a);
      const d = Math.abs(f) / Math.hypot(1, amplitude * TAU / wave * Math.cos(a));
      return .03 + .3 * (1 - smoothstep(.07, .16, d));
    }, {anisotropy, srgb: true});
    const length = t1 - t0, width = 2 * (W - RAD.rail) + 1;
    // A flat tube's middle where the photograph has the first one.
    fins.repeat.set(length / (2 * CORE.fold), width / CORE.pitch); fins.offset.set(0, .5 - ((CORE.first + width / 2) / CORE.pitch) % 1);
    const planes = [-1, 1].map(face => {const g = new T.PlaneGeometry(length, width); g.rotateX(-face * Math.PI / 2); g.translate((t0 + t1) / 2, face * RAD.core, 0); return {geometry: g};});
    const mesh = new T.Mesh(mergeGeometries(T, planes), material(T, 'Fins', {color: 0xffffff, map: fins, roughness: .62, metalness: .35}));
    mesh.name = 'TITAN radiator · Fins'; mesh.receiveShadow = true; root.add(mesh);
  }
  // The two ferrules the tubes leave from.
  const ports = [], [fr, fs, fh] = RAD_PORTS.ferrule, tube = TITAN_DIMENSIONS.tube.outer / 2, gp = [];
  for (const z of RAD_PORTS.z) {
    const g = new T.LatheGeometry([[fr, 0], [fr, .6], [fs, 1.4], [fs, fh - .6], [fs - .45, fh], [tube, fh]].map(([a, b]) => new T.Vector2(a, b)), 40);
    g.translate(RAD_PORTS.x, Y, z); gp.push({geometry: g});
    const end = new T.CircleGeometry(tube, 32); end.rotateX(-Math.PI / 2); end.translate(RAD_PORTS.x, Y + fh - .6, z); gp.push({geometry: end});
    ports.push(Object.freeze({name: z < 0 ? 'tube toward -Z' : 'tube toward +Z', position: Object.freeze([RAD_PORTS.x, Y + fh, z]), direction: Object.freeze([0, 1, 0])}));
  }
  const ferrules = new T.Mesh(mergeGeometries(T, gp), material(T, 'Gloss black', {color: 0x0f1012, roughness: .25, metalness: .3}));
  ferrules.name = 'TITAN radiator · Ferrules'; ferrules.castShadow = ferrules.receiveShadow = true; root.add(ferrules);
  return {root, ports: Object.freeze(ports), fans: TITAN_RADIATOR_FANS};
}

// ---- a tube -----------------------------------------------------------------------
// A port of a placed part in the world's frame: its position and direction
// through `object`'s world matrix (call updateMatrixWorld first).
export function portInWorld(T, object, port) {
  const position = new T.Vector3(...port.position).applyMatrix4(object.matrixWorld);
  const direction = new T.Vector3(...port.direction).transformDirection(object.matrixWorld);
  return {position: position.toArray(), direction: direction.toArray()};
}
// One sleeved tube from port `from` to port `to` (each {position, direction}
// in one frame), leaving each along its direction: a cubic curve whose
// handles grow until the tube is `length` long (450 mm, the real tubes), or
// stay short when the ports are already further apart than that.
export function createTitanTube(T, from, to, {length = TITAN_DIMENSIONS.tube.length, radius = TITAN_DIMENSIONS.tube.outer / 2, segments = 96} = {}) {
  const p0 = new T.Vector3(...from.position), p3 = new T.Vector3(...to.position);
  const d0 = new T.Vector3(...from.direction).normalize(), d3 = new T.Vector3(...to.direction).normalize();
  const gap = p0.distanceTo(p3), curve = h => new T.CubicBezierCurve3(p0, p0.clone().addScaledVector(d0, h), p3.clone().addScaledVector(d3, h), p3);
  let lo = gap * .2, hi = Math.max(gap, length);
  if (curve(lo).getLength() < length) for (let i = 0; i < 30; i++) {const h = (lo + hi) / 2; if (curve(h).getLength() < length) lo = h; else hi = h;}
  const path = curve(lo), real = path.getLength();
  // The braid as a fine diagonal weave (a pattern, not traced).
  const braid = tile(T, 32, 32, (u, v) => {
    const a = (u + v) % .5 < .25, b = (u - v + 1) % .5 < .25, s = (u + v) * 4 % 1, t = (u - v + 1) * 4 % 1;
    return .55 + .4 * Math.sin((a === b ? s : t) * Math.PI);
  });
  braid.repeat.set(real / 5, 3);
  const mesh = new T.Mesh(new T.TubeGeometry(path, segments, radius, 14, false),
    material(T, 'Braided sleeve', {color: 0x17181b, roughness: .72, metalness: .05, bumpMap: braid, bumpScale: 1.4, roughnessMap: braid}));
  mesh.name = 'TITAN · Tube'; mesh.castShadow = mesh.receiveShadow = true;
  return {mesh, curve: path, length: real};
}
