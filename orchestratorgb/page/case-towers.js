/**
 * Corsair iCUE LT100 Smart Lighting Towers, CD-9010002 starter kit. Each
 * origin is the middle of its foot on the desk, +Y up, +Z toward the sails.
 * Millimetres. No holder fitted. The two bases turn separately and each
 * post can be reversed without moving its base or its sockets.
 *
 * Corsair's LT100 Starter Kit quick start guide (49 002022 AA) gives
 * 95 × 95 × 422, aluminium and white silicone, the reversible joint and
 * the button on the controller alone. Traced from the product gallery
 * LT100_08 (front), _10 (low corner), _12 and _14 (lit and unlit),
 * _17 to _20 (socket, foot and rear ports). Fitted to the 95 mm square
 * and 422 mm upright, with perspective:
 *  - _08, 5.25 px/mm at mid-height, eye about 3 m away: the 99 px post,
 *    50 px window, 17 px cap, 66 px sails (the stand's paths scaled to
 *    fit), the foot's layers and bevel. _10 checks the cap seam.
 *  - _12 and _14 at about 5 px/mm at the foot, _19 and _20 at 11.3,
 *    looking across a diagonal: corner radii, capsule section and post
 *    depth, button, rear power, RGB and Micro-B openings. _01 shows the
 *    second foot without a button. The strip follows the front arc.
 * Estimates: bevels, underside, finish, depth inside sockets, the second
 * foot's RGB opening, hidden LED centres (equal pitch under the diffuser)
 * and spill. The loose leads and headset hook are left off. The band is
 * one colour all round, followed by 26 spots from bottom to top, in the
 * order seen on test frames (devices/lt100.py). On the starter kit
 * checked with separate colours the controller lit first in wire order.
 */
import { BUILD } from './case-build.js';
import { kneeScale } from './case-fans.js';
import { roundedRectShape } from './case-model.js';
import { SAILS } from './case-stand.js';

export const TOWER_DIMENSIONS = Object.freeze({width: 95, depth: 95, height: 422});
const HALF = TOWER_DIMENSIONS.width / 2, R = 11.5, TOP = 21, BAND = 6;
const POST_R = 9.3, OFFSET = 8.3, ARC = Math.asin(4.7 / POST_R);
const END = TOWER_DIMENSIONS.height - 3.4, COUNT = 26, PER_TOWER = COUNT + 1;
export const TOWER_REACH = HALF + 30;     // including the band on the desk
const pose = ([x, z, rotationY]) => ({position: [x, 0, z], rotationY});
export const TOWER_POSES = [pose(BUILD.poses['tower-1']), pose(BUILD.poses['tower-2'])];
const POST = [BUILD['tower-posts']['tower-1'], BUILD['tower-posts']['tower-2']];
const LABELS = [BUILD.names['tower-1'], BUILD.names['tower-2']];

export function towerStatus(reading) {
  if (!Array.isArray(reading?.devices)) return {state: 'unknown', text: 'Checking', where: 'Waiting for the PC’s USB report'};
  const here = reading.devices.some(d => d?.vendor === '1b1c' && d?.product === '0c23');
  return here ? {state: 'connected', text: 'Controller connected', where: 'One USB controller for both towers'}
    : {state: 'missing', text: 'Controller not found', where: 'The PC does not see the controller on USB'};
}

// Consecutive rounded squares, insets from the outer edge. The same corners
// continue out onto the desk, with a fading vertex colour for the light there.
function skirt(T, rows) {
  const points = [], index = [], colors = [], n = 12, stride = 4 * (n + 1);
  rows.forEach(([inset, y, gain], i) => {
    for (let corner = 0; corner < 4; corner++) for (let j = 0; j <= n; j++) {
      const angle = (corner + j / n) * Math.PI / 2;
      const x = (corner === 0 || corner === 3 ? 1 : -1) * (HALF - R);
      const z = (corner < 2 ? 1 : -1) * (HALF - R);
      const a = points.length / 3, b = i * stride + (a + 1) % stride;
      points.push(x + (R - inset) * Math.cos(angle), y, z + (R - inset) * Math.sin(angle));
      if (gain !== undefined) colors.push(gain, gain, gain);
      if (i) index.push(a - stride, a, b, a - stride, b, b - stride);
    }
  });
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.Float32BufferAttribute(points, 3));
  if (colors.length) g.setAttribute('color', new T.Float32BufferAttribute(colors, 3));
  g.setIndex(index); g.computeVertexNormals();
  return g;
}

