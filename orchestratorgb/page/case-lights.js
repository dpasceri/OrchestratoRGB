// What the Fans view does with the lighting stream, apart from drawing: which
// lights it draws and where each shows, what the strip's two zones mean, how each
// light reads in words, and a live swatch for the list. Pure: no DOM, network or WebGL.
import { paintCaseFan, kneeScale } from './case-fans.js';
import { paintCaseLighting, stripLightSpots } from './case-model.js';
import { paintCaseMouse, mouseLightSpots } from './case-mouse.js';
import { paintCaseRam, ramLightSpots } from './case-ram.js';
import { paintTowers, towerLightSpots } from './case-towers.js';
import { paintCaseStand, standLightSpots } from './case-stand.js';
import { paintCaseMousepad, padLightSpots } from './case-mousepad.js';
import { paintCaseKeyboard, keyboardLightSpots } from './case-keyboard.js';

const rgb = c => Array.isArray(c) && c.length === 3 && c.every(v => Number.isInteger(v) && v >= 0 && v <= 255);

// The strip's own LEDs (its `strip` zone, or all of it without zones) and the
// positions after them; the model shows those of them that are seen on the case.
export function stripReadout(strip) {
  if (strip?.status !== 'ok' || !Array.isArray(strip.colors) || !strip.colors.length) return {status: 'unavailable', colors: null};
  const zone = Array.isArray(strip.zones) ? strip.zones.find(z => z?.name === 'strip') : null;
  const start = Number.isInteger(zone?.start) ? zone.start : 0, count = Number.isInteger(zone?.count) ? zone.count : strip.colors.length;
  const colors = strip.colors.slice(start, start + count), tail = zone ? strip.colors.slice(start + count) : [];
  return {status: colors.length ? 'ok' : 'unavailable', colors, tail};
}

// Paints every light this view draws, by id; the rest are only listed.
// Returns how many case fans and RAM sticks are live and whether the strip,
// the end of its line past the strip, the mouse, the headset stand, the mouse
// pad and the keyboard are. The keyboard picks its own lights (`keyboard`, and
// its deck's `deck-keys` and `deck-rings`) from the whole map. A thing that
// does not stand on this PC's page is handed as null and is not live: the
// strip's light line is the case's (`model`).
export function paintLights(T, {fanViews, model, mouse, rams = new Map(), stand, towers, pad, keyboard}, lights) {
  let fans = 0, ram = 0;
  fanViews.forEach((view, id) => {fans += Number(paintCaseFan(T, view, lights.get(id) ?? {status: 'unavailable', colors: null}));});
  rams.forEach((view, id) => {ram += Number(paintCaseRam(T, view, lights.get(id)));});
  const strip = model ? paintCaseLighting(T, model, stripReadout(lights.get('case-strip')), kneeScale) : {strip: false, tail: false};
  if (towers) paintTowers(T, towers, lights.get('light-towers'));
  return {fans, strip: strip.strip, tail: strip.tail, mouse: mouse ? paintCaseMouse(T, mouse, lights.get('mouse')) : false, ram,
    stand: stand ? paintCaseStand(T, stand, lights.get('headset-stand')) : false, pad: pad ? paintCaseMousepad(T, pad, lights.get('mousepad')) : false,
    keyboard: keyboard ? paintCaseKeyboard(T, keyboard, lights) : false};
}

// Where each light this view draws shows, read off its drawing as it stands: the
// same things paintLights paints (the twelve fans aside), and for each light the
// lights' layout describes as it paints it ({id: a list for each single light, in
// its own order, of its spots}), each spot a point [x, y, z] in the page's own
// millimetres (case-model.js: from the middle of the floor under the case in the main
// place, +X toward its front, +Y up, +Z toward its glass), to a tenth. A light seen in
// more than one place has a spot for each, one that lights a stretch a spot along it
// at each step its drawing gives, and a single light the view does not draw none. Each
// drawing's own ...LightSpots says where on it. Only read: nothing on the page is
// changed, worked out anew or drawn.
export function lightPlaces(T, {model, mouse, rams = new Map(), stand, towers, pad, keyboard}, layout) {
  const devices = new Map((Array.isArray(layout?.devices) ? layout.devices : []).filter(d => typeof d?.id === 'string').map(d => [d.id, d]));
  const found = new Map();
  if (model) found.set('case-strip', stripLightSpots(model, devices.get('case-strip')));
  if (mouse) found.set('mouse', mouseLightSpots(mouse, devices.get('mouse')));
  rams.forEach((view, id) => found.set(id, ramLightSpots(view, devices.get(id))));
  if (stand) found.set('headset-stand', standLightSpots(stand, devices.get('headset-stand')));
  if (towers) found.set('light-towers', towerLightSpots(towers, devices.get('light-towers')));
  if (pad) found.set('mousepad', padLightSpots(pad, devices.get('mousepad')));
  if (keyboard) for (const [id, lights] of Object.entries(keyboardLightSpots(keyboard, devices))) found.set(id, lights);
  const out = {};
  for (const id of devices.keys()) if (Array.isArray(found.get(id))) out[id] = found.get(id).map(spots => spots.map(spot => spotAt(T, spot)));
  return out;
}

