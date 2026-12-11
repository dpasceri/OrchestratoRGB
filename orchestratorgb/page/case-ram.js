/**
 * The memory, each stick standing in the DIMM slot the board reports it
 * in (the stream's `memory` event, from the firmware's memory table), the lit
 * ones also named by their light's `slot` and lit LED by LED from the stream:
 * G.Skill Trident Z RGB DDR4-3200 CL14 (F4-3200C14-16GTZR) and the unlit
 * Ripjaws V Black DDR4-3600 CL14 (F4-3600C14-16GVKA). A stick of a series not
 * drawn here stands as a plain DIMM, with a light bar along its top when a
 * light names its slot. Units: case millimeters (+X front, +Y up,
 * +Z glass side), as case-model.js.
 *
 * Sources: G.Skill's straight-on product photographs, measured at 5.43 px/mm
 * from the DDR4 standard's 133.35 mm length. Trident Z RGB (44 mm, which the
 * photograph agrees with): the heatspreader's two halves and the seam between
 * them, the frosted light bar along the top with three aluminium fins on it,
 * the taller end with its two slanted slots the bar shows through, and the
 * logos; G.Skill's angled photographs show the fins' bright tops and the
 * light along the tall end's top. Ripjaws V (G.Skill's 42 mm; the
 * photograph, taken from a little above, is scaled up to it): the sloped
 * wings at the ends with their slots, the fangs, the ears either side of the
 * middle, the V-shaped grooves and the dark logo panel. A photograph of real
 * ones through the glass shows the sticks from above: the Trident Z's
 * lit bar along its whole top, stepping across at the middle, its tall end
 * up and its fins down on the CPU side, the small G.SKILL on the bar's top
 * and the Ripjaws V's on its top; the tall end up and the fins down were
 * also seen by eye. Thicknesses across and the LEDs' even
 * spacing along the bar are estimates. Seen by eye on a real one, its first
 * LED alone lit: the first LED is at the stick's top end. `createRamStick`
 * gives the same stick unplaced, for a board this module does not place
 * (case-second-ram.js).
 * Pure geometry: no DOM, network or hardware access.
 */
import { kneeScale } from './case-fans.js';
import { mergeGeometries, alongU } from './case-model.js';
import { DIMM_SLOTS, DIMM_RUN, BOARD_REAR, BOARD_TOP, BOARD_FACE } from './case-board.js';

