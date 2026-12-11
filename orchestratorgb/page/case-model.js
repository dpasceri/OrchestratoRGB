/**
 * The black Corsair FRAME 5000D with the Cold Air Intake Kit and, where asked
 * for (`psu`), an HX1500i SHIFT in it, for the live fans view. Units: millimeters. +X front, +Y up, +Z glass
 * side; origin centered on the floor under the case. The envelope, panel
 * sizes and mount positions follow Corsair's QSG drawings; the rear's parts,
 * screws and the Y lattice's proportions were placed and measured from
 * straight-on review photographs (OC3D, TweakTown) and Corsair's product
 * shots. Small internal features are visual estimates, not manufacturing CAD.
 *
 * Built for a fast first frame: every perforated panel is one surface cut by a
 * generated distance-field texture (Corsair's Y at the front's, the rear's,
 * the slot covers', the fine panels' and the PSU's sizes) instead
 * of thousands of triangulated holes, and every fixed part is merged by
 * material, so the case is a few dozen draws. Pure geometry factory: no
 * hardware, storage, network or DOM access.
 */
export const CASE_DIMENSIONS = Object.freeze({length: 556, width: 250, height: 542});
// The PSU's back rests on the inside of the rear steel (1.4 mm at x −276).
export const PSU_CENTER = Object.freeze([-174.5, 86, 8]);
// The rear fan mount's center, from the straight-on rear photographs.
export const REAR_FAN_MOUNT = Object.freeze([-261, 392, 45]);
// The I/O window's bottom and top, from APH Networks' straight-on rear
// photograph at 1.25 mm/px (the case's height; on it the fan mount lands on
// REAR_FAN_MOUNT and the slot covers on SLOT_COVERS).
export const IO_WINDOW = Object.freeze([302, 465.5]);
// The PCI carrier's eight covers, top to bottom: each one's centre. A card's
// bracket takes the place of the covers it fills (createCaseModel's `covers`).
export const SLOT_COVERS = Object.freeze(Array.from({length: 8}, (_, i) => 289 - i * 20.3));
// The rear panel's inner face, where the covers and the cards' brackets sit
// (ATX; the board stands 2.1 mm in front of it, case-board.js).
export const SLOT_PLANE = -274.6;
// The light line across the front and the power button, measured on
// photographs of four test frames on a real one's strip. Facing
// the front, the line is one piece, left to right: the first `tail` positions
// after the strip, then the strip's thirteen LEDs from its last to its first
// (LED 0 is the right end). `span` is the part of that row of lights the line
// shows: it runs a little past the last light at the left end and stops just
// after LED 0 at the right. The line is one diffusing bar, so each light
// glows into its neighbours: a bell about `spread` LED spacings wide (two
// colours side by side blend over most of a spacing, and lights three apart
// leave no dark gap). The button has no light of its own. Three lights
// behind its ring repeat the strip's first three LEDs (`button`: which LED,
// and where on the clock face seen from the front); each one's light runs
// round the ring both ways, falling to about a quarter in a quarter turn
// (`reach`, in degrees), so the lower left of the ring, where no light sits,
// is its dimmest part.
export const FRONT_LINE = Object.freeze({tail: 2, strip: 13, span: Object.freeze([-.0204, .993]), spread: .75,
  button: Object.freeze([Object.freeze({led: 0, clock: 10.5}), Object.freeze({led: 1, clock: 1.5}), Object.freeze({led: 2, clock: 4.5})]), reach: 71});
const RING_TEXELS = 36, LINE_TEXELS = 4;   // round the ring; along the line, per light
const TAU = Math.PI * 2;

// ---- small geometry kit, shared with case-fans.js ---------------------------
export function roundedRectShape(T, path, x, y, w, h, r = 2) {
  r = Math.min(r, w / 2, h / 2); const l = x - w / 2, b = y - h / 2;
  path.moveTo(l + r, b); path.lineTo(l + w - r, b); path.quadraticCurveTo(l + w, b, l + w, b + r);
  path.lineTo(l + w, b + h - r); path.quadraticCurveTo(l + w, b + h, l + w - r, b + h);
  path.lineTo(l + r, b + h); path.quadraticCurveTo(l, b + h, l, b + h - r);
  path.lineTo(l, b + r); path.quadraticCurveTo(l, b, l + r, b); path.closePath();
  return path;
}

// One non-indexed geometry from [{geometry, matrix?, color?}]; the parts are
// not modified. Colours become a linear vertex colour when any part has one.
export function mergeGeometries(T, parts) {
  const ready = parts.map(({geometry, matrix, color}) => {
    const g = geometry.index ? geometry.toNonIndexed() : geometry.clone();
    if (matrix) g.applyMatrix4(matrix);
    if (!g.attributes.normal) g.computeVertexNormals();
    return {g, color};
  });
  const count = ready.reduce((n, {g}) => n + g.attributes.position.count, 0), colored = parts.some(p => p.color);
  const position = new Float32Array(count * 3), normal = new Float32Array(count * 3), uv = new Float32Array(count * 2);
  const color = colored ? new Float32Array(count * 3) : null;
  let at = 0;
  for (const {g, color: c} of ready) {
    const n = g.attributes.position.count;
    position.set(g.attributes.position.array, at * 3); normal.set(g.attributes.normal.array, at * 3);
    if (g.attributes.uv) uv.set(g.attributes.uv.array, at * 2);
    if (color) for (let i = 0; i < n; i++) color.set(c ?? [1, 1, 1], (at + i) * 3);
    at += n; g.dispose();
  }
  const merged = new T.BufferGeometry();
  merged.setAttribute('position', new T.BufferAttribute(position, 3));
  merged.setAttribute('normal', new T.BufferAttribute(normal, 3));
  merged.setAttribute('uv', new T.BufferAttribute(uv, 2));
  if (color) merged.setAttribute('color', new T.BufferAttribute(color, 3));
  merged.computeBoundingBox(); merged.computeBoundingSphere();
  return merged;
}

// Where a light shows, read off its drawing: the point `s` along a run of [x, z, s]
// points (an outline, `s` the distance along it and rising) as [x, z], straight
// between two of them; and the place along `axis` (0 x, 1 y, 2 z) of a geometry
// where its texture's `u` is `u`, for a geometry whose u runs straight along that
// axis (a light line's, a light bar's), from its own two points furthest apart in u.
export function pointAlong(points, s) {
  let i = 0;
  while (i < points.length - 2 && points[i + 1][2] < s) i++;
  const [x0, z0, s0] = points[i], [x1, z1, s1] = points[i + 1], k = s1 === s0 ? 0 : (s - s0) / (s1 - s0);
  return [x0 + (x1 - x0) * k, z0 + (z1 - z0) * k];
}
export function alongU(geometry, axis, u) {
  const p = geometry.attributes.position, uv = geometry.attributes.uv;
  let lo = 0, hi = 0;
  for (let i = 1; i < uv.count; i++) {if (uv.getX(i) < uv.getX(lo)) lo = i; if (uv.getX(i) > uv.getX(hi)) hi = i;}
  const u0 = uv.getX(lo), u1 = uv.getX(hi), a = p.getComponent(lo, axis), b = p.getComponent(hi, axis);
  return u1 === u0 ? a : a + (u - u0) * (b - a) / (u1 - u0);
}

// World-scale texture coordinates for the PSU's powder-coat grain: each triangle
// is projected along its dominant axis, so the grain is the same size on a
// screw head and on a side panel.
function projectUV(geometry, scale) {
  const p = geometry.attributes.position.array, n = geometry.attributes.normal.array, uv = geometry.attributes.uv.array;
  for (let i = 0, j = 0; i < p.length; i += 3, j += 2) {
    const ax = Math.abs(n[i]), ay = Math.abs(n[i + 1]), az = Math.abs(n[i + 2]);
    const [u, v] = ax >= ay && ax >= az ? [p[i + 2], p[i + 1]] : ay >= az ? [p[i], p[i + 2]] : [p[i], p[i + 1]];
    uv[j] = u / scale; uv[j + 1] = v / scale;
  }
  geometry.attributes.uv.needsUpdate = true;
}