// The post's round nose is cut at the chord where the strip starts.
function post(T, low, high, cut = 0) {
  const shape = new T.Shape();
  shape.absarc(OFFSET, 0, POST_R, cut, Math.PI / 2, false);
  shape.absarc(-OFFSET, 0, POST_R, Math.PI / 2, Math.PI * 1.5, false);
  shape.absarc(OFFSET, 0, POST_R, -Math.PI / 2, -cut, false);
  shape.closePath();
  return new T.ExtrudeGeometry(shape, {depth: high - low, bevelEnabled: false, curveSegments: 24})
    .rotateX(-Math.PI / 2).rotateY(-Math.PI / 2).translate(0, low, 0);
}

export function createTower(T, number = 0, facing = POST[number]) {
  const root = new T.Group(), upright = new T.Group(), controller = number === 0;
  root.name = 'Corsair iCUE LT100 · ' + LABELS[number];
  root.position.fromArray(TOWER_POSES[number].position);
  root.rotation.y = TOWER_POSES[number].rotationY * Math.PI / 180;
  root.add(upright);
  upright.rotation.y = facing === 'rear' ? Math.PI : 0;
  const metal = (color, roughness, metalness = 0) => new T.MeshStandardMaterial({color, roughness, metalness});
  const black = metal(0x222225, .66, .24), silver = metal(0xc8cbd0, .28, .44);
  const seam = metal(0x070708, .9), trim = metal(0x161619, .38, .25);
  function put(name, geometry, material, parent = root) {
    const mesh = new T.Mesh(geometry, material);
    mesh.name = 'LT100 · ' + name;
    mesh.castShadow = mesh.receiveShadow = true;
    parent.add(mesh);
    return mesh;
  }
  const flat = (w, h, r) => new T.ShapeGeometry(roundedRectShape(T, new T.Shape(), 0, 0, w, h, r));
  const lid = (inset, y, up) => {
    const shape = new T.Shape(), at = HALF - R, r = R - inset;
    for (let i = 0; i < 4; i++) shape.absarc(i === 0 || i === 3 ? at : -at, i < 2 ? at : -at, r, i * Math.PI / 2, (i + 1) * Math.PI / 2);
    return new T.ShapeGeometry(shape).rotateX(up ? -Math.PI / 2 : Math.PI / 2).translate(0, y, 0);
  };
  put('Foot', lid(1.5, 0, false), seam);
  put('Rubber', skirt(T, [[1.5, 0], [1.5, .8]]), seam);
  const band = metal(0xe2e2e2, .65);
  put('Band', skirt(T, [[1.5, .8], [.45, 1.2], [.2, BAND], [0, BAND]]), band);
  put('Base', skirt(T, [[0, BAND], [0, TOP - .85]]), black);
  put('Bevel', skirt(T, [[0, TOP - .85], [.85, TOP]]), silver);
  put('Plate', lid(.85, TOP, true), metal(0x1e1e20, .76, .27));
  const ink = metal(0xc0c2c7, .6, .18);
  Object.assign(ink, {polygonOffset: true, polygonOffsetUnits: -3});
  const sails = SAILS.map(points => new T.Shape(points.map(([x, y]) => new T.Vector2(x * .66, y * .66))));
  put('Sails', new T.ShapeGeometry(sails).translate(0, 12.95, HALF + .1), ink);
  if (controller) {
    put('Button recess', flat(16.4, 9, 4.5).rotateX(-Math.PI / 2).translate(0, TOP + .06, 30.6), seam);
    const button = roundedRectShape(T, new T.Shape(), 0, 0, 14.5, 7.2, 3.6);
    put('Profile button', new T.ExtrudeGeometry(button, {depth: .25, bevelSize: .3, bevelThickness: .2, bevelSegments: 3})
      .rotateX(-Math.PI / 2).translate(0, TOP + .1, 30.6), metal(0x262629, .63, .22));
    put('Power', flat(8, 8, .7).rotateY(Math.PI).translate(24, 13, -HALF - .07), seam);
    put('Barrel', new T.RingGeometry(2.5, 3.6, 32).rotateY(Math.PI).translate(24, 13, -HALF - .15), trim);
    put('Pin', new T.CircleGeometry(.65, 16).rotateY(Math.PI).translate(24, 13, -HALF - .22), silver);
    put('Micro-B', flat(8, 3.6, .8).rotateY(Math.PI).translate(-24, 13, -HALF - .07), seam);
    put('USB lip', flat(5.4, .72, .2).rotateY(Math.PI).translate(-24, 14, -HALF - .15), silver);
  }
  put('RGB socket', flat(18.5, 8, .5).rotateY(Math.PI).translate(0, 13, -HALF - .07), seam);
  const lip = metal(0x444449, .5, .35);
  const rim = roundedRectShape(T, new T.Shape(), 0, 0, 17.2, 6.8, .4);
  rim.holes.push(roundedRectShape(T, new T.Path(), 0, 0, 16.4, 6, .2));
  put('Socket lip', new T.ShapeGeometry(rim).rotateY(Math.PI).translate(0, 13, -HALF - .15), lip);
  for (const x of [-4, 4]) {
    const key = roundedRectShape(T, new T.Shape(), 0, 0, 7.6, 5.2, .3);
    key.holes.push(roundedRectShape(T, new T.Path(), 0, 0, 6.7, 4.3, .2));
    put('RGB key', new T.ShapeGeometry(key).rotateY(Math.PI).translate(x, 13, -HALF - .22), trim);
    put('Latch', flat(3.9, 1.15, .2).rotateY(Math.PI).translate(x, 15, -HALF - .29), lip);
  }
  put('Aluminium post', post(T, TOP, END, ARC), black, upright);
  put('Cap seam', post(T, END, END + .46), seam, upright);
  put('Cap', post(T, END + .46, TOWER_DIMENSIONS.height), black, upright);
  const data = new Uint8Array(COUNT * 4), texture = new T.DataTexture(data, 1, COUNT);
  Object.assign(texture, {colorSpace: T.SRGBColorSpace, minFilter: T.LinearFilter, magFilter: T.LinearFilter, needsUpdate: true});
  const strip = metal(0xd0d0d0, .75);
  strip.emissive.setHex(0xffffff); strip.emissiveMap = texture; strip.emissiveIntensity = 3.5;
  const panel = new T.CylinderGeometry(POST_R, POST_R, END - TOP, 16, 1, true, -ARC, ARC * 2);
  put('Silicone', panel.translate(0, (TOP + END) / 2, OFFSET), strip, upright);
  // Soft contact at the foot of the post.
  const shadow = new T.CircleGeometry(1, 40);
  const shade = new Float32Array(shadow.attributes.position.count * 4);
  shade[3] = .78;
  shadow.setAttribute('color', new T.BufferAttribute(shade, 4));
  const contact = put('Contact', shadow.scale(18, 25, 1).rotateX(-Math.PI / 2).translate(0, TOP + .08, 0),
    new T.MeshBasicMaterial({vertexColors: true, transparent: true, depthWrite: false}));
  contact.castShadow = contact.receiveShadow = false;
  // Light reflected in the foot under the first LED, turned with the post.
  const reflection = new T.MeshBasicMaterial({color: 0, transparent: true, depthWrite: false,
    vertexColors: true, blending: T.AdditiveBlending});
  const patch = new T.CircleGeometry(1, 36), fade = new Float32Array(patch.attributes.position.count * 3);
  fade.fill(1, 0, 3);
  patch.setAttribute('color', new T.BufferAttribute(fade, 3));
  const spill = put('Light on the plate', patch.scale(8, 20, 1).rotateX(-Math.PI / 2).translate(0, TOP + .1, 17), reflection, upright);
  spill.raycast = () => {}; spill.castShadow = spill.receiveShadow = false;
  const pool = new T.MeshBasicMaterial({color: 0, side: T.BackSide, vertexColors: true, depthWrite: false, transparent: true, blending: T.AdditiveBlending});
  const glow = put('Light on the desk', skirt(T, [[1, .28, 1], [-3, .28, .68], [-9, .28, .29], [-18, .28, .07], [-30, .28, 0]]), pool);
  glow.raycast = () => {}; glow.castShadow = glow.receiveShadow = false;
  const info = {model: root.name, kind: controller ? 'Lighting tower · Controller' : 'Lighting tower · Extension',
    about: 'A reversible strip with 26 lights and one continuous band around the base. Both towers share the same controller.'};
  return {root, upright, info, band, pool, strip, reflection, data, texture};
}