// Every stick is a standard DDR4 DIMM this long; height and thickness are
// its heatspreader's.
export const DIMM_LENGTH = 133.35;
export const RAM_MODELS = Object.freeze({
  'Trident Z RGB': Object.freeze({height: 44, thickness: 7.6, lit: true}),
  'Ripjaws V': Object.freeze({height: 42, thickness: 7, lit: false}),
});
const PLAIN = Object.freeze({height: 35, thickness: 6.5});
// Along the Trident Z from its finned end (x) and up from its contacts (y),
// in millimeters: the heatspreader's run and lower edge, the seam between its
// halves, the light bar and the fins on it (their right edges flare toward
// the bar), the tall end's slanted edge and its two slots, each [top centre,
// bottom centre].
const SPREADER = [2.2, 130.9], FOOT = 5.7, SEAM = [63.9, 66.3], BAR = [32.6, 39.8];
const FINS = [[5.5, 19.9], [23.8, 32.8], [36.6, 58.9]], FIN_TOP = 42.9, FLARE = 1.4;
const EDGE = [[67.5, BAR[0]], [75.2, 44]], SLOTS = [[100.4, 94.1], [115.2, 108.7]], SLOT_WIDTH = 3.3;
// Across it, from above: the fins stand on the bar's back half, and the tall
// end is a thick front plate (the logo's) and a thin back one with the bar
// rising between them to the top, so the lit top steps across at the middle.
const FRONT = 3.2, BACK = .8, FIN_WIDTH = 3.2;
const PCB = {height: 31.25, thickness: 1.2};
// The Ripjaws V's left half, mirrored at the middle: its top from the wing's
// end up the wing, the slit to the fang, the fang, the notch to the ear, the
// ear and the step down to the middle; the slot across each wing; the V's
// outer arms and its inner frame; the logo panel.
const RIPJAWS = {
  foot: 8.05,
  top: [[2, 8.05], [2, 27.2], [.8, 27.2], [.8, 33.4], [20.5, 37.24], [22.3, 34], [22.8, 34], [21.2, 39.33], [30.9, 41.43],
    [33.4, 37.66], [33.4, 42], [42.6, 42], [44.3, 38.5], [45, 38.5], [45.4, 39.69]],
  slot: [[2.6, 28.03], [24.8, 29.5]],
  arm: [[22.6, 34], [34.9, 8.05]],
  frame: [[33.6, 37.14], [41.4, 17.68]],
  panel: [[37.2, 36.82], [41.45, 20.61]],
};
// How deep every stick's contacts sit: the Trident Z's heatspreader rests on
// the slot's top. In the case a stick runs up the board from its finned end,
// stands up out of it, its logo face toward the case's front, away from the CPU.
const SEAT = DIMM_RUN.height + .1 - FOOT, BASIS = [[0, 1, 0], [0, 0, 1], [1, 0, 0]];
// Texels along a light bar, its brightness beside the fans' loops, and the
// light it throws on its neighbours and the board: how far, and how strong.
const TEXELS = 48, GAIN = 9, GLOW_REACH = 110, GLOW = 320;
const TAU = Math.PI * 2, ON_TOP = [-Math.PI / 2, 0, 0];
// An LED's value is its PWM duty: light in proportion to the number, with no
// screen gamma, so a stick lit at 28 of 255 still glows at 11 % of full, as a
// photograph of a real one shows, not the 1 % a screen colour of 28 would give.
const DUTY = Float32Array.from({length: 256}, (_, i) => i / 255);
const encode = v => Math.round(255 * Math.min(1, Math.max(0, v <= .0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - .055)));
const rgb = c => Array.isArray(c) && c.length === 3 && c.every(v => Number.isInteger(v) && v >= 0 && v <= 255);
const hasSlot = slot => typeof slot === 'string' && Object.hasOwn(DIMM_SLOTS, slot);

// Observed colours only, spread evenly along the bar from its first LED's
// end and blended in linear light: brightest at each LED, softer between, the
// ends holding the end LEDs' colours. Any LED count fills the whole bar.
export function fillRamLight(data, colors) {
  data.fill(0);
  if (!colors?.length) return;
  const n = colors.length;
  for (let j = 0; j < TEXELS; j++) {
    const p = Math.min(n - 1, Math.max(0, (j + .5) / TEXELS * n - .5)), k = Math.floor(p), f = p - k;
    const a = colors[k], b = colors[Math.min(n - 1, k + 1)], w = f * f * (3 - 2 * f), spot = .84 + .16 * Math.cos(f * TAU);
    const t0 = (DUTY[a[0]] * (1 - w) + DUTY[b[0]] * w) * spot, t1 = (DUTY[a[1]] * (1 - w) + DUTY[b[1]] * w) * spot,
      t2 = (DUTY[a[2]] * (1 - w) + DUTY[b[2]] * w) * spot, scale = kneeScale(Math.max(t0, t1, t2));
    data[j * 4] = encode(t0 * scale); data[j * 4 + 1] = encode(t1 * scale); data[j * 4 + 2] = encode(t2 * scale);
    data[j * 4 + 3] = 255;
  }
}