// ---- perforations ------------------------------------------------------------
function dataTexture(T, data, w, h, anisotropy) {
  const t = new T.DataTexture(data, w, h, T.RGBAFormat, T.UnsignedByteType);
  Object.assign(t, {wrapS: T.RepeatWrapping, wrapT: T.RepeatWrapping, magFilter: T.LinearFilter, minFilter: T.LinearMipmapLinearFilter,
    generateMipmaps: true, anisotropy, needsUpdate: true});
  return t;
}
function capsule(x, y, ax, ay, r) {
  const h = Math.max(0, Math.min(1, (x * ax + y * ay) / (ax * ax + ay * ay)));
  return Math.hypot(x - ax * h, y - ay * h) - r;
}
function smin(a, b, k) {const h = Math.max(k - Math.abs(a - b), 0) / k; return Math.min(a, b) - h * h * k * .25;}
const smoothstep = (a, b, x) => {const t = Math.max(0, Math.min(1, (x - a) / (b - a))); return t * t * (3 - 2 * t);};
// One Y: three rounded arms 120° apart, stem down, filleted where they meet.
const ARMS = [Math.PI * 1.5, Math.PI / 6, Math.PI * 5 / 6].map(a => [Math.cos(a), Math.sin(a)]);
export function yHoleDistance(x, y, length, radius) {
  let d = Infinity;
  for (const [cx, cy] of ARMS) d = smin(d, capsule(x, y, cx * length, cy * length, radius), radius * .8);
  return d;
}
// Holes on a grid, in pitch units: rows `row` apart, alternate rows half a
// pitch across when staggered. Returns the signed distance to the nearest
// hole (negative inside one) anywhere on the infinite grid.
function holeGrid(hole, reach, row, stagger = true) {
  return (x, y) => {
    const j0 = Math.round(y / row);
    let d = Infinity;
    for (let j = j0 - 2; j <= j0 + 2; j++) {
      const offset = stagger && j & 1 ? .5 : 0, cy = j * row, i0 = Math.round(x - offset);
      for (let i = i0 - 1; i <= i0 + 1; i++) {
        const cx = i + offset;
        if (Math.hypot(x - cx, y - cy) - reach < d) d = Math.min(d, hole(x - cx, y - cy));
      }
    }
    return d;
  };
}
// Corsair's Y lattice: upright Ys whose rows sit 0.29 of a pitch apart and
// half a pitch across, so the arms of one row reach between the stems of the
// next and the steel left between them is a thin woven web. Measured on the
// FRAME 5000D: 21.5 mm between the Ys of a row on the front, 16.7 mm on the rear.
export const Y_ROW = .29;
// Every Y mesh on the case: [pitch in mm, arm length and arm radius in pitches].
// The roof has more steel than hole; the kit's lower panel and the cable
// side's strip are the same small Ys opened up for the side fans. The PSU's
// rear and fan grille are Corsair's Ys too: 12.2 mm, rows 3.5 mm apart,
// measured on the HX1500i SHIFT's review photographs.
export const Y_MESHES = Object.freeze({front: [21.5, .3, .075], rear: [16.7, .3, .08], slot: [9.5, .3, .08], roof: [6.4, .26, .065], side: [6.4, .29, .076],
  psu: [12.2, .3, .085]});
export function yLattice({length = .3, radius = .08} = {}) {
  return holeGrid((x, y) => yHoleDistance(x, y, length, radius), length + radius * 1.2, Y_ROW);
}
const squareGrid = (half, round) => holeGrid((x, y) => {
  const qx = Math.abs(x) - half + round, qy = Math.abs(y) - half + round;
  return Math.hypot(Math.max(qx, 0), Math.max(qy, 0)) + Math.min(Math.max(qx, qy), 0) - round;
}, half * Math.SQRT2, 1, false);
// One repeating tile of a hole grid as a distance-field alpha texture: 0 in a
// hole, 1 on steel, a soft ramp across the edge that alpha-to-coverage turns
// into a crisp, antialiased edge at any distance. `relief` also derives a
// normal map in which the steel dips into every hole, for a formed panel.
export function perforation(T, {pitch, distance, period, res = 96, relief = 0, anisotropy = 1}) {
  const w = res, h = Math.round(res * period), field = new Float32Array(w * h);
  for (let py = 0; py < h; py++) for (let px = 0; px < w; px++) field[py * w + px] = distance((px + .5) / res, (py + .5) / res);
  const alpha = new Uint8Array(w * h * 4);
  for (let i = 0; i < w * h; i++) alpha.fill(Math.round(255 * Math.min(1, Math.max(0, .5 + field[i] * res / 3))), i * 4, i * 4 + 4);
  const result = {alpha: dataTexture(T, alpha, w, h, anisotropy), tile: [pitch, pitch * period], normal: null};
  if (relief) {
    const height = (x, y) => smoothstep(0, relief, field[((y + h) % h) * w + (x + w) % w]);
    const normal = new Uint8Array(w * h * 4), strength = res * relief * .6;
    for (let py = 0; py < h; py++) for (let px = 0; px < w; px++) {
      const dx = (height(px + 1, py) - height(px - 1, py)) * strength / 2, dy = (height(px, py + 1) - height(px, py - 1)) * strength / 2, l = Math.hypot(dx, dy, 1);
      normal.set([128 - 127 * dx / l, 128 - 127 * dy / l, 128 + 127 / l, 255], (py * w + px) * 4);
    }
    result.normal = dataTexture(T, normal, w, h, anisotropy);
  }
  return result;
}
// The dust filters' fine woven mesh, as an alpha texture.
function weave(T, anisotropy) {
  const n = 16, data = new Uint8Array(n * n * 4);
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    const wire = Math.min(Math.abs(x + .5 - n / 2), Math.abs(y + .5 - n / 2)) < n * .17;
    data.set([255, 255, 255, wire ? 255 : 0], (y * n + x) * 4);
  }
  const texture = dataTexture(T, data, n, n, anisotropy);
  return texture;
}
// The PSU's fine orange-peel grain as a tileable normal map.
function powderGrain(T, anisotropy, size = 128) {
  let seed = 7; const random = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const octave = cells => Float32Array.from({length: cells * cells}, random);
  const layers = [[16, .55], [32, .3], [64, .15]].map(([cells, weight]) => ({cells, weight, values: octave(cells)}));
  const hgt = new Float32Array(size * size);
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    let v = 0;
    for (const {cells, weight, values} of layers) {
      const fx = x / size * cells, fy = y / size * cells, x0 = Math.floor(fx), y0 = Math.floor(fy), tx = fx - x0, ty = fy - y0;
      const at = (a, b) => values[((b + cells) % cells) * cells + (a + cells) % cells];
      const sx = tx * tx * (3 - 2 * tx), sy = ty * ty * (3 - 2 * ty);
      v += weight * ((at(x0, y0) * (1 - sx) + at(x0 + 1, y0) * sx) * (1 - sy) + (at(x0, y0 + 1) * (1 - sx) + at(x0 + 1, y0 + 1) * sx) * sy);
    }
    hgt[y * size + x] = v;
  }
  const data = new Uint8Array(size * size * 4);
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    const at = (a, b) => hgt[((b + size) % size) * size + (a + size) % size];
    const dx = (at(x + 1, y) - at(x - 1, y)) * 6, dy = (at(x, y + 1) - at(x, y - 1)) * 6, l = Math.hypot(dx, dy, 1);
    data.set([128 - 127 * dx / l, 128 - 127 * dy / l, 128 + 127 / l, 255], (y * size + x) * 4);
  }
  return dataTexture(T, data, size, size, anisotropy);
}
// The front's 3D-Y sheet: a grid whose steel dips into every Y, the way the
// stamping forms the opening, so the panel has real relief at a glancing view.
function formedPanel(T, width, height, pitch, distance, period, {depth = 2.4, slope = 3.4, step = 2} = {}) {
  const nx = Math.round(width / step), ny = Math.round(height / step), position = [], uv = [], index = [];
  for (let j = 0; j <= ny; j++) for (let i = 0; i <= nx; i++) {
    const x = -width / 2 + i * width / nx, y = -height / 2 + j * height / ny, u = (x + width / 2) / pitch, v = (y + height / 2) / pitch;
    const d = distance(u, v) * pitch;
    position.push(x, y, -depth * (1 - smoothstep(0, slope, d))); uv.push(u, v / period);
  }
  for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
    const a = j * (nx + 1) + i, b = a + nx + 1;
    index.push(a, a + 1, b, a + 1, b + 1, b);
  }
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.Float32BufferAttribute(position, 3)); g.setAttribute('uv', new T.Float32BufferAttribute(uv, 2));
  g.setIndex(index); g.computeVertexNormals();
  return g;
}