const rgb = c => Array.isArray(c) && c.length === 3 && c.every(v => Number.isInteger(v) && v >= 0 && v <= 255);
function valid(source, count) {
  if (source?.status !== 'ok' || !Array.isArray(source.colors) || source.colors.length !== count) return false;
  for (const colour of source.colors) if (!rgb(colour)) return false;
  return true;
}

function paint(T, view, colours, start) {
  const c = new T.Color(0);
  // Keep the diffuse floor constant between colour frames, including black.
  for (let i = 0; i < PER_TOWER; i++) {
    if (colours) {
      const [r, g, b] = colours[start + i];
      c.setRGB(r / 255, g / 255, b / 255, T.SRGBColorSpace);
      c.multiplyScalar(kneeScale(Math.max(c.r, c.g, c.b)));
    }
    if (!i) {
      view.band.color.setHex(colours ? 0x212125 : 0xd0d0d0);
      view.band.emissive.copy(c).multiplyScalar(4);
      view.pool.color.copy(c).multiplyScalar(.65);
    } else {
      if (i === 1) view.reflection.color.copy(c).multiplyScalar(.36);
      c.convertLinearToSRGB();
      const j = (i - 1) * 4;
      view.data[j] = Math.round(c.r * 255); view.data[j + 1] = Math.round(c.g * 255);
      view.data[j + 2] = Math.round(c.b * 255); view.data[j + 3] = 255;
    }
  }
  view.strip.color.setHex(colours ? 0x323235 : 0xd0d0d0);
  view.texture.needsUpdate = true;
}