// ---- geometry, shared by every stick of a model -----------------------------
const box = (T, [x0, x1], [y0, y1], half) => new T.BoxGeometry(x1 - x0, y1 - y0, 2 * half).translate((x0 + x1) / 2, (y0 + y1) / 2, 0);
function prism(T, points, half) {
  const g = new T.ExtrudeGeometry(new T.Shape(points.map(([x, y]) => new T.Vector2(x, y))), {depth: 2 * half, bevelEnabled: false});
  return g.translate(0, 0, -half);
}
const merge = (T, parts) => mergeGeometries(T, parts.map(geometry => ({geometry})));
const mirror = points => points.map(([x, y]) => [DIMM_LENGTH - x, y]);
// A flat line `width` wide through `points`, laid on both faces of a stick
// `half` thick: grooves and panel frames.
function lines(T, runs, width, half) {
  const parts = [];
  for (const points of runs) for (let i = 1; i < points.length; i++) {
    const [[x0, y0], [x1, y1]] = [points[i - 1], points[i]], length = Math.hypot(x1 - x0, y1 - y0);
    for (const z of [half + .03, -half - .03]) {
      const g = new T.BoxGeometry(length + width, width, .06).rotateZ(Math.atan2(y1 - y0, x1 - x0));
      parts.push(g.translate((x0 + x1) / 2, (y0 + y1) / 2, z));
    }
  }
  return merge(T, parts);
}
// A flat outline laid on both faces of a stick `half` thick.
const faces = (T, points, half) => merge(T, [half + .02, -half - .07].map(z => prism(T, points, .025).translate(0, 0, z + .025)));
// The Trident Z's tall end plates from the heatspreader's foot: the seam
// side, the slanted edge up to the top, and the two slots cut down to the
// bar's foot.
function tallEnd(height) {
  const points = [[SEAM[1], FOOT], [SPREADER[1], FOOT], [SPREADER[1], height]];
  for (const [top, bottom] of [...SLOTS].reverse())
    points.push([top + SLOT_WIDTH / 2, height], [bottom + SLOT_WIDTH / 2, BAR[0]], [bottom - SLOT_WIDTH / 2, BAR[0]], [top - SLOT_WIDTH / 2, height]);
  points.push(EDGE[1], EDGE[0], [SEAM[1], BAR[0]]);
  return points;
}
// A light bar's texture runs along the stick from x0, its first LED's end, to x1.
function alongBar(geometry, [x0, x1]) {
  const position = geometry.attributes.position, uv = geometry.attributes.uv;
  for (let i = 0; i < position.count; i++) uv.setXY(i, (position.getX(i) - x0) / (x1 - x0), .5);
  return geometry;
}
const material = (T, name, options) => {const m = new T.MeshStandardMaterial(options); m.name = name; return m;};
const pcb = T => [box(T, [0, DIMM_LENGTH], [0, PCB.height], PCB.thickness / 2), material(T, 'DIMM PCB', {color: 0x111316, roughness: .72, metalness: .05})];
const BUILD = {
  'Trident Z RGB'(T, {height, thickness}) {
    const half = thickness / 2, plate = (depth, z) => prism(T, tallEnd(height), depth / 2).translate(0, 0, z);
    const spreader = [box(T, [SPREADER[0], SEAM[0]], [FOOT, BAR[0]], half), box(T, [SEAM[1], SPREADER[1]], [FOOT, BAR[0]], half - .05),
      plate(FRONT, half - FRONT / 2), plate(BACK, BACK / 2 - half)];
    const finZ = .2 + FIN_WIDTH / 2 - half;
    const fins = FINS.map(([x0, x1]) => prism(T, [[x0, BAR[1]], [x1 + FLARE, BAR[1]], [x1, FIN_TOP], [x0, FIN_TOP]], FIN_WIDTH / 2).translate(0, 0, finZ));
    // Each fin's two polished top edges, bright either side of its dark top.
    const caps = FINS.flatMap(([x0, x1]) => [-1, 1].map(side => box(T, [x0, x1], [FIN_TOP - .1, FIN_TOP + .15], .3).translate(0, 0, finZ + side * (FIN_WIDTH / 2 - .3))));
    // The bar's light: the bar across the whole width along the finned half,
    // then rising between the tall end's plates to its top, showing through
    // its slots. Its texture runs from the tall end, where the first LED is.
    const rise = [[SEAM[1], BAR[0]], [SPREADER[1] - .1, BAR[0]], [SPREADER[1] - .1, height - .2], [EDGE[1][0] - 1.5, height - .2], [SEAM[1], BAR[1]]];
    const between = prism(T, rise, (thickness - FRONT - BACK) / 2 + .05).translate(0, 0, (BACK - FRONT) / 2);
    const light = alongBar(merge(T, [box(T, [SPREADER[0], EDGE[1][0]], BAR, half - .1), between]), [SPREADER[1], SPREADER[0]]);
    const face = half + .1, logo = {color: '#e4e6e8', font: 'italic 800 64px system-ui,sans-serif'}, ink = {color: '#141518', font: '700 64px system-ui,sans-serif'};
    const marks = [{label: 'TRIDENT Z', width: 46, height: 6.5, position: [98.9, 26.5, face], ...logo},
      {label: 'RGB', width: 12.9, height: 3, position: [115.5, 21.6, face], ...logo},
      {label: 'G.SKILL', width: 20.8, height: 2.6, position: [18.5, 35.9, face], ...ink},
      // The small one on the bar's top, in front of the fins by the seam.
      {label: 'G.SKILL', width: 6.6, height: 1.5, position: [63.4, BAR[1] + .05, (.2 + FIN_WIDTH) / 2], rotation: ON_TOP, ...ink}];
    return {parts: [
      [merge(T, spreader), material(T, 'Trident Z heatspreader', {color: 0x17181b, roughness: .36, metalness: .7})],
      [merge(T, fins), material(T, 'Trident Z fins', {color: 0x2c2e32, roughness: .32, metalness: .75})],
      [merge(T, caps), material(T, 'Trident Z fin edges', {color: 0xc4c9ce, roughness: .3, metalness: .55})],
      [box(T, SEAM, [FOOT, BAR[0]], half - .3), material(T, 'Trident Z seam', {color: 0x3c3f44, roughness: .4, metalness: .6})],
      pcb(T),
    ], light, marks};
  },
  'Ripjaws V'(T, {thickness}) {
    const half = thickness / 2, R = RIPJAWS;
    const outline = [...R.top, ...mirror(R.top).reverse()];
    const [[s0, t0], [s1, t1]] = R.slot, [[p0, q0], [p1, q1]] = R.panel;
    const grooves = lines(T, [R.arm, mirror(R.arm), [R.frame[0], R.frame[1], ...mirror(R.frame).reverse()]], .45, half);
    const slots = merge(T, [[s0, s1], [DIMM_LENGTH - s1, DIMM_LENGTH - s0]].map(x => faces(T, [[x[0], t0], [x[1], t0], [x[1], t1], [x[0], t1]], half)));
    const panel = faces(T, [[p0, q0], [DIMM_LENGTH - p0, q0], [DIMM_LENGTH - p1, q1], [p1, q1]], half);
    const marks = [];
    for (const [z, turn] of [[half + .1, 0], [-half - .1, Math.PI]]) marks.push(
      {label: 'G.SKILL', width: 10, height: 1.9, position: [50.2, 30.1, z], rotation: [0, turn, 0], color: '#d63a2c', font: '700 64px system-ui,sans-serif'},
      {label: 'RIPJAWS V', width: 34.5, height: 4.8, position: [75.6, 30.3, z], rotation: [0, turn, 0], color: '#e8e9eb', font: '800 64px system-ui,sans-serif'},
      {label: 'DDR4', width: 5.5, height: 1.5, position: [90.4, 34.4, z], rotation: [0, turn, 0], color: '#e8e9eb', font: 'italic 700 64px system-ui,sans-serif'});
    // And along the middle of its top, as a photograph of a real one shows.
    marks.push({label: 'G.SKILL', width: 15.5, height: 2.6, position: [DIMM_LENGTH / 2, R.top.at(-1)[1] + .05, 0], rotation: ON_TOP, color: '#e8e9eb', font: '700 64px system-ui,sans-serif'});
    // Cuts read black: a dark dielectric would reflect more than the metal round it.
    const dark = material(T, 'Ripjaws V grooves', {color: 0x020203, roughness: 1, metalness: 1});
    return {parts: [
      [prism(T, outline, half), material(T, 'Ripjaws V heatspreader', {color: 0x1d1e22, roughness: .46, metalness: .55})],
      [merge(T, [grooves, slots]), dark],
      [panel, material(T, 'Ripjaws V logo panel', {color: 0x0c0c0e, roughness: .22, metalness: .3})],
      pcb(T),
    ], marks};
  },
};
// A stick of a series not drawn here: its PCB under a plain black
// heatspreader, its top a light bar when it is lit.
function plain(T, {height, thickness}, lit) {
  const run = [2, DIMM_LENGTH - 2], top = lit ? height - 4 : height;
  return {parts: [[box(T, run, [FOOT, top], thickness / 2), material(T, 'DIMM heatspreader', {color: 0x18191c, roughness: .5, metalness: .4})], pcb(T)],
    light: lit ? alongBar(box(T, run, [top, height], thickness / 2 - .3), [...run].reverse()) : null, marks: []};
}
// The model's kit, by name; a plain one, lit or not, for any other.
const kits = new WeakMap();
const kitKey = (model, lit) => Object.hasOwn(RAM_MODELS, model) ? model : lit ? 'plain lit' : 'plain';
function kit(T, key) {
  if (!kits.has(T)) kits.set(T, new Map());
  const cache = kits.get(T);
  if (!cache.has(key)) {
    const size = RAM_MODELS[key] ?? PLAIN, value = Object.hasOwn(BUILD, key) ? BUILD[key](T, size) : plain(T, size, key === 'plain lit');
    cache.set(key, {...value, size, shared: new Set([...value.parts.flat(), value.light].filter(Boolean))});
  }
  return cache.get(key);
}

