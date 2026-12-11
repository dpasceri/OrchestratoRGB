/**
 * A Home Assistant Connect ZWA-2 (303a:4001), the Z-Wave antenna, standing
 * on the desk, its USB-C to USB-C cable run to the socket it is plugged into.
 * Units: case millimeters (+X front, +Y up, +Z glass side), as
 * case-model.js.
 *
 * Sources: Nabu Casa's product page (125 × 125 × 315 mm) and its renders. The
 * pole, its flared foot, the grey band and the frosted cap are traced from the
 * straight-on product render; the base's white top over a frosted grey skirt,
 * the disc round the foot and the cable bay (a notch open to the desk, the
 * USB-C socket in its back wall, the reset hole beside it) from the close-ups
 * of the base. The status light glows blue in the cap; its on/off state
 * belongs to Home Assistant and is not observed, so it is drawn on. Its white
 * cable's straight run is from a photograph of a real one on a desk; where it
 * stands is the build's (below).
 * Pure geometry: no DOM, network or hardware access.
 */
import { roundedRectShape, mergeGeometries } from './case-model.js';
import { BUILD } from './case-build.js';

export const ANTENNA_DIMENSIONS = Object.freeze({width: 125, depth: 125, height: 315});
export const ANTENNA_USB = Object.freeze({vendor: '303a', product: '4001'});
// Where it stands is this PC's own, said in its build (orchestratorgb/pc/build.py, `poses`):
// the base's centre on the desk and its turn about the upright, the bay for its
// cable toward the case with no turn.
const [ANTENNA_X, ANTENNA_Z, ANTENNA_TURN] = BUILD.poses.antenna;
export const ANTENNA_POSE = Object.freeze({position: [ANTENNA_X, 0, ANTENNA_Z], rotationY: ANTENNA_TURN});
// What its card says it is, and what it does in this PC's home: that line is the
// build's (`about`), a person's own words, which the page shows as text.
export const ANTENNA_INFO = Object.freeze({
  model: 'Home Assistant Connect ZWA-2',
  kind: 'Z-Wave antenna · Nabu Casa',
  about: BUILD.about.antenna,
});

// Its card's status, from the stream's `usb` reading (every device the PC
// sees) and the socket it was placed in: whether the PC sees it, and where.
export function antennaStatus(reading, socket) {
  if (!Array.isArray(reading?.devices)) return {state: 'unknown', text: 'Checking', where: 'Waiting for the PC\'s USB report'};
  if (!reading.devices.some(d => d?.vendor === ANTENNA_USB.vendor && d?.product === ANTENNA_USB.product))
    return {state: 'missing', text: 'Not plugged in', where: 'The PC does not see it on USB'};
  return {state: 'connected', text: 'Connected', where: socket ? `In ${socket.name}` : 'In a USB port not mapped yet'};
}

const HALF = 62.5, CORNER = 16, BASE = 20, SEAM = 15.5;
// The cable bay in the skirt's face toward the case: width, height from the
// desk, depth, the socket's height and the reset hole's offset beside it.
const BAY = {width: 48, height: 12, depth: 6, socket: 7, reset: 15.5};
// Up the base's side, [inset from the footprint, height]: a soft round at the
// desk, a fine seam where the white top meets the skirt, a small round on top.
const EDGE = [[5, 0], [3.55, .4], [2.1, 1.2], [1, 2.4], [.35, 3.8], [0, 5.5], [0, BAY.height], [0, SEAM - .3], [.35, SEAM],
  [0, SEAM + .3], [0, BASE - 1.5], [.3, BASE - .65], [.8, BASE - .15], [1.5, BASE]];
// The pole turned from [radius, height]: the collar on the base, the flared
// foot, the shaft, then the grey band and the frosted cap with its round top.
const FOOT = [[20.5, BASE], [20.5, BASE + 2.5], [19.4, BASE + 3.5], [18.5, BASE + 4.5], [16.9, BASE + 6.5], [15.9, BASE + 8.5],
  [15, BASE + 10.5], [14.1, BASE + 12.5], [13.4, BASE + 14.5], [12.8, BASE + 16.5], [12.35, BASE + 18.5], [12.06, BASE + 20.5], [11.75, BASE + 24]];