// Whether a line of sight from `from` reaches `to` through glass or mesh
// rather than solid steel. Approximate: the case as its outer box, each face
// open where the FRAME 5000D has glass or perforation.
const OPEN = {
  px: (x, y, z) => Math.abs(z) < 91 && y > 95 && y < 520,
  nx: (x, y, z) => (z > -20 && z < 110 && y > 321 && y < 463) || (z > -77 && z < 108 && y > 484 && y < 516),
  pz: (x, y) => (y > 200 && y < 532) || (y > 46 && y < 187),
  nz: (x, y) => x > 88 && x < 238 && y > 72 && y < 516,
  py: (x, y, z) => x > -252 && x < 248 && Math.abs(z) < 102,
  ny: () => true,
};
// Asked twelve times a frame, so it works in place, without new objects.
const BOX_MIN = [-278, 34, -125], BOX_MAX = [278, 542, 125], NEAR_FACE = ['nx', 'ny', 'nz'], FAR_FACE = ['px', 'py', 'pz'];
const origin = [0, 0, 0], ray = [0, 0, 0];
export function caseSeeThrough(from, to) {
  const o = origin, d = ray;
  o[0] = from.x; o[1] = from.y; o[2] = from.z; d[0] = to.x - from.x; d[1] = to.y - from.y; d[2] = to.z - from.z;
  let enter = -Infinity, exit = Infinity, face = null;
  for (let i = 0; i < 3; i++) {
    if (Math.abs(d[i]) < 1e-9) {if (o[i] < BOX_MIN[i] || o[i] > BOX_MAX[i]) return true; continue;}
    let t0 = (BOX_MIN[i] - o[i]) / d[i], t1 = (BOX_MAX[i] - o[i]) / d[i], f0 = NEAR_FACE[i];
    if (t0 > t1) {const t = t0; t0 = t1; t1 = t; f0 = FAR_FACE[i];}
    if (t0 > enter) {enter = t0; face = f0;}
    exit = Math.min(exit, t1);
  }
  // A line that misses the box, starts inside it or ends before it is clear.
  if (enter > exit || enter <= 0 || enter >= 1) return true;
  return OPEN[face](o[0] + d[0] * enter, o[1] + d[1] * enter, o[2] + d[2] * enter);
}