// One stick in its own frame: along it from its first end (x: the Trident
// Z's finned end, the Ripjaws V's G.SKILL end), up from its contacts (y), the
// face G.Skill's photographs show toward +z. A lit model's bar gets its own
// light texture and material, and a light over its middle to throw its colour
// round it; the logos go back to the view to print (markings, as
// case-board.js's).
function buildStick(T, model, key) {
  const k = kit(T, key), root = new T.Group();
  for (const [geometry, m] of k.parts) {
    const mesh = new T.Mesh(geometry, m); mesh.name = m.name; mesh.castShadow = mesh.receiveShadow = true; root.add(mesh);
  }
  const view = {id: null, slot: null, model, key, root, kit: k, material: null, light: null, glow: null, markings: [], live: false};
  if (k.light) {
    const data = new Uint8Array(TEXELS * 4);
    const texture = new T.DataTexture(data, TEXELS, 1, T.RGBAFormat, T.UnsignedByteType);
    Object.assign(texture, {colorSpace: T.SRGBColorSpace, wrapS: T.ClampToEdgeWrapping, wrapT: T.ClampToEdgeWrapping, magFilter: T.LinearFilter, minFilter: T.LinearFilter, needsUpdate: true});
    view.material = material(T, `${model} light bar`, {color: 0x15181c, roughness: .45, metalness: 0, emissive: 0xffffff, emissiveMap: texture, emissiveIntensity: 0});
    view.light = {data, texture};
    const bar = new T.Mesh(k.light, view.material); bar.name = 'Light bar'; bar.castShadow = bar.receiveShadow = true; root.add(bar);
    view.glow = new T.PointLight(0x000000, 0, GLOW_REACH, 1); view.glow.name = 'Light bar glow';
    view.glow.position.set(DIMM_LENGTH / 2, k.size.height + 3, 0); root.add(view.glow);
  }
  for (const mark of k.marks) view.markings.push({parent: root, rotation: [0, 0, 0], ...mark});
  return view;
}
// One stick standing in this PC's board, in the slot named.
function createStick(T, slot, model, key) {
  const view = buildStick(T, model, key), root = view.root;
  view.slot = slot;
  const [top, bottom] = DIMM_RUN.v;
  root.position.set(BOARD_REAR + DIMM_SLOTS[slot], BOARD_TOP - (top + bottom + DIMM_LENGTH) / 2, BOARD_FACE + SEAT);
  root.quaternion.setFromRotationMatrix(new T.Matrix4().makeBasis(...BASIS.map(axis => new T.Vector3(...axis))));
  root.name = `${model ?? 'DIMM'} · ${slot}`;
  return view;
}
// The same stick for a board this module does not place (the other PC's on
// the desk, case-second-ram.js): a model drawn here, else a plain one, lit only when
// asked, in its own frame. Whoever takes it stands it in its slot.
export function createRamStick(T, model, {lit = false} = {}) {
  const name = typeof model === 'string' ? model : null, view = buildStick(T, name, kitKey(name, lit));
  view.root.name = name ?? 'DIMM';
  return view;
}
function dropStick(rack, view) {
  // Its own bar and the view's printed logos go with it; the kit stays.
  view.root.traverse(o => {if (o.isMesh) for (const part of [o.geometry, o.material.map, o.material]) if (part && !view.kit.shared.has(part)) part.dispose();});
  view.light?.texture.dispose(); view.glow?.dispose(); rack.root.remove(view.root);
}