// Where each screen this view shows a picture on stands, read off its drawing as it
// stands. `grids` is {name: what its drawing's module says of it ({of, grid, round,
// pixels}: monitorScreenGrid, keyboardScreens, coolerScreenGrid)}; the answer has for
// each name {grid: rows of points [x, y, z] in the page's own millimetres, to a tenth,
// from the picture's top row to its bottom row, each from the left to the right of the
// picture as it shows upright (two rows of two for a flat one, a point at each step of
// its curve for a curved one); round: whether only the disc inside is seen; pixels: the
// real screen's [across, down] where its drawing's module knows them, else null}. Only
// read: nothing on the page is changed, worked out anew or drawn.
export function screenPlaces(T, grids) {
  return Object.fromEntries(Object.entries(grids).map(([name, {of, grid, round, pixels}]) =>
    [name, {grid: grid.map(row => row.map(point => placeOf(T, of, point))), round: Boolean(round), pixels: pixels ?? null}]));
}

// Whether a part of a drawing stands: it, and everything that holds it up to (not counting)
// `within`, is shown. A part that was built and then put away (the other PC's furnished
// case, when its map names another) is in the scene and does not stand.
export function stands(object, within = null) {
  for (let o = object; o && o !== within; o = o.parent) if (!o.visible) return false;
  return true;
}

// Where a part of the scene stands: the matrix from its own millimetres to the page's,
// made of its own place and those of what holds it, as three.js would make it, without
// asking three.js to work out or keep anything.
export function frameOf(T, object) {
  const matrix = new T.Matrix4(), local = new T.Matrix4();
  for (let o = object; o; o = o.parent) matrix.premultiply(o.matrixAutoUpdate ? local.compose(o.position, o.quaternion, o.scale) : local.copy(o.matrix));
  return matrix;
}
const tenth = v => Math.round(v * 10) / 10 + 0;        // + 0: no -0
// A point of `object`'s own (its middle when none is given) in the page's millimetres, to a tenth.
export function placeOf(T, object, at = [0, 0, 0]) {
  return new T.Vector3(...at).applyMatrix4(frameOf(T, object)).toArray().map(tenth);
}
// A spot: {of, at} a point in the frame of `of`, or {of} the middle of that mesh as drawn
// (the middle of the box its own points fill).
function spotAt(T, {of, at}) {
  if (at) return placeOf(T, of, at);
  const p = of.geometry.attributes.position, lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
  for (let i = 0; i < p.count; i++) for (let c = 0; c < 3; c++) {lo[c] = Math.min(lo[c], p.getComponent(i, c)); hi[c] = Math.max(hi[c], p.getComponent(i, c));}
  return placeOf(T, of, lo.map((v, c) => (v + hi[c]) / 2));
}

// One light in plain words, from its frame and its lighting-state entry.
// A light on its own onboard lighting is not off: the engine does not see it.
export function lightWords(light, state) {
  const mode = state?.mode, reason = typeof state?.reason === 'string' ? state.reason : '';
  if (light?.status === 'ok') return {state: 'live', text: mode === 'off' ? 'Off' : 'Live'};
  if (mode === 'onboard') return {state: 'onboard', text: 'Showing its own lighting'};
  if (/engine unavailable/i.test(reason)) return {state: 'offline', text: 'Offline'};
  if (mode === 'off') return {state: 'off', text: 'Off'};
  return {state: 'unavailable', text: light?.kind === 'lcd' ? 'Reports no colours' : 'Unavailable'};
}

// A CSS gradient through up to `samples` of the light's LEDs in protocol order.
export function lightSwatch(light, samples = 24) {
  const colors = light?.status === 'ok' && Array.isArray(light.colors) ? light.colors.filter(rgb) : [];
  if (!colors.length) return 'none';
  const n = Math.min(samples, colors.length), pick = Array.from({length: n}, (_, i) => colors[Math.floor((i + .5) * colors.length / n)]);
  if (n === 1) return `rgb(${pick[0].join(',')})`;
  return `linear-gradient(90deg,${pick.map((c, i) => `rgb(${c.join(',')}) ${(i / (n - 1) * 100).toFixed(1)}%`).join(',')})`;
}

// The lights list: every light except the fans the view draws (they have their
// own rows), the strip first, then the rest in the layout's order. A light of
// a kind this view does not know is listed like any other.
export function listedLights(layout, drawnFans) {
  const devices = Array.isArray(layout?.devices) ? layout.devices.filter(d => !(d.kind === 'fan' && drawnFans.has(d.id))) : [];
  return devices.map((d, i) => [d, i]).sort((a, b) => (b[0].kind === 'strip') - (a[0].kind === 'strip') || a[1] - b[1]).map(([d]) => d);
}