// ---- the case ----------------------------------------------------------------
export function createCaseModel(T, {anisotropy = 4, covers = [1, 2, 3, 4, 5, 6, 7, 8], psu = true} = {}) {    // psu false: no supply, no fan of one (psuFan, psuRotor null), no screws in its opening's corners
  const root = new T.Group(); root.name = psu ? 'FRAME 5000D with HX1500i SHIFT' : 'FRAME 5000D';
  root.userData = {units: 'mm', dimensions: CASE_DIMENSIONS, accuracy: 'External envelope verified; internal geometry approximate'};
  const markings = [], sockets = {};
  const grain = powderGrain(T, anisotropy);
  // Smooth satin black steel, as a real one is: no grain, a soft
  // metallic sheen; the trim a little darker and less glossy.
  const SATIN = {roughness: .36, metalness: .55};
  const coat = new T.MeshStandardMaterial({color: 0x15171a, ...SATIN});
  const inner = new T.MeshStandardMaterial({color: 0x101215, ...SATIN, side: T.DoubleSide});
  const trim = new T.MeshStandardMaterial({color: 0x0e1012, roughness: .45, metalness: .45});
  const rubber = new T.MeshStandardMaterial({color: 0x070809, roughness: .95});
  const silver = new T.MeshStandardMaterial({color: 0xa9b3bc, roughness: .32, metalness: .85});
  const yellow = new T.MeshStandardMaterial({color: 0xc6dc2c, roughness: .45, metalness: 0, emissive: 0x161a02});
  const head = new T.MeshStandardMaterial({color: 0x23262a, roughness: .3, metalness: .55});
  const slot = new T.MeshStandardMaterial({color: 0x000000, roughness: 1});
  const filter = new T.MeshStandardMaterial({color: 0x0b0d0f, roughness: .85, alphaMap: weave(T, anisotropy), transparent: true, opacity: .55,
    depthWrite: false, side: T.DoubleSide});
  filter.userData.tile = [1.3, 1.3];
  const holes = (pattern, extra = {}) => {
    // The same steel, a little less mirror-like: a sheen on thousands of
    // hole edges would sparkle as the fans' colours move.
    const material = new T.MeshStandardMaterial({color: 0x15171a, roughness: .5, metalness: .3, alphaMap: pattern.alpha, alphaTest: .5,
      alphaToCoverage: true, side: T.DoubleSide, normalMap: pattern.normal, ...extra});
    material.userData.tile = pattern.tile;
    return material;
  };
  // A material that leaves out the fans' lights, for the rear steel and the
  // parts out of the PSU's back: those lights cast no shadows.
  const outside = material => {
    material.onBeforeCompile = shader => {
      shader.fragmentShader = shader.fragmentShader.replace('#include <lights_fragment_begin>',
        T.ShaderChunk.lights_fragment_begin.replace('#if ( NUM_POINT_LIGHTS > 0 ) && defined( RE_Direct )', '#if 0'));
    };
    return material;
  };
  const yPattern = ([pitch, length, radius], res) => holes(perforation(T, {pitch, distance: yLattice({length, radius}), period: 2 * Y_ROW, res, anisotropy}));
  const [frontPitch, frontLength, frontRadius] = Y_MESHES.front, frontLattice = yLattice({length: frontLength, radius: frontRadius});
  const yFront = holes(perforation(T, {pitch: frontPitch, distance: frontLattice, period: 2 * Y_ROW, res: 128, relief: .07, anisotropy}),
    {color: 0x141619, roughness: .52, metalness: .3, normalScale: new T.Vector2(.8, .8)});
  const yRear = yPattern(Y_MESHES.rear, 112), ySlot = yPattern(Y_MESHES.slot, 80), yFine = yPattern(Y_MESHES.roof, 72), yFineOpen = yPattern(Y_MESHES.side, 72);
  // The PSU stands fan down, so the Ys of its grilles, upright fan up, hang stem up.
  const [psuPitch, psuLength, psuRadius] = Y_MESHES.psu, psuLattice = yLattice({length: psuLength, radius: psuRadius});
  // Their pressed edges catch the light, as on the front panel, but not the
  // fans' (the rear one is outside the case; the fan's faces the floor).
  const yPsu = outside(holes(perforation(T, {pitch: psuPitch, distance: (x, y) => psuLattice(x, -y), period: 2 * Y_ROW, res: 128, relief: .07, anisotropy}),
    {color: 0x15171a, roughness: .5, metalness: .3, normalScale: new T.Vector2(.8, .8)}));
  const pegboard = holes(perforation(T, {pitch: 10, distance: squareGrid(.235, .07), period: 1, res: 64, anisotropy}), {color: 0x111315});
  // Tinted tempered glass. Light through the pane is what the tint lets
  // through less what the surface reflects, which grows at a glancing angle
  // (Fresnel: Schlick, F0 0.04); the reflections add light on top of the
  // interior (premultiplied) instead of veiling it.
  const glass = new T.MeshStandardMaterial({color: 0x0b0f11, roughness: .03, metalness: 0, transparent: true, opacity: .19,
    premultipliedAlpha: true, depthWrite: false, side: T.DoubleSide, envMapIntensity: .62});
  glass.onBeforeCompile = shader => {
    shader.fragmentShader = shader.fragmentShader.replace('#include <opaque_fragment>', `
float glassF = .04 + .96 * pow( 1. - saturate( dot( normal, geometryViewDir ) ), 5. );
float glassThrough = ( 1. - diffuseColor.a ) * ( 1. - glassF );
gl_FragColor = vec4( totalDiffuse * diffuseColor.a + totalSpecular, 1. - glassThrough );`)
      .replace('#include <premultiplied_alpha_fragment>', '');
  };

  const batches = new Map(), euler = new T.Euler(), quaternion = new T.Quaternion();
  function put(material, geometry, position = [0, 0, 0], rotation = [0, 0, 0], scale = 1) {
    const matrix = new T.Matrix4().compose(new T.Vector3(...position), quaternion.setFromEuler(euler.set(...rotation)), new T.Vector3(scale, scale, scale));
    if (!batches.has(material)) batches.set(material, []);
    batches.get(material).push({geometry, matrix});
  }
  const box = (material, [x0, x1], [y0, y1], [z0, z1]) => put(material, new T.BoxGeometry(x1 - x0, y1 - y0, z1 - z0), [(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2]);
  // Rounded on the four edges along `axis`.
  function rounded(material, [x0, x1], [y0, y1], [z0, z1], radius, axis = 'y') {
    const size = {x: x1 - x0, y: y1 - y0, z: z1 - z0}, [a, b] = {x: ['z', 'y'], y: ['x', 'z'], z: ['x', 'y']}[axis];
    const g = new T.ExtrudeGeometry(roundedRectShape(T, new T.Shape(), 0, 0, size[a], size[b], radius), {depth: size[axis], bevelEnabled: false, curveSegments: 6});
    g.translate(0, 0, -size[axis] / 2);
    if (axis === 'y') g.rotateX(Math.PI / 2); else if (axis === 'x') g.rotateY(Math.PI / 2);
    put(material, g, [(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2]);
  }
  const FACING = {'+x': [0, Math.PI / 2, 0], '-x': [0, -Math.PI / 2, 0], '+y': [-Math.PI / 2, 0, 0], '-y': [Math.PI / 2, 0, 0], '+z': [0, 0, 0], '-z': [0, Math.PI, 0]};
  // Local plane axes of each facing, as world axes and signs.
  const AXES = {'+x': [['z', -1], ['y', 1]], '-x': [['z', 1], ['y', 1]], '+y': [['x', 1], ['z', -1]], '-y': [['x', 1], ['z', 1]], '+z': [['x', 1], ['y', 1]], '-z': [['x', -1], ['y', 1]]};
  const place = (facing, at, u, v) => {const p = {x: 0, y: 0, z: 0}, [[ua], [va]] = AXES[facing]; p[ua] = u; p[va] = v; p[facing[1]] = at; return [p.x, p.y, p.z];};
  // A sheet in a world rectangle, cut by world rectangles or by a custom
  // outline (`path`, in the sheet's own plane); `at` is its outer face.
  function sheet(material, facing, at, rect, cuts = [], thickness = 0) {
    const [[ua, us], [va, vs]] = AXES[facing], [u0, u1] = rect[ua], [v0, v1] = rect[va], uc = (u0 + u1) / 2, vc = (v0 + v1) / 2;
    const local = (r, axis, sign, center) => r[axis].map(n => (n - center) * sign).sort((p, q) => p - q);
    const shape = roundedRectShape(T, new T.Shape(), 0, 0, u1 - u0, v1 - v0, .01);
    for (const cut of cuts) {
      if (cut.path) {shape.holes.push(cut.path((u, v) => [(u - uc) * us, (v - vc) * vs])); continue;}
      const [a0, a1] = local(cut, ua, us, uc), [b0, b1] = local(cut, va, vs, vc);
      shape.holes.push(roundedRectShape(T, new T.Path(), (a0 + a1) / 2, (b0 + b1) / 2, a1 - a0, b1 - b0, cut.r ?? 2.5));
    }
    const g = thickness ? new T.ExtrudeGeometry(shape, {depth: thickness, bevelEnabled: false, curveSegments: 6}) : new T.ShapeGeometry(shape, 6);
    if (thickness) g.translate(0, 0, -thickness);
    put(material, g, place(facing, at, uc, vc), FACING[facing]);
  }
  // A perforated surface: one plane, its texture repeating in millimeters;
  // `origin` puts a hole's center at that world point of the plane.
  function field(material, facing, at, rect, origin = null) {
    const [[ua, us], [va]] = AXES[facing], [u0, u1] = rect[ua], [v0, v1] = rect[va], [tw, th] = material.userData.tile;
    const g = new T.PlaneGeometry(u1 - u0, v1 - v0), uv = g.attributes.uv;
    const ou = origin ? ((us > 0 ? u0 : -u1) - origin[0] * us) / tw : 0, ov = origin ? (v0 - origin[1]) / th : 0;
    for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) * (u1 - u0) / tw + ou, uv.getY(i) * (v1 - v0) / th + ov);
    put(material, g, place(facing, at, (u0 + u1) / 2, (v0 + v1) / 2), FACING[facing]);
  }
  // A sheet's `path` cut through corners in its plane's world coordinates,
  // every corner rounded by `r`.
  const roundedOutline = (corners, r) => map => {
    const p = new T.Path();
    const toward = (a, b) => {const l = Math.hypot(b[0] - a[0], b[1] - a[1]); return [a[0] + (b[0] - a[0]) * r / l, a[1] + (b[1] - a[1]) * r / l];};
    corners.forEach((corner, k) => {
      const prev = corners[(k + corners.length - 1) % corners.length], next = corners[(k + 1) % corners.length];
      const [a, b] = [toward(corner, prev), toward(corner, next)].map(([u, v]) => map(u, v));
      k ? p.lineTo(...a) : p.moveTo(...a);
      p.quadraticCurveTo(...map(...corner), ...b);
    });
    p.closePath(); return p;
  };
  const marking = (text, width, height, position, facing, style = {}) => markings.push({parent: root, label: text, width, height, position, rotation: FACING[facing], ...style});

  // Fasteners. Corsair's captive thumbscrew: a knurled black head with a deep
  // cross in its face, on the lime O-ring that keeps it off the paint; the
  // slot covers' screws are the same heads without the ring.
  const knurl = (() => {
    const s = new T.Shape(), ridges = 30;
    for (let k = 0; k < ridges * 2; k++) {
      const a = k / (ridges * 2) * TAU, r = k % 2 ? 4.95 : 5.3;
      k ? s.lineTo(Math.cos(a) * r, Math.sin(a) * r) : s.moveTo(Math.cos(a) * r, Math.sin(a) * r);
    }
    const g = new T.ExtrudeGeometry(s, {depth: 5, bevelEnabled: true, bevelThickness: .5, bevelSize: .35, bevelOffset: -.35, bevelSegments: 2, curveSegments: 1});
    g.translate(0, 0, .9); return g;
  })();
  const cross = (r, z) => [new T.BoxGeometry(r * 1.2, r * .2, .6), new T.BoxGeometry(r * .2, r * 1.2, .6)].map(g => g.translate(0, 0, z));
  const knurlCross = cross(5, 6.3);
  const oRing = new T.TorusGeometry(5.35, .62, 8, 32).translate(0, 0, .62);
  const collar = new T.CylinderGeometry(3.4, 3.4, 1, 18).rotateX(Math.PI / 2).translate(0, 0, .5);
  const pan = new T.CylinderGeometry(2.55, 2.85, 1.3, 22).rotateX(Math.PI / 2).translate(0, 0, .65);
  const panCross = cross(2.6, 1.22);
  function thumbscrew(position, facing, {ring = true, scale = 1} = {}) {
    const rotation = FACING[facing];
    put(head, knurl, position, rotation, scale);
    for (const g of knurlCross) put(slot, g, position, rotation, scale);
    put(ring ? yellow : head, ring ? oRing : collar, position, rotation, scale);
  }
  function screw(position, facing, scale = 1) {
    put(head, pan, position, FACING[facing], scale);
    for (const g of panCross) put(slot, g, position, FACING[facing], scale);
  }

  // Corner posts run to the floor as the legs; rubber pads under each.
  for (const z of [-1, 1]) {
    rounded(coat, [250, 278], [3, 532], z > 0 ? [99, 125] : [-125, -99], 5);
    rounded(coat, [-278, -262], [3, 532], z > 0 ? [120, 125] : [-125, -120], 2);
    rounded(rubber, [252, 276], [0, 3], z > 0 ? [101, 123] : [-123, -101], 4);
    rounded(rubber, [-277, -263], [0, 3], z > 0 ? [120.5, 124.5] : [-124.5, -120.5], 1.5);
    box(coat, [-262, 250], [26, 36], z > 0 ? [117, 123] : [-123, -117]);
  }
  box(coat, [-272, -262], [26, 34], [-120, 120]); box(coat, [250, 262], [26, 34], [-99, 99]);

  // Roof: a rounded cap with a recessed fine Y field; //5000 on its front band.
  {
    const ring = roundedRectShape(T, new T.Shape(), 0, 0, 556, 250, 5);
    ring.holes.push(roundedRectShape(T, new T.Path(), -2, 0, 500, 204, 4));
    const cap = new T.ExtrudeGeometry(ring, {depth: 11, bevelEnabled: true, bevelThickness: 1.5, bevelSize: 1.5, bevelOffset: -1.5, bevelSegments: 2, curveSegments: 6});
    cap.rotateX(-Math.PI / 2); cap.translate(0, 529.5, 0);
    put(coat, cap);
    field(yFine, '+y', 539, {x: [-252, 248], z: [-102, 102]});
    box(inner, [-252, 248], [528, 530], [-104, -100]); box(inner, [-252, 248], [528, 530], [100, 104]);
    marking('//5000', 26, 4.6, [262, 542.1, 82], '+y', {color: '#8c9399', font: '400 64px ui-monospace,monospace', rotation: [-Math.PI / 2, 0, Math.PI / 2]});
    // InfiniRail roof rails and the front rails the front fans hang on.
    for (const z of [-62.5, 62.5]) {
      box(inner, [-237, 237], [517, 523], [z - 6.5, z + 6.5]);
      box(inner, [249, 255], [78, 526], [z - 6.5, z + 6.5]);
      for (const y of [99.5, 224.5, 239.5, 364.5, 379.5, 504.5]) {
        box(trim, [252, 258], [y - 6, y + 6], [z - 8.5, z + 8.5]);
        screw([258, y, z], '+x', .9);
      }
    }
    for (const x of [-248, 248]) box(inner, [x - 14, x + 14], [519, 524], [-108, 108]);
  }

  // Front: the 3D-Y sheet between the posts, formed into every opening, its
  // fine filter behind, CORSAIR under it, the ARGB strip, then the I/O bar.
  // The strip closes the seam between the panel and the bar, with a dark
  // backing behind it, so nothing shows through into the case.
  sheet(trim, '+x', 270, {z: [-99, 99], y: [64.6, 528]}, [{z: [-90, 90], y: [96, 519], r: 3}], 2.5);
  box(rubber, [258, 276.6], [61, 66], [-99, 99]);
  put(yFront, formedPanel(T, 182, 425, frontPitch, frontLattice, 2 * Y_ROW), place('+x', 268.8, 0, 307.5), FACING['+x']);
  field(filter, '+x', 259, {z: [-96, 96], y: [90, 524]});
  marking('CORSAIR', 34, 4.8, [270.3, 81, 0], '+x', {color: '#7c8388'});
  rounded(trim, [262, 278.5], [34, 62.6], [-99, 99], 6, 'z');
  const lighting = {strip: null, button: null, average: [0, 0, 0]};
  {
    const n = FRONT_LINE.tail + FRONT_LINE.strip, texels = n * LINE_TEXELS;
    const data = new Uint8Array(texels * 4), texture = new T.DataTexture(data, texels, 1, T.RGBAFormat, T.UnsignedByteType);
    // How much of each light every texel of the bar shows; a bar lit in one
    // colour from end to end keeps that colour everywhere.
    const glow = Array.from({length: texels}, (_, t) => {
      const at = (t + .5) / LINE_TEXELS - .5, share = Array.from({length: n}, (_, k) => Math.exp(-((at - k) ** 2) / (2 * FRONT_LINE.spread ** 2)));
      const total = share.reduce((a, b) => a + b, 0);
      return share.map(v => v / total);
    });
    Object.assign(texture, {colorSpace: T.SRGBColorSpace, magFilter: T.LinearFilter, minFilter: T.LinearFilter, needsUpdate: true});
    // One thin diffused line along the top of the I/O bar, under the panel. Its
    // texture runs left to right looking at the front (+Z to -Z), as FRONT_LINE
    // lays it out.
    const strip = new T.Mesh(new T.BoxGeometry(1.2, 2, 196), new T.MeshStandardMaterial({color: 0x121417, roughness: .4, emissive: 0xffffff, emissiveMap: texture, emissiveIntensity: 0}));
    const uv = strip.geometry.attributes.uv, pos = strip.geometry.attributes.position;
    const [u0, u1] = FRONT_LINE.span;
    for (let i = 0; i < uv.count; i++) uv.setXY(i, u0 + (u1 - u0) * (98 - pos.getZ(i)) / 196, .5);
    strip.position.set(277.2, 63.6, 0); strip.name = 'Front ARGB strip'; root.add(strip);
    // The button's ring: a flat diffusing band. Its texture runs round it from
    // three o'clock anticlockwise, seen from the front; `weights` is how much
    // of each button light reaches every texel (the lights add up, and the
    // brightest place on the ring, with all three full, is 1).
    const ringData = new Uint8Array(RING_TEXELS * 4), ringTexture = new T.DataTexture(ringData, RING_TEXELS, 1, T.RGBAFormat, T.UnsignedByteType);
    Object.assign(ringTexture, {colorSpace: T.SRGBColorSpace, magFilter: T.LinearFilter, minFilter: T.LinearFilter, wrapS: T.RepeatWrapping, needsUpdate: true});
    const weights = Array.from({length: RING_TEXELS}, (_, j) => {
      const clock = 90 - (j + .5) * 360 / RING_TEXELS;
      const share = FRONT_LINE.button.map(light => {const d = Math.abs(((clock - light.clock * 30) % 360 + 540) % 360 - 180); return Math.exp(-d / FRONT_LINE.reach);});
      return share;
    });
    const most = Math.max(...weights.map(share => share.reduce((a, b) => a + b, 0)));
    weights.forEach(share => share.forEach((v, k) => {share[k] = v / most;}));
    const band = new T.MeshStandardMaterial({color: 0x101214, roughness: .5, emissive: 0xffffff, emissiveMap: ringTexture, emissiveIntensity: 0});
    const ring = new T.Mesh(new T.TorusGeometry(7.9, .9, 10, 72), band); ring.position.set(278.8, 48, 62); ring.rotation.y = Math.PI / 2; ring.scale.z = .4; ring.name = 'ARGB power-button ring';
    root.add(ring);
    // Its three tabs glow faintly with the light of all three together.
    const tabs = new T.MeshStandardMaterial({color: 0x101214, roughness: .5, emissive: 0x000000, emissiveIntensity: 0});
    lighting.strip = {data, texture, mesh: strip, glow}; lighting.button = {data: ringData, texture: ringTexture, material: band, weights, tabs};
  }
  put(trim, new T.CylinderGeometry(6.8, 7, 1.4, 40), [279.1, 48, 62], [0, 0, Math.PI / 2]);
  // The button's three tabs reach in from the ring, one at the bottom and two
  // above (photographs of a real one).
  for (let i = 0; i < 3; i++) {
    const a = Math.PI + i * TAU / 3;
    put(lighting.button.tabs, new T.BoxGeometry(.5, 3.8, 1.3), [279.9, 48 + Math.cos(a) * 4.9, 62 + Math.sin(a) * 4.9], [a, 0, 0]);
  }
  put(silver, new T.TorusGeometry(2.4, .4, 6, 24), [278.9, 48, 32], [0, Math.PI / 2, 0]);
  put(rubber, new T.CylinderGeometry(1.9, 1.9, .6, 18), [278.8, 48, 32], [0, 0, Math.PI / 2]);
  // The three USB-C ports, left to right looking at the front; each opening's
  // centre and outward direction is a socket a cable can be plugged into.
  for (const [i, z] of [3, -31, -63].entries()) {
    sheet(silver, '+x', 279, {z: [z - 5.4, z + 5.4], y: [45.7, 50.3]}, [{z: [z - 4.4, z + 4.4], y: [46.5, 49.5], r: 1.4}]);
    sheet(rubber, '+x', 278.6, {z: [z - 4.4, z + 4.4], y: [46.5, 49.5]});
    box(i === 2 ? yellow : trim, [278.7, 279.1], [47.6, 48.4], [z - 3.3, z + 3.3]);
    const side = ['left', 'middle', 'right'][i];
    sockets[`front-usb-c-${side}`] = {position: [279, 48, z], outward: [1, 0, 0], kind: 'usb-c', name: `the ${side} front USB-C port`};
  }

  // Glass side: the kit's upper glass with its black frit, the fine-mesh
  // lower panel, its filter and the three-fan bracket behind.
  sheet(glass, '+z', 124.3, {x: [-270, 252], y: [200, 532]});
  for (const [x, y] of [[[216, 252], [200, 532]], [[-270, -240], [200, 532]], [[-240, 216], [524, 532]], [[-240, 216], [200, 205]]]) box(trim, x, y, [123.4, 123.9]);
  sheet(coat, '+z', 124.8, {x: [-270, 252], y: [34, 198]}, [{x: [-252, 234], y: [46, 187], r: 2}], 1.6);
  field(yFineOpen, '+z', 123.6, {x: [-252, 234], y: [46, 187]});
  field(filter, '+z', 120.5, {x: [-254, 236], y: [44, 189]});
  sheet(inner, '+z', 114.6, {x: [-262, 244], y: [40, 194]}, [-149, -9, 131].map(x => ({x: [x - 64, x + 64], y: [53, 181], r: 8})), 1.5);
  box(inner, [-262, 244], [38, 41], [88, 115]); box(inner, [-262, 244], [193, 196], [88, 115]);

  // Cable side: steel, a fine Y strip over the side fans, with its filter.
  sheet(coat, '-z', -124.5, {x: [-270, 252], y: [34, 532]}, [{x: [88, 238], y: [72, 516], r: 3}], 1.6);
  field(yFineOpen, '-z', -123.5, {x: [88, 238], y: [72, 516]});
  field(filter, '-z', -120.5, {x: [86, 240], y: [70, 518]});

  // Rear, from the straight-on review photographs: the top panel's lip with
  // its CORSAIR handle, a band of Ys, the I/O window, the fan grille with its
  // notched corners and height slots, the eight-slot PCI carrier with a
  // column of knurled screws, the PSU opening and a column of Ys beside it.
  {
    const X = -276, [, fy, fz] = REAR_FAN_MOUNT, gz = 65, gy = 71.5, [, sy, sz] = PSU_CENTER;
    // The grille's outline: 100 mm wide top and bottom, the full 130 mm across
    // the middle, 143 mm tall, every corner rounded; the fan's screws sit in
    // the steel beside the narrow parts, between the height slots.
    const grille = roundedOutline([[-50, gy], [50, gy], [50, 34], [gz, 34], [gz, -34], [50, -34], [50, -gy], [-50, -gy], [-50, -34], [-gz, -34], [-gz, 34], [-50, 34]]
      .map(([z, y]) => [fz + z, fy + y]), 6);
    const slots = [-67, -56, 56, 67].flatMap(dz => [[fy + 38, fy + 68], [fy - 68, fy - 38]].map(y => ({z: [fz + dz - 2.2, fz + dz + 2.2], y, r: 2.2})));
    const straps = [[312, 392], [150, 200], [40, 72]].map(y => ({z: [-104, -95], y, r: 3}));
    const cuts = [{z: [-77, 108], y: [484, 516], r: 3}, {z: [-77, -31], y: IO_WINDOW, r: 2}, {path: grille}, ...slots, ...straps,
      {z: [-79, 35], y: [137, 300], r: 1.5}, {z: [48, 56], y: [126, 300], r: 2}, {z: [sz - 72.5, sz + 72.5], y: [sy - 35, sy + 35], r: 2},
      {z: [104, 117], y: [44, 128], r: 3}];
    // The fans' lights cast no shadows, so they would rim the edges of the
    // PSU's cutout, which the PSU closes from behind, with colour like a gap:
    // the rear steel leaves them out (its face is turned away from them).
    sheet(outside(coat.clone()), '-x', X, {z: [-120, 120], y: [34, 519]}, cuts, 1.4);
    field(yRear, '-x', X + .8, {z: [-77, 108], y: [484, 516]}, [15.5, 500]);
    field(yRear, '-x', X + .8, {z: [fz - gz, fz + gz], y: [fy - gy, fy + gy]}, [fz, fy]);
    field(yRear, '-x', X + .8, {z: [104, 117], y: [44, 128]}, [110.5, 86]);
    box(rubber, [X + 4.5, X + 6], IO_WINDOW, [-77, -31]);
    // Velcro cable straps seen through their slots, on a dark backing.
    for (const [y0, y1] of [[312, 392], [150, 200], [40, 72]]) {
      box(rubber, [X + 5, X + 6], [y0 - 2, y1 + 2], [-106, -93]);
      box(trim, [X + .6, X + 4.8], [(y0 + y1) / 2 - 7, (y0 + y1) / 2 + 7], [-103.5, -95.5]);
    }
    for (const [dz, dy] of [[-1, 1], [1, 1], [-1, -1], [1, -1]]) screw([X, fy + dy * 62.3, fz + dz * 62.3], '-x');
    // The top panel's lip, its two thumbscrews and the CORSAIR handle.
    box(coat, [-278.6, -275.4], [519, 530], [-123, 123]);
    for (const z of [-88, 88]) thumbscrew([-278, 535.5, z], '-x');
    rounded(trim, [-283, -278.4], [521, 540], [-61, 61], 6, 'x');
    rounded(trim, [-289, -283], [523.5, 538], [-38, 38], 5, 'x');
    box(rubber, [-288.6, -283.4], [521.4, 523.6], [-35, 35]);
    for (const z of [-50, 50]) screw([-283, 530.5, z], '-x', .95);
    marking('CORSAIR', 46, 5.6, [-289.1, 530.8, 0], '-x', {color: '#c4c9cd'});
    // Side-panel thumbscrews on the rear edges.
    for (const y of [513, 60]) thumbscrew([X, y, -114], '-x');
    for (const y of [513, 228, 60]) thumbscrew([X, y, 114], '-x');
    // PCI carrier: the Y-vented covers still fitted, on the panel's inner face
    // (a card's bracket fills the rest), the knurled screw column, the open
    // slot beside it and the vertical-mount rail, held by three thumbscrews.
    sheet(coat, '-x', X - 1.4, {z: [-88, 58], y: [122, 304]}, [{z: [-79, 35], y: [137, 300], r: 1.5}], 1.2);
    SLOT_COVERS.forEach((y, i) => {
      thumbscrew([X - 2.9, y, 41.5], '-x', {ring: false, scale: .76});
      if (!covers.includes(i + 1)) return;
      sheet(coat, '-x', SLOT_PLANE, {z: [-79, 35], y: [y - 10.15, y + 10.15]}, [{z: [-62, 26], y: [y - 3.7, y + 3.7], r: 1.6}], .8);
      field(ySlot, '-x', SLOT_PLANE + .3, {z: [-62, 26], y: [y - 3.7, y + 3.7]}, [-18, y]);
      box(rubber, [SLOT_PLANE - .1, SLOT_PLANE + .05], [y + 9.6, y + 10.15], [-79, 35]);
      box(rubber, [SLOT_PLANE - .6, SLOT_PLANE], [y - 2.2, y + 2.2], [-76, -71]);
    });
    box(coat, [X - 2.9, X - 1.4], [130, 302], [35, 48]);
    rounded(coat, [X - 1.6, X], [128, 300], [63, 79], 3, 'x');
    box(rubber, [X - 1.7, X - 1.5], [134, 294], [70, 72]);
    for (const [y, z, at] of [[311, -9, X], [210, -84, X - 1.4], [127, 16, X - 1.4], [229, 99, X]]) thumbscrew([at, y, z], '-x');
    // PSU bracket thumbscrews. The PSU's back rests on the steel round its
    // 145 × 70 mm cutout, a black screw in each of its corner holes (6 mm in
    // from its edges, the holes it has fan up or down).
    for (const [y, z] of [[131, -56], [37, 77]]) thumbscrew([X, y, z], '-x');
    if (psu) for (const dy of [-37, 37]) for (const dz of [-69, 69]) screw([X, sy + dy, sz + dz], '-x');
  }

  // Floor: Corsair Y steel over the bottom filter, rails for the floor fans.
  field(yRear, '+y', 34.5, {x: [-262, 250], z: [-117, 117]});
  field(filter, '-y', 30, {x: [-258, 246], z: [-114, 114]});
  for (const z of [-52.5, 52.5]) box(inner, [-72, 192], [40, 43], [z - 5, z + 5]);

  // Interior: RapidRoute pegboard tray, the side fan bracket with its rails,
  // the cable route and grommets, the top and board-side cable shrouds.
  field(pegboard, '+z', -78, {x: [-253, 49], y: [95, 493]});
  box(inner, [-255, 51], [491, 495], [-80, -76]); box(inner, [-255, 51], [93, 97], [-80, -76]);
  box(inner, [-255, -251], [95, 493], [-80, -76]);
  sheet(inner, '+z', -76, {x: [76, 236], y: [78, 524]}, [{x: [91, 221], y: [94, 508], r: 4}], 1.2);
  for (const x of [93.5, 218.5]) box(inner, [x - 5.5, x + 5.5], [86, 516], [-75, -71]);
  box(inner, [56, 72], [90, 518], [-89, -66]);
  for (const y of [200, 343]) box(rubber, [22, 42], [y - 38, y + 38], [-79, -75]);
  // The top shroud's lip ends above the motherboard's top edge (case-board.js).
  box(inner, [-239, 51], [474, 497], [-61, -59]); box(inner, [-239, 51], [495, 499], [-79, -59]);
  sheet(inner, '+z', -60, {x: [49.5, 72.5], y: [138, 438]}, [{x: [58, 64], y: [300, 410], r: 2.5}, {x: [58, 64], y: [160, 268], r: 2.5}]);

  // HX1500i SHIFT, 200 × 150 × 86 mm, traced from HWBusters' review
  // photographs. It stands fan down: Corsair's Ys over the fan; the label
  // side's white CORSAIR and HX1500i SHIFT toward the glass, where the kit's
  // mesh shows them; the SHIFT sockets toward the cable side; the spec label
  // and the iCUE LINK ports on the end inside the case. Its back is the rear
  // photograph turned over (the sails and model name print upright fan down):
  // the AC inlet's plate on the right, the rocker beside it, Ys across the
  // rest. The back rests on the rear steel, screwed through its corner holes.
  const [px, py, pz] = PSU_CENTER, psuFan = new T.Group(), psuRotor = new T.Group();
  psuFan.name = 'PSU 140 mm fan — no LEDs'; psuRotor.name = 'PSU fan rotor';
  psuFan.position.set(px, py - 36, pz); psuFan.rotation.x = Math.PI / 2;
  if (psu) {
    const psu = new T.MeshStandardMaterial({color: 0x121416, roughness: .62, metalness: .1, normalMap: grain, normalScale: new T.Vector2(.16, .16)});
    // The inlet's plate, its pins and the rocker stand out of the back,
    // outside the case, where the fans' lights cannot reach them.
    const plate = outside(new T.MeshStandardMaterial({color: 0x2a2728, roughness: .7, metalness: 0}));
    const rocker = outside(new T.MeshStandardMaterial({color: 0x101112, roughness: .35, metalness: 0}));
    const pin = outside(new T.MeshStandardMaterial({color: 0xa9b3bc, roughness: .32, metalness: .85}));
    const print = new T.MeshStandardMaterial({color: 0xd9dcde, roughness: .6, metalness: 0});
    const sticker = new T.MeshStandardMaterial({color: 0xc4c8cb, roughness: .8, metalness: 0});
    // A point of the rear photograph (u mm across from the inlet's side, v mm
    // down from the fan's edge, taken fan up) on the case, fan down.
    const rear = (u, v) => [pz + 75 - u, py - 43 + v];
    const rz = (u0, u1) => [pz + 75 - u1, pz + 75 - u0], ry = (v0, v1) => [py - 43 + v0, py - 43 + v1];
    // Corsair's sails: four sails over a curved hull, in a unit square.
    const sails = [[0, .12, .055, .53], [.14, .27, .11, .67], [.3, .47, .315, .81], [.5, 1, .53, .99]].map(([x0, x1, tx, ty]) => {
      const hull = x => .03 + .23 * x ** 1.5, s = new T.Shape();
      s.moveTo(x0, hull(x0)); s.lineTo(tx, ty); s.quadraticCurveTo(x1 + .02, (ty + hull(x1)) * .62, x1, hull(x1));
      for (let k = 1; k <= 6; k++) {const x = x1 + (x0 - x1) * k / 6; s.lineTo(x, hull(x));}
      return new T.ShapeGeometry(s, 6).translate(-.5, -.5, .02);
    });
    const logo = (size, position, facing) => {for (const g of sails) put(print, g, position, FACING[facing], size);};

    rounded(psu, [px - 98, px + 98], [py - 30, py + 43], [pz - 75, pz + 75], 3, 'x');
    box(psu, [px - 98, px + 98], [py - 30, py - 27], [pz - 75, pz + 75]);
    // The cover's seam 9 mm under the top, along the label side.
    box(slot, [px - 99, px + 99], [py + 33.7, py + 34.1], [pz + 75, pz + 75.04]);
    sheet(psu, '-y', py - 43, {x: [px - 98.05, px + 100], z: [pz - 75, pz + 75]}, [{x: [px - 92, px + 92], z: [pz - 68, pz + 68], r: 4}], 13);
    field(yPsu, '-y', py - 42.6, {x: [px - 92, px + 92], z: [pz - 68, pz + 68]});
    // Back: the vent wraps under the inlet's plate and the rocker.
    const vent = [[9.5, 68], [60.5, 68], [60.5, 12.5], [146.5, 12.5], [146.5, 84.5], [9.5, 84.5]].map(([u, v]) => rear(u, v));
    // Its plate has no cut walls for the fans' lights to rim; a thin skirt
    // joins it to the body and the fan side's panel, which stops behind the
    // vent's black backing.
    sheet(psu, '-x', px - 100, {z: [pz - 75, pz + 75], y: [py - 43, py + 43]}, [{path: roundedOutline(vent, 1.5)}]);
    sheet(psu, '-x', px - 99.9, {z: [pz - 75, pz + 75], y: [py - 43, py + 43]}, [{z: [pz - 74, pz + 74], y: [py - 42, py + 42], r: 1}], 1.9);
    field(yPsu, '-x', px - 99.2, {z: rz(9.5, 146.5), y: ry(12.5, 84.5)}, rear(67, 17));
    box(slot, [px - 98.3, px - 98.05], ry(10, 84.5), rz(9.5, 146.5));
    put(slot, new T.CircleGeometry(1.8, 16), [px - 100.05, ...rear(6, 70).reverse()], FACING['-x']);
    rounded(plate, [px - 101.6, px - 100], ry(14, 67), rz(12, 43), 2.5, 'x');
    box(rubber, [px - 101.75, px - 101.5], ry(26, 56), rz(17, 38.5));
    for (const [u, v0, v1] of [[24, 37, 43], [31.5, 31.5, 36.5], [31.5, 44.5, 49.5]]) box(pin, [px - 102, px - 101.6], ry(v0, v1), rz(u - .6, u + .6));
    for (const v of [19.5, 62.5]) screw([px - 101.6, ...rear(27, v).reverse()], '-x', .55);
    box(rocker, [px - 102.6, px - 100], ry(28, 48), rz(44.5, 59));
    rounded(rocker, [px - 104, px - 102.6], ry(30, 46), rz(46.5, 57), 1.2, 'x');
    const [mz] = rear(51.75, 0);
    box(print, [px - 104.15, px - 104], ry(34, 37), [mz - .35, mz + .35]);
    put(print, new T.TorusGeometry(1.3, .3, 6, 20), [px - 104.05, py - 43 + 43, mz], FACING['-x']);
    logo(10, [px - 100.05, ...rear(53.5, 56.5).reverse()], '-x');
    marking('// HX1500i', 14, 3.4, [px - 100.05, ...rear(52, 27.2).reverse()], '-x', {color: '#8e9499', font: '600 64px system-ui,sans-serif'});
    // Label side, toward the glass.
    logo(10, [px - 82.6, py - 5, pz + 75.05], '+z');
    marking('CORSAIR', 36, 6.9, [px - 59, py - 7, pz + 75.05], '+z', {color: '#e6e9eb', font: '600 64px system-ui,sans-serif'});
    marking('HX1500i', 82, 23.4, [px + 40.5, py - 4.6, pz + 75.05], '+z', {color: '#eef0f2', font: '650 64px system-ui,sans-serif'});
    marking('SHIFT', 16.4, 9.5, [px + 87.4, py - 4.8, pz + 75.05], '+z', {color: '#eef0f2', font: '600 64px system-ui,sans-serif', rotation: [0, 0, -Math.PI / 2]});
    // Inner end: the spec label, and the iCUE LINK, USB-C and tach ports by the sockets' side.
    sheet(psu, '+x', px + 100, {z: [pz - 75, pz + 75], y: [py - 43, py + 43]}, [], 2);
    box(sticker, [px + 100, px + 100.2], [py - 36, py + 38], [pz - 48, pz + 70]);
    marking('CORSAIR', 28, 5, [px + 100.25, py + 30, pz + 11], '+x', {color: '#3a3e42'});
    marking('HX1500i', 36, 11, [px + 100.25, py - 26, pz + 11], '+x', {color: '#26292c', font: '700 64px system-ui,sans-serif'});
    for (const y of [4, 21]) rounded(rubber, [px + 100, px + 101], [py + y, py + y + 13], [pz - 66, pz - 58], 1.2, 'x');
    rounded(silver, [px + 100, px + 100.6], [py - 13, py - 4], [pz - 63.6, pz - 60.4], 1.5, 'x');
    box(rubber, [px + 100, px + 100.5], [py - 25, py - 19], [pz - 64, pz - 60]);
    for (let i = 0; i < 7; i++) {
      const blade = new T.Shape(); blade.moveTo(13, -7); blade.quadraticCurveTo(47, -26, 64, -5); blade.quadraticCurveTo(53, 19, 14, 10); blade.closePath();
      const vane = new T.Mesh(new T.ShapeGeometry(blade, 8), trim); vane.rotation.z = i * TAU / 7; psuRotor.add(vane);
    }
    const hubMesh = new T.Mesh(new T.CylinderGeometry(17, 17, 8, 32), rubber); hubMesh.rotation.x = Math.PI / 2; psuRotor.add(hubMesh);
    psuFan.add(psuRotor); root.add(psuFan);
  }

  for (const [material, parts] of batches) {
    const geometry = mergeGeometries(T, parts);
    if (material.normalMap === grain) projectUV(geometry, 26);
    const mesh = new T.Mesh(geometry, material);
    mesh.castShadow = !material.transparent; mesh.receiveShadow = true;
    mesh.name = material === glass ? 'Tinted tempered glass' : `Case parts (${material.uuid.slice(0, 4)})`;
    if (material === glass) mesh.renderOrder = 2;
    root.add(mesh);
  }
  psuRotor.traverse(o => {if (o.isMesh) o.castShadow = o.receiveShadow = true;});
  return {root, psuFan: psu ? psuFan : null, psuRotor: psu ? psuRotor : null, lighting, markings, glass, sockets};
}