const POLE = 11.75, BAND = [275, 282], TOP = 315, DISC = 39;
// The lit status light, from Nabu Casa's render of it on: the frosted cap is
// sky blue for most of its height and whitens only toward its foot, where the
// LED sits. Linear light, chosen through the view's AgX display so the top
// shows about (116, 182, 223), halfway (138, 195, 219) and the foot
// (199, 208, 215); `fade` is how late each channel whitens. A peak of 1.3 sits
// just over the glow threshold, for a soft halo.
export const ANTENNA_LIGHT = Object.freeze({foot: [.8, 1.05, 1.3], top: [0, .43, 1.3], fade: [4, 1.5, 1]});
// A USB-C plug: the shell's depth in the socket, the moulded body and boot
// behind it; the cable leaves the boot REACH millimeters from the socket.
const REACH = 28.3, CABLE = 1.9;

// The footprint's outline `inset` inward, from the bay's +Z edge round the
// other three sides to its -Z edge, as [x, z]. Inset outlines keep their
// shape: the corner radius shrinks with them.
function outline(inset, k = 10) {
  const h = HALF - inset, r = Math.max(.5, CORNER - inset), points = [[-h, BAY.width / 2]];
  for (const [cx, cz, a0] of [[-h + r, h - r, Math.PI], [h - r, h - r, Math.PI / 2], [h - r, -h + r, 0], [-h + r, -h + r, -Math.PI / 2]])
    for (let i = 0; i <= k; i++) {const a = a0 - i / k * Math.PI / 2; points.push([cx + r * Math.cos(a), cz + r * Math.sin(a)]);}
  points.push([-h, -BAY.width / 2]);
  return points;
}
// An indexed surface from rows of points, rows running up, smooth within.
function grid(T, rows) {
  const positions = rows.flat(2), index = [], m = rows[0].length;
  for (let i = 0; i < rows.length - 1; i++) for (let j = 0; j < m - 1; j++) {
    const a = i * m + j, b = a + m;
    index.push(a, b + 1, b, a, a + 1, b + 1);
  }
  const geometry = new T.BufferGeometry();
  geometry.setAttribute('position', new T.Float32BufferAttribute(positions, 3)); geometry.setIndex(index);
  geometry.computeVertexNormals();
  return geometry;
}

// Exported for the other USB-C cables on the desk (case-stand.js).
export function usbCPlug(T, body, steel) {
  const plug = new T.Group(); plug.name = 'USB-C plug';
  const extrude = (w, h, depth, z, material, bevel = 0) => {
    const g = new T.ExtrudeGeometry(roundedRectShape(T, new T.Shape(), 0, 0, w, h, h / 2), {depth, bevelEnabled: bevel > 0, bevelSize: bevel, bevelThickness: bevel, bevelSegments: 2, curveSegments: 6});
    g.translate(0, 0, z); plug.add(new T.Mesh(g, material));
  };
  // Drawn along +Z: the shell into the socket, the moulded body outside, the boot behind.
  extrude(8.25, 2.4, 6.6, -6.6, steel);
  extrude(11.2, 5.4, 19.5, .4, body, .4);
  const boot = new T.CylinderGeometry(2.5, 2.1, 8, 16); boot.rotateX(Math.PI / 2); boot.translate(0, 0, 24.3);
  plug.add(new T.Mesh(boot, body));
  plug.traverse(o => {if (o.isMesh) o.castShadow = o.receiveShadow = true;});
  return plug;
}
// Seated in a socket at `position`, pointing out along `outward`, its long side level.
export function seat(T, plug, position, outward) {
  plug.quaternion.setFromUnitVectors(new T.Vector3(0, 0, 1), new T.Vector3(...outward).normalize());
  plug.position.set(...position);
  return plug;
}