export function paintTower(T, view, source) {
  const live = valid(source, PER_TOWER);
  paint(T, view, live ? source.colors : null, 0);
  return live;
}

export function paintTowers(T, towers, source) {
  const live = valid(source, TOWER_POSES.length * PER_TOWER);
  towers.forEach((tower, i) => {
    if (tower) paint(T, tower, live ? source.colors : null, i * PER_TOWER);
  });
  return live;
}

export function towerLightSpots(towers, device) {
  if (device?.led_count !== TOWER_POSES.length * PER_TOWER) return null;
  return towers.flatMap(tower => {
    if (!tower) return Array.from({length: PER_TOWER}, () => []);
    const band = skirtPoints(tower);
    return [band, ...Array.from({length: COUNT}, (_, i) =>
      [{of: tower.upright, at: [0, TOP + (i + .5) * (END - TOP) / COUNT, OFFSET + POST_R]}])];
  });
}

function skirtPoints(tower) {
  const spots = [];
  for (const sign of [-1, 1]) for (let i = -2; i <= 2; i++) {
    const side = sign * (HALF - .3), along = i * (HALF - R) / 2;
    spots.push({of: tower.root, at: [along, 3.6, side]}, {of: tower.root, at: [side, 3.6, along]});
  }
  return spots;
}