// The front light line and the power button from the strip's observed pixels,
// laid out as FRONT_LINE says: `source.colors` are the strip's own LEDs,
// `source.tail` the positions after them. The strip has thirteen LEDs; a
// mapped zone of another length is spread along them rather than refused.
// Light is mixed as light (not as stored numbers).
// On the button an LED's number is how long it is on (its PWM duty), so its
// light is in proportion to the number, with no screen gamma: at a third of
// full the button still glows at a third, as it is seen by eye on a real one
// (bright red in ember, bright blue in beads, a dimmer blue in firefly), not
// at the tenth a screen colour of that number would give. The RAM is drawn
// the same way (case-ram.js). `knee` is the fans' display knee
// (case-fans.js), which keeps a bright light its own colour.
const RING_GAIN = 3.1, TABS_GAIN = .78;
const encode = v => Math.round(255 * Math.min(1, Math.max(0, v <= .0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - .055)));
export function paintCaseLighting(T, model, source, knee = () => 1) {
  const rgb = c => Array.isArray(c) && c.length === 3 && c.every(v => Number.isInteger(v) && v >= 0 && v <= 255);
  const live = source?.status === 'ok' && Array.isArray(source.colors) && source.colors.length > 0 && source.colors.every(rgb);
  const {strip, button} = model.lighting, {tail: shown, strip: leds} = FRONT_LINE, sum = [0, 0, 0], n = shown + leds;
  const after = live && Array.isArray(source.tail) ? source.tail : [];
  const light = c => (c / 255) ** 2.2, stored = v => Math.round(v ** (1 / 2.2) * 255);
  // The row of lights, left to right facing the front, as light.
  let tail = false;
  const row = Array.from({length: n}, (_, k) => {
    if (live && k >= shown) return source.colors[Math.floor((n - 1 - k) * source.colors.length / leds)].map(light);
    if (!rgb(after[shown - 1 - k])) return [0, 0, 0];
    tail = true; return after[shown - 1 - k].map(light);
  });
  for (const color of row) for (let c = 0; c < 3; c++) sum[c] += color[c] / n;
  for (let t = 0; t < strip.glow.length; t++) {
    const share = strip.glow[t];
    for (let c = 0; c < 3; c++) {
      let total = 0;
      for (let k = 0; k < n; k++) total += row[k][c] * share[k];
      strip.data[t * 4 + c] = stored(total);
    }
    strip.data[t * 4 + 3] = 255;
  }
  strip.texture.needsUpdate = true;
  strip.mesh.material.emissiveIntensity = live ? 1.6 : 0;
  const lit = live && FRONT_LINE.button.every(({led}) => rgb(source.colors[led]));
  const lights = lit ? FRONT_LINE.button.map(({led}) => source.colors[led].map(c => c / 255)) : [];
  for (let j = 0; j < button.weights.length; j++) {
    const mix = [0, 1, 2].map(c => lights.reduce((total, color, k) => total + color[c] * button.weights[j][k], 0));
    const scale = knee(Math.max(...mix));
    button.data.set([...mix.map(v => encode(v * scale)), 255], j * 4);
  }
  button.texture.needsUpdate = true;
  button.material.emissiveIntensity = lit ? RING_GAIN : 0;
  const mean = [0, 1, 2].map(c => lights.reduce((total, color) => total + color[c], 0) / (lights.length || 1)), scale = knee(Math.max(...mean));
  button.tabs.emissive.setRGB(...mean.map(v => v * scale));
  button.tabs.emissiveIntensity = lit ? TABS_GAIN : 0;
  model.lighting.average = sum;
  return {strip: live, tail};
}