// The view's sticks: one per slot the board reports a stick in or a `ram`
// light names, by slot; `sticks` holds the lit ones by light id, to paint.
export function createCaseRam(T) {
  const root = new T.Group(); root.name = 'RAM';
  return {root, slots: new Map(), sticks: new Map(), modules: [], devices: []};
}
// From the stream's `memory` event: every stick on the board and its slot.
export function setRamModules(T, rack, memory) {
  rack.modules = Array.isArray(memory?.modules) ? memory.modules : [];
  return fill(T, rack);
}
// From the lighting layout: the `ram` lights and the slots they name.
export function setRamSlots(T, rack, devices) {
  rack.devices = Array.isArray(devices) ? devices : [];
  return fill(T, rack);
}
// A stick in each slot either source names, of the model the board reports
// there (else the light's own), tied to the first light that names its slot;
// none elsewhere. A light's slot always gets a bar to show it, unless the
// board reports an unlit model there. Returns the new sticks' markings.
function fill(T, rack) {
  const wanted = new Map();
  for (const m of rack.modules) if (hasSlot(m?.slot) && !wanted.has(m.slot)) wanted.set(m.slot, {model: typeof m.model === 'string' ? m.model : null, id: null});
  for (const d of rack.devices) {
    if (d?.kind !== 'ram' || typeof d.id !== 'string' || !hasSlot(d.slot)) continue;
    const at = wanted.get(d.slot) ?? {model: typeof d.model === 'string' ? d.model : null, id: null};
    if (at.id === null) {at.id = d.id; wanted.set(d.slot, at);}
  }
  for (const at of wanted.values()) at.key = kitKey(at.model, at.id !== null);
  const markings = [];
  for (const [slot, view] of rack.slots) if (wanted.get(slot)?.key !== view.key) {dropStick(rack, view); rack.slots.delete(slot);}
  rack.sticks.clear();
  for (const [slot, {model, id, key}] of wanted) {
    let view = rack.slots.get(slot);
    if (!view) {view = createStick(T, slot, model, key); rack.slots.set(slot, view); rack.root.add(view.root); markings.push(...view.markings);}
    view.id = id;
    if (id !== null && view.material && !rack.sticks.has(id)) rack.sticks.set(id, view);
  }
  return markings;
}