export function createCaseAntenna(T) {
  const root = new T.Group(); root.name = 'Home Assistant Connect ZWA-2';
  root.userData = {units: 'mm', dimensions: ANTENNA_DIMENSIONS, accuracy: 'Traced from Nabu Casa\'s renders; its place on the desk is an estimate'};
  root.position.fromArray(ANTENNA_POSE.position); root.rotation.y = ANTENNA_POSE.rotationY * Math.PI / 180;
  const material = (name, options) => {const m = new T.MeshStandardMaterial(options); m.name = name; return m;};
  const white = material('White polycarbonate', {color: 0xe2e3e4, roughness: .5, metalness: 0});
  const skirt = material('Frosted grey', {color: 0x8c9095, roughness: .28, metalness: 0});
  const shade = material('Bay', {color: 0x5f6368, roughness: .5, metalness: 0});
  // The band under the cap catches the light's blue.
  const band = material('Grey band', {color: 0x74787d, roughness: .42, metalness: 0, emissive: 0x6f9fc4, emissiveIntensity: .45});
  const groove = material('Disc edge', {color: 0xa9acb0, roughness: .6, metalness: 0});
  const hole = material('Opening', {color: 0x030304, roughness: 1, metalness: 0});
  // Its cable: white USB-C to USB-C, white plugs.
  const cableMaterial = new T.MeshStandardMaterial({color: 0xe6e7e8, roughness: .45});
  const steel = new T.MeshStandardMaterial({color: 0x9aa2a8, roughness: .35, metalness: .85});
  const batches = new Map(), put = (m, geometry) => {if (!batches.has(m)) batches.set(m, []); batches.get(m).push({geometry});};

  // ---- the base ---------------------------------------------------------------
  // The sides as rings up the edge profile; the face over the bay and the bay's
  // walls are their own surfaces, so its edges stay crisp.
  const rows = edges => edges.map(([inset, y]) => outline(inset).map(([x, z]) => [x, y, z]));
  const front = edges => edges.map(([inset, y]) => [-1, 1].map(s => [-HALF + inset, y, s * BAY.width / 2]));
  const lower = EDGE.filter(([, y]) => y <= SEAM), upper = EDGE.filter(([, y]) => y >= SEAM);
  put(skirt, grid(T, rows(lower))); put(white, grid(T, rows(upper)));
  put(skirt, grid(T, front(lower.filter(([, y]) => y >= BAY.height)))); put(white, grid(T, front(upper)));
  const inner = -HALF + BAY.depth;
  // Each side wall faces into the bay.
  for (const s of [-1, 1]) put(skirt, grid(T, lower.filter(([, y]) => y <= BAY.height).map(([inset, y]) => {
    const row = [[-HALF + Math.min(inset, BAY.depth), y, s * BAY.width / 2], [inner, y, s * BAY.width / 2]];
    return s > 0 ? row.reverse() : row;
  })));
  put(skirt, grid(T, [-1, 1].map(s => [-HALF, inner].map(x => [x, BAY.height, s * BAY.width / 2]))));
  put(shade, grid(T, [0, BAY.height].map(y => [-1, 1].map(s => [inner, y, s * BAY.width / 2]))));
  {
    const [inset] = EDGE.at(-1), top = new T.ShapeGeometry(roundedRectShape(T, new T.Shape(), 0, 0, 2 * (HALF - inset), 2 * (HALF - inset), CORNER - inset), 8);
    top.rotateX(-Math.PI / 2); top.translate(0, BASE, 0); put(white, top);
    const disc = new T.RingGeometry(DISC - .4, DISC + .4, 96); disc.rotateX(-Math.PI / 2); disc.translate(0, BASE + .05, 0); put(groove, disc);
    // The reset hole beside the socket, in the bay's back wall.
    const reset = new T.CircleGeometry(.6, 16); reset.rotateY(-Math.PI / 2); reset.translate(inner - .05, BAY.socket, BAY.reset); put(hole, reset);
  }

  // ---- the pole -----------------------------------------------------------------
  const lathe = (m, points) => put(m, new T.LatheGeometry(points.map(([r, y]) => new T.Vector2(r, y)), 56));
  lathe(white, [...FOOT, [POLE, BAND[0]]]);
  lathe(band, [[POLE, BAND[0]], [POLE, BAND[1]]]);

  for (const [m, parts] of batches) {
    const mesh = new T.Mesh(mergeGeometries(T, parts), m);
    mesh.name = `ZWA-2 · ${m.name}`; mesh.castShadow = mesh.receiveShadow = true;
    root.add(mesh);
  }
  // The glowing cap: its own unlit mesh, coloured up its height.
  {
    const round = 2.5, steps = 8, profile = [...Array.from({length: steps + 1}, (_, i) => [POLE, BAND[1] + (TOP - round - BAND[1]) * i / steps]),
      ...Array.from({length: 7}, (_, i) => {const a = (i + 1) / 7 * Math.PI / 2; return [POLE - round + round * Math.cos(a), TOP - round + round * Math.sin(a)];}), [0, TOP]];
    const geometry = new T.LatheGeometry(profile.map(([r, y]) => new T.Vector2(r, y)), 56), p = geometry.attributes.position;
    const colors = new Float32Array(p.count * 3), {foot, top, fade} = ANTENNA_LIGHT;
    for (let i = 0; i < p.count; i++) {
      const below = 1 - (p.getY(i) - BAND[1]) / (TOP - BAND[1]);
      colors.set(top.map((v, k) => v + (foot[k] - v) * below ** fade[k]), i * 3);
    }
    geometry.setAttribute('color', new T.BufferAttribute(colors, 3));
    const light = new T.Mesh(geometry, new T.MeshBasicMaterial({vertexColors: true, toneMapped: false}));
    light.name = 'ZWA-2 · Status light (blue)'; root.add(light);
  }
  // The cable's plug in the bay, always seated; setAntennaCable runs the cable on.
  root.add(seat(T, usbCPlug(T, cableMaterial, steel), [inner, BAY.socket, 0], [-1, 0, 0]));
  const cable = new T.Group(); cable.name = 'ZWA-2 cable';
  return {root, cable, cableMaterial, steel};
}