// Where each of the strip's lights shows on the case, by the strip's entry in the
// lights' layout (`device`: its zones, as stripReadout reads them), laid out as
// paintCaseLighting lays them: a list for each single light, in its own order, of its
// spots. Along the front light line each position shows at its middle on the line
// ({of: the line, at: a point in its frame}), left to right facing the front: the
// first positions after the strip, then the strip's own LEDs from its last to its first
// (a zone of another length spread over the strip's places as paintCaseLighting spreads
// it). The strip's first three LEDs also show on the power button's ring, each at its
// clock seen from the front ({of: the ring}). The rest of the strip shows nowhere on the
// case and has none. Only read: nothing of the case changes.
export function stripLightSpots(model, device) {
  const count = device?.led_count, line = model?.lighting?.strip?.mesh, band = model?.lighting?.button?.material;
  if (!line || !Number.isInteger(count) || count < 1) return null;
  const zone = Array.isArray(device.zones) ? device.zones.find(z => z?.name === 'strip') : null;
  const start = Number.isInteger(zone?.start) ? zone.start : 0, length = Number.isInteger(zone?.count) ? zone.count : count;
  const own = Math.max(0, Math.min(length, count - start)), after = zone ? Math.max(0, count - start - length) : 0;
  const {tail: shown, strip: leds} = FRONT_LINE, n = shown + leds, lights = Array.from({length: count}, () => []);
  for (let k = 0; k < n; k++) {
    const spot = {of: line, at: [0, 0, alongU(line.geometry, 2, (k + .5) / n)]};
    if (k >= shown) {if (own) lights[start + Math.floor((n - 1 - k) * own / leds)].push(spot);}
    else if (shown - 1 - k < after) lights[start + length + shown - 1 - k].push(spot);
  }
  let ring = null;
  model.root.traverse(object => {if (object.isMesh && band && object.material === band) ring = object;});
  if (ring && FRONT_LINE.button.every(({led}) => led < own)) {
    // round the ring from three o'clock anticlockwise, seen from the front, as its texture runs
    const r = ring.geometry.parameters.radius;
    for (const {led, clock} of FRONT_LINE.button) {
      const a = (90 - clock * 30) * Math.PI / 180;
      lights[start + led].push({of: ring, at: [r * Math.cos(a), r * Math.sin(a), 0]});
    }
  }
  return lights;
}