export function paintCaseRam(T, view, source) {
  if (!view.material) return false;
  const live = source?.status === 'ok' && Array.isArray(source.colors) && source.colors.length > 0 && source.colors.every(rgb);
  fillRamLight(view.light.data, live ? source.colors : null);
  view.light.texture.needsUpdate = true;
  view.material.emissiveIntensity = live ? GAIN : 0; view.live = live;
  // Its glow takes the LEDs' mean colour, its hue at full strength and its
  // brightness, eased past the knee as the bar's is, as intensity.
  const mean = [0, 1, 2].map(c => live ? source.colors.reduce((sum, color) => sum + DUTY[color[c]], 0) / source.colors.length : 0);
  const level = Math.max(...mean);
  view.glow.color.setRGB(...mean.map(v => level > 0 ? v / level : 0));
  view.glow.intensity = GLOW * level * kneeScale(level);
  return live;
}

// Where each light of a lit stick shows, for its light's entry in the lights' layout
// (`device`): a list for each, in its own order, of its spots, one each. They are spread
// evenly along the bar from its first LED's end, as fillRamLight spreads them (where the
// bar's texture says that end is), each at the middle of the bar's height and thickness
// there ({of: the bar}). None for a stick with no bar, or a layout that does not say
// how many. Only read.
export function ramLightSpots(view, device) {
  const count = device?.led_count;
  if (!view.material || !Number.isInteger(count) || count < 1) return null;
  let bar = null;
  view.root.traverse(object => {if (object.isMesh && object.material === view.material) bar = object;});
  if (!bar) return null;
  const p = bar.geometry.attributes.position, lo = [Infinity, Infinity], hi = [-Infinity, -Infinity];
  for (let i = 0; i < p.count; i++) for (const [k, axis] of [[0, 1], [1, 2]]) {
    lo[k] = Math.min(lo[k], p.getComponent(i, axis)); hi[k] = Math.max(hi[k], p.getComponent(i, axis));
  }
  return Array.from({length: count}, (_, k) => [{of: bar, at: [alongU(bar.geometry, 0, (k + .5) / count), (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2]}]);
}