// The cable from the base to a USB-C plug in `socket` (its opening's centre
// and outward direction, case millimeters), or with no known socket along the
// desk and under the case. Rebuilt only when the socket changes.
export function setAntennaCable(T, view, socket) {
  const key = socket ? JSON.stringify([socket.position, socket.outward]) : 'floor';
  if (view.cable.userData.key === key) return;
  view.cable.userData.key = key;
  for (const child of [...view.cable.children]) {child.traverse(o => {if (o.isMesh) o.geometry.dispose();}); view.cable.remove(child);}
  view.root.updateMatrixWorld(true);
  const local = p => view.root.localToWorld(new T.Vector3(...p)), inner = -HALF + BAY.depth;
  const start = local([inner - REACH, BAY.socket, 0]), lead = local([inner - REACH - 12, 4, 0]);
  let points;
  if (!socket) {
    points = [start, lead, local([-HALF - 60, CABLE, -3]), local([-HALF - 140, CABLE, -6]), local([-HALF - 230, CABLE, -8]), local([-HALF - 320, CABLE, -8])];
  } else {
    const plug = seat(T, usbCPlug(T, view.cableMaterial, view.steel), socket.position, socket.outward);
    view.cable.add(plug);
    // Out of the plug and straight across to the bay, sagging a little.
    const out = new T.Vector3(...socket.outward).normalize(), tail = new T.Vector3(...socket.position).addScaledVector(out, REACH);
    const sag = new T.Vector3(0, -.06 * tail.distanceTo(lead), 0);
    points = [tail, tail.clone().addScaledVector(out, 12), ...[.35, .65].map(k => tail.clone().lerp(lead, k).add(sag)), lead, start];
  }
  // The cable lies on the desk, never through it.
  const path = new T.CatmullRomCurve3(new T.CatmullRomCurve3(points, false, 'centripetal').getPoints(160).map(p => p.setY(Math.max(CABLE, p.y))));
  const tube = new T.Mesh(new T.TubeGeometry(path, 160, CABLE, 10), view.cableMaterial);
  tube.name = 'Cable'; tube.castShadow = tube.receiveShadow = true; view.cable.add(tube);
}
