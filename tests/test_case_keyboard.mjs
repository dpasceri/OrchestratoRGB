// The GALLEON 100 SD on the mouse pad, built headless with the bundled
// three.js. These pin what the page relies on, not the model's shape (traced
// from Corsair's pictures, it may still change): its exports and budget,
// where it lies, that each of the stream's lights reaches the key, bar block,
// deck key or ring LED the layout names and is drawn where that is and can be
// seen, that nothing else on it gives light, how the page prints its legends,
// its cable, and the keystroke rule. The layout and the key positions come
// from the Python side, as the page gets them. No browser, network or
// household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import {counted, cpuMs} from './build_work.mjs';
import {execFileSync} from 'node:child_process';
import {readFileSync, readdirSync} from 'node:fs';
import {fileURLToPath} from 'node:url';

const assets = new URL('../ledlab/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {createCaseKeyboard, paintCaseKeyboard, setKeyboardCable, keyboardStatus, pressKeyboardDeck, KEYBOARD_DIMENSIONS, KEYBOARD_USB, KEYBOARD_POSE, KEYBOARD_INFO,
  KEYBOARD_KEYS, KEYBOARD_BAR, KEYBOARD_PRINT, KEYBOARD_PLUG_REACH} = await import(new URL('case-keyboard.js', assets));
const {createCaseMousepad, PAD_DIMENSIONS, PAD_POSE, caseToPad, onPad} = await import(new URL('case-mousepad.js', assets));
const {createCaseMonitor, setMonitorCable, onMonitorFoot, MONITOR_STAND, MONITOR_SCREEN} = await import(new URL('case-monitor.js', assets));
const {createCaseMouse, setMouseCable} = await import(new URL('case-mouse.js', assets));
const {createCaseBoard, usbSocketFor, USB_SOCKETS} = await import(new URL('case-board.js', assets));
const {createCaseModel, CASE_DIMENSIONS} = await import(new URL('case-model.js', assets));
const {createCaseGpus, displayPlace} = await import(new URL('case-gpus.js', assets));
const {paintLights} = await import(new URL('case-lights.js', assets));
const {decodeLighting} = await import(new URL('case-live.js', assets));

// ---- the layout as the stream sends it, a frame of it, and the key positions ----
// Every slot's colour is its own and below the display knee, so a key shows
// exactly the colour of the slot it was painted from.
const FIXTURE = JSON.parse(execFileSync('python3', ['-c', `
import json
from ledlab import galleon
from ledlab.lighting_layout import layout
from ledlab.state import LIGHTS
from ledlab.viewer_stream import lighting_frame
lights = tuple(LIGHTS.items()); value = layout(lights)
lighting = {device: {'led_count': count, 'observed': {'status': 'ok', 'rendered_colors':
    [[i % 120 + 4, i * 7 % 117 + 4, i * 13 % 113 + 4] for i in range(count)]}} for device, count in lights}
print(json.dumps({'layout': value, 'lighting': lighting, 'encoded': lighting_frame(value, lighting),
                  'key_pos': galleon.KEY_POS, 'bar': list(galleon.BAR_SLOTS)}))
`], {encoding: 'utf8', cwd: fileURLToPath(new URL('..', import.meta.url))}));
const LAYOUT = FIXTURE.layout, REAL = Object.fromEntries(LAYOUT.devices.map(d => [d.id, d]));
const PITCH = 19.05;                      // galleon.KEY_POS is in key pitches
const slotColor = i => [i % 120 + 4, i * 7 % 117 + 4, i * 13 % 113 + 4];
const SLOT = new Map(REAL.keyboard.keys.map((name, i) => [name, i]).filter(([name]) => name));

const keyboardLight = (fields = {}) => ({...REAL.keyboard, status: 'ok', colors: REAL.keyboard.keys.map((_, i) => slotColor(i)), ...fields});
const deckKeysLight = (colors, fields = {}) => ({...REAL['deck-keys'], status: 'ok', colors, ...fields});
const deckRingsLight = (colors, fields = {}) => ({...REAL['deck-rings'], status: 'ok', colors, ...fields});
const texel = (data, i) => Array.from(data.slice(i * 4, i * 4 + 3));
const dark = data => data.every((v, k) => k % 4 === 3 || v === 0);
const close = (a, b, tolerance, what) => assert.ok(a.every((v, k) => Math.abs(v - b[k]) <= tolerance), `${what}: ${a} against ${b}`);
const near = (a, b, tolerance, what) => assert.ok(Math.abs(a - b) <= tolerance, `${what}: ${a} against ${b}`);
const meshes = root => {const found = []; root.traverse(o => {if (o.isMesh) found.push(o);}); return found;};
const materials = mesh => [mesh.material].flat();
const textures = material => Object.values(material).filter(v => v?.isTexture);

// The cable's plug, always seated in the keyboard's back.
const inPlug = object => {let found = false; object.traverseAncestors(a => {found ||= a.name === 'USB-C plug';}); return found;};
// The model's bounds in its own frame (x the owner's right, y up, z toward the
// chair): everything it draws, or with `body` the keyboard without its plug.
function localBox(view, body = false) {
  view.root.updateMatrixWorld(true);
  const inverse = view.root.matrixWorld.clone().invert(), box = new T.Box3(), v = new T.Vector3();
  for (const o of meshes(view.root)) {
    if (body && inPlug(o)) continue;
    const p = o.geometry.attributes.position, m = inverse.clone().multiply(o.matrixWorld);
    for (let i = 0; i < p.count; i++) box.expandByPoint(v.fromBufferAttribute(p, i).applyMatrix4(m));
  }
  return box;
}
const stats = root => {
  let draws = 0, triangles = 0;
  for (const o of meshes(root)) {draws++; triangles += (o.geometry.index ? o.geometry.index.count : o.geometry.attributes.position.count) / 3;}
  return {draws, triangles};
};
// Bounds in the pad's frame (x the owner's right, z toward the chair) of an
// object's meshes, or of those vertices of them `keep` (in the object's own frame) picks.
function padBox(object, keep = () => true) {
  object.updateMatrixWorld(true);
  const box = new T.Box3(), v = new T.Vector3(), local = new T.Vector3(), inverse = object.matrixWorld.clone().invert();
  for (const o of meshes(object)) {
    const p = o.geometry.attributes.position, toLocal = inverse.clone().multiply(o.matrixWorld);
    for (let i = 0; i < p.count; i++) {
      v.fromBufferAttribute(p, i);
      if (!keep(local.copy(v).applyMatrix4(toLocal))) continue;
      box.expandByPoint(new T.Vector3(...caseToPad(v.applyMatrix4(o.matrixWorld).toArray())));
    }
  }
  return box;
}
// Where each texel of one of the view's light textures is drawn: the mean point,
// in the keyboard's own frame, of the vertices that sample it, through whichever
// material slot and uv set use that texture. Keyed by texel index (row * width + column).
function drawnTexels(view, texture) {
  const {width, height} = texture.image, sums = new Map(), v = new T.Vector3();
  view.root.updateMatrixWorld(true);
  const inverse = view.root.matrixWorld.clone().invert();
  for (const o of meshes(view.root)) {
    if (!materials(o).some(m => textures(m).includes(texture))) continue;
    const uv = o.geometry.attributes[texture.channel ? `uv${texture.channel}` : 'uv'], p = o.geometry.attributes.position, m = inverse.clone().multiply(o.matrixWorld);
    if (!uv) continue;
    for (let i = 0; i < p.count; i++) {
      const column = Math.min(width - 1, Math.max(0, Math.round(uv.getX(i) * width - .5))), row = Math.min(height - 1, Math.max(0, Math.round(uv.getY(i) * height - .5)));
      const at = row * width + column, s = sums.get(at) ?? {x: 0, y: 0, z: 0, n: 0};
      v.fromBufferAttribute(p, i).applyMatrix4(m); s.x += v.x; s.y += v.y; s.z += v.z; s.n++; sums.set(at, s);
    }
  }
  return new Map([...sums].map(([at, s]) => [at, {x: s.x / s.n, y: s.y / s.n, z: s.z / s.n}]));
}

// ---- what the page imports --------------------------------------------------------
test('its interface: what the page, the lights list and the card use', () => {
  assert.deepEqual(KEYBOARD_USB, {vendor: '1b1c', product: '2b19'});
  for (const value of [KEYBOARD_DIMENSIONS, KEYBOARD_USB, KEYBOARD_POSE, KEYBOARD_INFO, KEYBOARD_KEYS, KEYBOARD_PRINT]) assert.ok(Object.isFrozen(value));
  assert.ok(/GALLEON 100 SD/.test(KEYBOARD_INFO.model) && typeof KEYBOARD_INFO.kind === 'string' && KEYBOARD_INFO.about.length > 20);
  assert.ok(['width', 'depth', 'height'].every(k => KEYBOARD_DIMENSIONS[k] > 0));
  assert.ok(KEYBOARD_POSE.position.length === 3 && KEYBOARD_POSE.position.every(Number.isFinite) && Number.isFinite(KEYBOARD_POSE.rotationY));
  // Exactly the keys the keyboard has: the layout's names, each once.
  assert.equal(new Set(KEYBOARD_KEYS).size, KEYBOARD_KEYS.length);
  assert.deepEqual([...KEYBOARD_KEYS].sort(), [...SLOT.keys()].sort());
  assert.equal(KEYBOARD_KEYS.length, 87);
  // The bar's seven blocks are the layout's `bar`: slots no key sits in.
  assert.equal(KEYBOARD_BAR, 7);
  assert.deepEqual(REAL.keyboard.bar, FIXTURE.bar);
  assert.ok(REAL.keyboard.bar.length === KEYBOARD_BAR && REAL.keyboard.bar.every(slot => REAL.keyboard.keys[slot] === null));
  // The print the page draws: cells of whole pixels, a sheet a phone can hold. A
  // cell a key's top legend, in the keys' order, then one a front (FN) mark for
  // the keys that carry one. Each cell's shapes are flat lists of x, y in pixels
  // inside the cell (y down): closed shapes filled, strokes `weights[k]` wide,
  // holes cut out again; nothing of a stroke leaves its cell.
  const {columns, rows, width, height, cells} = KEYBOARD_PRINT;
  assert.ok([columns, rows, width, height].every(n => Number.isInteger(n) && n > 0) && cells.length <= columns * rows);
  assert.ok(columns * width <= 2048 && rows * height <= 2048, `${columns * width} × ${rows * height} px`);
  const flat = (list, least) => Array.isArray(list) && list.every(shape => Array.isArray(shape) && shape.length >= least && shape.length % 2 === 0
    && shape.every((v, k) => Number.isFinite(v) && v >= 0 && v <= (k % 2 ? height : width)));
  for (const item of cells) {
    assert.ok(typeof item.name === 'string' && (item.face === 'top' || item.face === 'front'), item.name);
    assert.ok(flat(item.strokes, 4) && flat(item.fills, 6) && flat(item.holes, 6), `${item.name}: its shapes inside its cell`);
    assert.ok(item.weights.length === item.strokes.length && item.weights.every(w => w > 0 && w < height / 4), `${item.name}: its strokes' weights`);
    item.strokes.forEach((line, k) => line.forEach((v, j) => assert.ok(v - item.weights[k] / 2 >= 0 && v + item.weights[k] / 2 <= (j % 2 ? height : width),
      `${item.name}: a stroke leaves its cell`)));
    assert.ok(item.strokes.length + item.fills.length > 0, `${item.name} prints something`);
  }
  const tops = cells.filter(item => item.face === 'top'), fronts = cells.filter(item => item.face === 'front');
  assert.deepEqual(tops.map(item => item.name), [...KEYBOARD_KEYS], 'a top cell a key, in the keys\' order');
  assert.deepEqual(cells.slice(0, KEYBOARD_KEYS.length), tops, 'the tops first');
  // The FN layer's printed marks (Corsair's manual): F1 to F11, the Windows key, M, the right Shift, the left and right arrows.
  assert.deepEqual(fronts.map(item => item.name).sort(), ['F1', 'F2', 'F3', 'F4', 'F5', 'F6', 'F7', 'F8', 'F9', 'F10', 'F11', 'LWin', 'M', 'RShift', 'Left', 'Right'].sort());
  // What createCaseKeyboard hands back.
  const view = createCaseKeyboard(T);
  assert.ok(view.root.isGroup && view.cable.isGroup && view.cableMaterial.isMaterial && view.steel.isMaterial && view.lcd.isMaterial);
  assert.ok(KEYBOARD_PLUG_REACH > 0);
  assert.equal(view.root.userData.units, 'mm');
  assert.deepEqual(view.root.userData.dimensions, KEYBOARD_DIMENSIONS);
  let under = false; view.cable.traverseAncestors(a => {under ||= a === view.root;});
  assert.ok(!under, 'the cable is its own group, not under the keyboard');
  assert.deepEqual([view.live, view.deckLive], [false, false]);
  // The light textures: one texel a key in KEYBOARD_KEYS' order, 64 for the bar
  // left to right, 12 deck keys row-major, 32 a dial ring (row 0 the left dial).
  for (const [part, texels, rowsOf] of [[view.light, KEYBOARD_KEYS.length, 1], [view.bar, 64, 1], [view.deck.keys, 12, 1], [view.deck.rings, 64, 2]]) {
    assert.ok(part.texture.isDataTexture && part.texture.image.data === part.data, 'the texture draws its own data');
    assert.equal(part.data.length, texels * 4); assert.equal(part.texture.image.height, rowsOf);
    assert.ok(dark(part.data), 'dark until painted');
  }
});

test('built headless with no print, inside a budget a real model can keep, its cable in', () => {
  // What it makes, counted (build_work.mjs): about 0.55 million numbers. And how
  // long it takes: this thread's processor time, the best of three builds, within its 120 ms.
  const {value: view, work} = counted(T, () => createCaseKeyboard(T));
  assert.ok(work <= 1_500_000, `${work} numbers made`);
  const ms = cpuMs(() => createCaseKeyboard(T));
  assert.ok(ms < 120, `built in ${ms.toFixed(1)} ms of processor time`);
  setKeyboardCable(T, view, createCaseBoard(T).sockets['lan1-usb-c']);
  for (const o of [...meshes(view.root), ...meshes(view.cable)]) {
    assert.ok(o.receiveShadow, `${o.name} receives shadows`);
    // No image textures: only small generated ones (the legends' canvas comes from the page).
    for (const m of materials(o)) for (const t of textures(m)) assert.ok(t.isDataTexture && t.image.width * t.image.height <= 256, `${o.name}: a ${t.image.width} × ${t.image.height} texture`);
  }
  const own = stats(view.root), cable = stats(view.cable);
  assert.ok(own.draws <= 14, `${own.draws} draws`);
  // The cable adds no more than its tube and the plug in the PC (four draws).
  assert.ok(own.draws + cable.draws <= 18 && cable.draws <= 4, `${own.draws} + ${cable.draws} draws with the cable`);
  assert.ok(own.triangles + cable.triangles <= 45000, `${own.triangles} + ${cable.triangles} triangles`);
  // A page with no 2D canvas hands back no print: the model still builds.
  assert.doesNotThrow(() => createCaseKeyboard(T, {print: () => null}));
});

// ---- where it lies ----------------------------------------------------------------
test('it lies on the pad, square to it, centred in front of the monitor and wholly on the cloth', () => {
  const view = createCaseKeyboard(T), monitor = createCaseMonitor(T), box = localBox(view, true), size = box.getSize(new T.Vector3());
  // Its size, without the cable's plug in its back, is its own figures (Corsair's).
  near(size.x, KEYBOARD_DIMENSIONS.width, 2, 'width'); near(size.z, KEYBOARD_DIMENSIONS.depth, 2, 'depth'); near(size.y, KEYBOARD_DIMENSIONS.height, 2, 'height');
  // On the cloth's top, its feet on it.
  near(view.root.position.y, PAD_DIMENSIONS.height, 1e-9, "on the pad's top");
  assert.ok(box.min.y > -.01 && box.min.y < .5, `its lowest point ${box.min.y} mm above the cloth`);
  // Square to the pad: its own right is the owner's right, its front faces the chair.
  assert.equal(KEYBOARD_POSE.rotationY, PAD_POSE.rotationY);
  view.root.updateMatrixWorld(true); monitor.root.updateMatrixWorld(true);
  const toPad = p => caseToPad(view.root.localToWorld(new T.Vector3(...p)).toArray()), origin = toPad([0, 0, 0]);
  close(toPad([1, 0, 0]).map((v, k) => v - origin[k]), [1, 0, 0], 1e-9, 'its right'); close(toPad([0, 0, 1]).map((v, k) => v - origin[k]), [0, 0, 1], 1e-9, 'its front');
  // Centred in front of the monitor:
  // the middle of its width on the pad's centre line, which the monitor's middle is on.
  near((box.min.x + box.max.x) / 2, 0, 1, 'x = 0 is the middle of its width');
  near(origin[0], 0, 1e-6, "on the pad's centre line");
  near(caseToPad(monitor.root.position.toArray())[0], origin[0], 1e-6, "on the monitor's centre line");
  const keyboard = padBox(view.root), foot = padBox(monitor.root, p => p.y <= MONITOR_STAND.foot.thickness + .01);
  assert.ok(keyboard.min.z > foot.max.z, `in front of the monitor's foot: ${keyboard.min.z} against ${foot.max.z}`);
  // Wholly on the cloth, inside the stitched edge.
  for (const o of meshes(view.root)) {
    const p = o.geometry.attributes.position, v = new T.Vector3();
    for (let i = 0; i < p.count; i++) {
      v.fromBufferAttribute(p, i).applyMatrix4(o.matrixWorld);
      if (!onPad(v.x, v.z, -5.5)) assert.fail(`${o.name} leaves the cloth at ${caseToPad(v.toArray()).map(n => n.toFixed(1))}`);
    }
  }
});

test("it is clear of the monitor's foot and head, the mouse and the mouse's cable", () => {
  const keyboard = padBox(createCaseKeyboard(T).root), monitor = createCaseMonitor(T), pad = createCaseMousepad(T), mouse = createCaseMouse(T);
  // The foot: its plate. The head: everything from the picture's bottom edge up.
  const foot = padBox(monitor.root, p => p.y <= MONITOR_STAND.foot.thickness + .01), head = padBox(monitor.root, p => p.y >= MONITOR_SCREEN.bottom);
  for (const [what, box] of [['the foot', foot], ['the head', head], ['the whole monitor', padBox(monitor.root)], ['the mouse', padBox(mouse.root)]]) {
    assert.ok(!box.isEmpty() && !keyboard.intersectsBox(box), `clear of ${what}: ${keyboard.min.toArray()}…${keyboard.max.toArray()} against ${box.min.toArray()}…${box.max.toArray()}`);
  }
  // Every way the mouse's cable runs: to the pad hub's side socket or its front
  // one, to a rear socket, or off the pad to under the case.
  for (const socket of [pad.sockets.side, pad.sockets.front, createCaseBoard(T).sockets['lan1-usb'], null]) {
    setMouseCable(T, mouse, socket);
    const cable = padBox(mouse.cable);
    assert.ok(!keyboard.intersectsBox(cable), `clear of the mouse's cable to ${socket?.name ?? 'under the case'}`);
  }
});

test('a tap on it finds the keyboard before the pad under it', () => {
  const view = createCaseKeyboard(T), pad = createCaseMousepad(T), box = localBox(view, true), caster = new T.Raycaster();
  view.root.updateMatrixWorld(true); pad.root.updateMatrixWorld(true);
  const ours = object => {let mine = false; object.traverseAncestors(a => {mine ||= a === view.root;}); return mine;};
  // Straight down and from the chair, over its whole footprint.
  for (const from of [[0, 1, 0], [0, .5, 1]]) for (let i = 0; i <= 8; i++) for (let j = 0; j <= 4; j++) {
    const target = view.root.localToWorld(new T.Vector3(box.min.x + (box.max.x - box.min.x) * (.04 + .92 * i / 8), 0, box.min.z + (box.max.z - box.min.z) * (.06 + .88 * j / 4)));
    const direction = new T.Vector3(...from).normalize().transformDirection(view.root.matrixWorld);
    caster.set(target.clone().addScaledVector(direction, 600), direction.clone().negate());
    const hit = caster.intersectObjects([view.root, pad.root], true)[0];
    assert.ok(hit && ours(hit.object), `at ${i}, ${j} from ${from}: ${hit?.object.name}`);
  }
});

// ---- the light, by the names and maps the layout gives -------------------------------
test("the stream's frame reaches it by the keyboard's id, through paintLights", () => {
  const lights = decodeLighting(FIXTURE.encoded, LAYOUT), view = createCaseKeyboard(T);
  assert.equal(paintLights(T, {fanViews: new Map(), model: createCaseModel(T), keyboard: view}, lights).keyboard, true);
  assert.ok(view.live && view.deckLive);
  const sent = FIXTURE.lighting.keyboard.observed.rendered_colors;
  KEYBOARD_KEYS.forEach((name, i) => close(texel(view.light.data, i), sent[SLOT.get(name)], 1, name));
  FIXTURE.lighting['deck-keys'].observed.rendered_colors.forEach((c, k) => close(texel(view.deck.keys.data, k), c, 1, `deck key ${k}`));
  // Another light of the same kind under another id is not this keyboard.
  const other = new Map([['keyboard-2', keyboardLight({id: 'keyboard-2'})]]);
  assert.equal(paintCaseKeyboard(T, view, other), false);
  assert.ok(dark(view.light.data));
});

test("each key shows the slot the layout names for it, in whatever order the layout gives them", () => {
  const view = createCaseKeyboard(T), paint = light => paintCaseKeyboard(T, view, new Map([['keyboard', light]]));
  const shows = (name, color) => close(texel(view.light.data, KEYBOARD_KEYS.indexOf(name)), color, 1, name);
  assert.equal(paint(keyboardLight()), true);
  for (const name of KEYBOARD_KEYS) shows(name, slotColor(SLOT.get(name)));
  // The same slots in another order: a key follows its name, not its place.
  const order = REAL.keyboard.keys.map((_, i) => i).sort((a, b) => (a * 89 + 17) % 146 - (b * 89 + 17) % 146);
  assert.equal(paint(keyboardLight({keys: order.map(i => REAL.keyboard.keys[i]), colors: order.map(slotColor), bar: undefined})), true);
  for (const name of KEYBOARD_KEYS) shows(name, slotColor(SLOT.get(name)));
  // A name the layout drops leaves that key dark; a renamed one too; the others keep theirs.
  const keys = [...REAL.keyboard.keys]; keys[SLOT.get('A')] = null; keys[SLOT.get('Esc')] = 'Escape';
  assert.equal(paint(keyboardLight({keys})), true);
  shows('A', [0, 0, 0]); shows('Esc', [0, 0, 0]); shows('S', slotColor(SLOT.get('S'))); shows('F1', slotColor(SLOT.get('F1')));
  // Full brightness keeps its hue below white (the fans' knee).
  assert.equal(paint(keyboardLight({colors: REAL.keyboard.keys.map(() => [255, 64, 0])})), true);
  const [r, g, b] = texel(view.light.data, 0), linear = c => ((c / 255 + .055) / 1.055) ** 2.4;
  assert.ok(r < 255 && r > 0 && b === 0 && Math.abs(linear(g) / linear(r) - linear(64)) < .02, `${r} ${g} ${b}`);
});

test("it stays unlit for a wrong count, a status that is not ok, junk colours or no keys", () => {
  const view = createCaseKeyboard(T), colors = REAL.keyboard.keys.map((_, i) => slotColor(i));
  const junk = (i, c) => colors.map((x, k) => k === i ? c : x);
  const cases = {
    'unavailable': {status: 'unavailable', colors: null}, 'off by the engine': {status: 'ok', colors: null},
    'one colour short': {colors: colors.slice(1)}, 'one colour over': {colors: [...colors, [1, 2, 3]]},
    'keys one short': {keys: REAL.keyboard.keys.slice(1)}, 'no keys': {keys: undefined}, 'keys not a list': {keys: 'Esc,F1'},
    'no led_count': {led_count: undefined}, 'a colour over 255': {colors: junk(41, [256, 0, 0])}, 'a colour of two': {colors: junk(41, [1, 2])},
    'a missing colour': {colors: junk(41, null)}, 'a fraction': {colors: junk(41, [1.5, 2, 3])}, 'a string': {colors: junk(41, ['1', 2, 3])},
  };
  for (const [what, fields] of Object.entries(cases)) {
    assert.equal(paintCaseKeyboard(T, view, new Map([['keyboard', keyboardLight()]])), true, 'lit first');
    assert.equal(paintCaseKeyboard(T, view, new Map([['keyboard', keyboardLight(fields)]])), false, what);
    assert.ok(!view.live && dark(view.light.data) && dark(view.bar.data), `${what}: dark`);
  }
  assert.equal(paintCaseKeyboard(T, view, new Map()), false, 'not in the frame');
  assert.ok(dark(view.light.data) && dark(view.bar.data));
});

test('the top bar: its seven blocks from the layout\'s `bar`, left to right, and only with a valid one', () => {
  const view = createCaseKeyboard(T), blocks = [[120, 0, 0], [0, 120, 0], [0, 0, 120], [120, 120, 0], [0, 120, 120], [120, 0, 120], [60, 60, 60]];
  const colors = REAL.keyboard.keys.map((_, i) => slotColor(i)); FIXTURE.bar.forEach((slot, j) => {colors[slot] = blocks[j];});
  const middle = j => Math.floor((j + .5) / KEYBOARD_BAR * 64);
  assert.equal(paintCaseKeyboard(T, view, new Map([['keyboard', keyboardLight({colors})]])), true);
  // Each block shows its own colour across its middle, the first at the left.
  blocks.forEach((c, j) => close(texel(view.bar.data, middle(j)), c, 1, `block ${j}`));
  // The blocks follow the layout's order.
  paintCaseKeyboard(T, view, new Map([['keyboard', keyboardLight({colors, bar: [...FIXTURE.bar].reverse()})]]));
  blocks.forEach((c, j) => close(texel(view.bar.data, middle(KEYBOARD_BAR - 1 - j)), c, 1, `reversed block ${j}`));
  // Without a valid bar the bar is dark and the keys are lit as ever.
  for (const bar of [undefined, null, 'x', FIXTURE.bar.slice(1), [...FIXTURE.bar, 138], [139, 140, 141, 142, 143, 144, 146], [-1, 140, 141, 142, 143, 144, 145],
    [139.5, 140, 141, 142, 143, 144, 145], ['139', 140, 141, 142, 143, 144, 145]]) {
    assert.equal(paintCaseKeyboard(T, view, new Map([['keyboard', keyboardLight({colors, bar})]])), true, JSON.stringify(bar));
    assert.ok(dark(view.bar.data), `bar ${JSON.stringify(bar)}: dark`);
    assert.ok(!dark(view.light.data), 'the keys are still lit');
  }
});

test("the deck's twelve keys: their colours only with the 3 × 4 row-major grid", () => {
  const view = createCaseKeyboard(T), colors = Array.from({length: 12}, (_, k) => [k * 9 + 4, 110 - k * 9, 40]);
  const paint = light => paintCaseKeyboard(T, view, new Map([['keyboard', keyboardLight()], ['deck-keys', light]]));
  paint(deckKeysLight(colors));
  assert.ok(view.deckLive);
  colors.forEach((c, k) => close(texel(view.deck.keys.data, k), c, 1, `deck key ${k}`));
  for (const [what, light] of [['4 × 3', deckKeysLight(colors, {grid: {columns: 4, rows: 3, order: 'row-major'}})], ['column-major', deckKeysLight(colors, {grid: {columns: 3, rows: 4, order: 'column-major'}})],
    ['no grid', deckKeysLight(colors, {grid: undefined})], ['eleven', deckKeysLight(colors.slice(1))], ['unavailable', deckKeysLight(null, {status: 'unavailable'})],
    ['a junk colour', deckKeysLight(colors.map((c, k) => k === 5 ? [300, 0, 0] : c))]]) {
    paint(light);
    assert.ok(!view.deckLive && dark(view.deck.keys.data), what);
  }
  // The keyboard's own light does not depend on the deck's.
  assert.equal(paint(deckKeysLight(null, {status: 'unavailable'})), true);
});

test('the dial rings: four LEDs a dial, each at the place the layout names it', () => {
  const view = createCaseKeyboard(T), names = REAL['deck-rings'].led_names, ring = 32;
  // Seen from the chair, clockwise from the knob's top (away from the owner); row 0 is the left dial.
  const TURN = {top: 0, right: .25, bottom: .5, left: .75};
  assert.equal(names.length, 8);
  names.forEach((name, led) => {
    const [, dial, side] = name.match(/^(left|right) dial (top|left|bottom|right)$/);
    const row = dial === 'left' ? 0 : 1, colors = names.map((_, k) => k === led ? [255, 0, 0] : [0, 0, 0]);
    paintCaseKeyboard(T, view, new Map([['deck-rings', deckRingsLight(colors)]]));
    const red = t => view.deck.rings.data[(row * ring + t) * 4], peak = Math.max(...Array.from({length: ring}, (_, t) => red(t)));
    const brightest = Array.from({length: ring}, (_, t) => t).filter(t => red(t) === peak);
    const at = TURN[side] * ring - .5, off = t => Math.abs(((t - at) % ring + ring + ring / 2) % ring - ring / 2);
    assert.ok(peak > 0 && brightest.every(t => off(t) <= 1), `${name}: brightest at texel ${brightest}, expected near ${at}`);
    assert.equal(red((Math.round(at) + ring / 2) % ring), 0, `${name}: dark across the ring`);
    for (let t = 0; t < ring; t++) assert.equal(view.deck.rings.data[((1 - row) * ring + t) * 4], 0, `${name}: the other dial is dark`);
  });
  for (const colors of [names.slice(1).map(() => [9, 9, 9]), [...names, 'x'].map(() => [9, 9, 9]), names.map(() => [9, 9, 256])]) {
    paintCaseKeyboard(T, view, new Map([['deck-rings', deckRingsLight(colors)]]));
    assert.ok(dark(view.deck.rings.data), `${colors.length} colours`);
  }
  paintCaseKeyboard(T, view, new Map([['deck-rings', deckRingsLight(null, {status: 'unavailable'})]]));
  assert.ok(dark(view.deck.rings.data));
});

test('it never throws on junk', () => {
  const view = createCaseKeyboard(T), good = keyboardLight();
  const entries = [null, undefined, 0, 'x', [], {}, {status: 'ok'}, {status: 'ok', colors: {}}, {status: 'ok', led_count: 146, colors: 'x', keys: 5},
    {...good, keys: good.keys.map(() => 5)}, {...good, keys: good.keys.map(() => ({}))}, {...good, bar: {length: 7}}, {...good, bar: [null, null, null, null, null, null, null]},
    {status: 'ok', colors: Array(12).fill([1, 2, 3]), grid: null}, {status: 'ok', colors: Array(12).fill([1, 2, 3]), grid: 'row-major'}, {status: 'ok', colors: Array(8).fill(null)}];
  const inputs = [undefined, null, 0, 'keyboard', [], {}, new Map(), new Map([['keyboard', good]]),
    ...entries.flatMap(e => ['keyboard', 'deck-keys', 'deck-rings'].map(id => new Map([[id, e]])))];
  for (const input of inputs) {
    let live;
    assert.doesNotThrow(() => {live = paintCaseKeyboard(T, view, input);}, String(input));
    assert.equal(typeof live, 'boolean');
    for (const part of [view.light, view.bar, view.deck.keys, view.deck.rings]) assert.ok(part.data.every((v, k) => k % 4 !== 3 || v === 255), 'opaque texels');
  }
});

test('nothing on it gives light of its own: with the stream dark, it is dark', () => {
  const view = createCaseKeyboard(T), lit = new Set([view.light.texture, view.bar.texture, view.deck.keys.texture, view.deck.rings.texture]);
  const luminance = c => .2126 * c.r + .7152 * c.g + .0722 * c.b;
  const fromTheStream = m => textures(m).some(t => lit.has(t)) || Object.values(m.uniforms ?? {}).some(u => lit.has(u?.value));
  for (const o of meshes(view.root)) for (const m of materials(o)) {
    // An unlit material shows its colour in the dark: it must take it from the stream's light.
    if (m.isMeshBasicMaterial || m.isShaderMaterial || m.isRawShaderMaterial) assert.ok(fromTheStream(m) || luminance(m.color ?? {r: 0, g: 0, b: 0}) <= .03, `${o.name}: lit by something other than the stream`);
    // A glowing one glows through the stream's light, never by itself (no lock lights, nothing pressed).
    if (m.emissive && luminance(m.emissive) * (m.emissiveIntensity ?? 1) > 0) assert.ok(lit.has(m.emissiveMap), `${o.name}: glows by itself`);
  }
  const black = n => Array.from({length: n}, () => [0, 0, 0]);
  paintCaseKeyboard(T, view, new Map([['keyboard', keyboardLight({colors: black(146)})], ['deck-keys', deckKeysLight(black(12))], ['deck-rings', deckRingsLight(black(8))]]));
  assert.ok(view.live && view.deckLive);
  for (const part of [view.light, view.bar, view.deck.keys, view.deck.rings]) assert.ok(dark(part.data));
  // The one light not in the frame: the deck's screen shows a faint backlight
  // while the deck is live (nothing of the screen travels),
  // and is dark when it is not. No other material glows by itself.
  const glow = m => luminance(m.emissive) * m.emissiveIntensity;
  assert.ok(glow(view.lcd) > 0 && glow(view.lcd) < .05, `the screen's backlight: ${glow(view.lcd)}`);
  for (const o of meshes(view.root)) for (const m of materials(o)) if (m !== view.lcd && m.emissive && !lit.has(m.emissiveMap)) assert.equal(glow(m), 0, `${o.name} glows by itself`);
  paintCaseKeyboard(T, view, new Map());
  assert.equal(glow(view.lcd), 0, 'no backlight while the deck is not live');
});

// ---- where it is drawn ----------------------------------------------------------------
test("each light is drawn where its key is: Esc at the owner's back left, the deck at their right", () => {
  const view = createCaseKeyboard(T), keys = drawnTexels(view, view.light.texture);
  assert.equal(keys.size, KEYBOARD_KEYS.length, 'every key has its light drawn');
  // Against galleon.KEY_POS (x to the owner's right, y toward them), after the one offset that fits best.
  const pairs = KEYBOARD_KEYS.map((name, i) => ({name, at: keys.get(i), want: FIXTURE.key_pos[name].map(v => v * PITCH)}));
  const mean = list => list.reduce((a, b) => a + b, 0) / list.length;
  const dx = mean(pairs.map(p => p.at.x - p.want[0])), dz = mean(pairs.map(p => p.at.z - p.want[1]));
  for (const p of pairs) {
    const miss = Math.hypot(p.at.x - p.want[0] - dx, p.at.z - p.want[1] - dz);
    assert.ok(miss < PITCH / 2, `${p.name}'s light is drawn ${miss.toFixed(1)} mm from its place`);
  }
  const esc = keys.get(KEYBOARD_KEYS.indexOf('Esc')), all = [...keys.values()];
  assert.ok(all.every(p => esc.x <= p.x + 1 && esc.z <= p.z + 1), 'Esc is the back-left key');
  // The bar along the back, left to right.
  const bar = drawnTexels(view, view.bar.texture), first = bar.get(Math.min(...bar.keys())), last = bar.get(Math.max(...bar.keys()));
  assert.ok(first.x < last.x, 'the bar runs left to right');
  assert.ok([...bar.values()].every(p => p.z < esc.z), 'behind the F row');
  assert.ok(first.x <= esc.x && last.x >= keys.get(KEYBOARD_KEYS.indexOf('Pause')).x, 'from the Esc end to the Pause end');
  // The deck's keys right of every key, row-major from its back left.
  const deck = drawnTexels(view, view.deck.keys.texture), right = Math.max(...all.map(p => p.x));
  assert.equal(deck.size, 12);
  for (const [k, p] of deck) {
    assert.ok(p.x > right, `deck key ${k} right of the keys`);
    if (k % 3) assert.ok(p.x > deck.get(k - 1).x + 5, `deck key ${k} right of ${k - 1}`);
    if (k >= 3) assert.ok(p.z > deck.get(k - 3).z + 5, `deck key ${k} nearer the owner than ${k - 3}`);
  }
  // The dials behind the deck's keys, the left one on the left; each ring's
  // texels clockwise from its top as seen from above.
  const rings = drawnTexels(view, view.deck.rings.texture), dials = [0, 1].map(row => [...rings].filter(([t]) => Math.floor(t / 32) === row));
  const centre = list => ({x: mean(list.map(([, p]) => p.x)), z: mean(list.map(([, p]) => p.z))}), [left, rightDial] = dials.map(centre);
  assert.ok(left.x < rightDial.x && left.x > right, 'the left dial on the left, both past the keys');
  assert.ok(Math.max(left.z, rightDial.z) < Math.min(...[...deck.values()].map(p => p.z)), "behind the deck's keys");
  dials.forEach((list, row) => {
    const c = row ? rightDial : left;
    for (const [t, p] of list) {
      const turn = ((Math.atan2(p.x - c.x, -(p.z - c.z)) / (2 * Math.PI)) % 1 + 1) % 1, want = ((t % 32) + .5) / 32;
      const off = Math.abs(((turn - want) % 1 + 1.5) % 1 - .5);
      assert.ok(off < 1 / 16, `dial ${row} texel ${t % 32}: at ${turn.toFixed(3)} of a turn, expected ${want.toFixed(3)}`);
    }
  });
});

test('every light on it can be seen, from above or from the chair', () => {
  const view = createCaseKeyboard(T), caster = new T.Raycaster();
  const lit = [['key', view.light.texture], ['bar block', view.bar.texture], ['deck key', view.deck.keys.texture], ['ring', view.deck.rings.texture]];
  view.root.updateMatrixWorld(true);
  // A see-through cover over a light does not hide it.
  for (const o of meshes(view.root)) if (materials(o).every(m => m.transparent && !textures(m).some(t => lit.some(([, l]) => l === t)))) o.raycast = () => {};
  const FROM = [[0, 1, 0], [0, .5, 1], [0, 1, .35], [.35, 1, .35], [-.35, 1, .35]].map(f => new T.Vector3(...f).normalize().transformDirection(view.root.matrixWorld));
  for (const [what, texture] of lit) {
    // The lit triangles, by the texel their middle reads, largest first. Each
    // is aimed at its middle, so a thin printed mark (the bar's are 0.3 to
    // 1.2 mm wide) is aimed at, not missed beside.
    const {width, height} = texture.image, groups = new Map();
    for (const o of meshes(view.root)) {
      if (!materials(o).some(m => textures(m).includes(texture))) continue;
      const uv = o.geometry.attributes[texture.channel ? `uv${texture.channel}` : 'uv'], p = o.geometry.attributes.position, index = o.geometry.index;
      for (let t = 0; t < (index ? index.count : p.count); t += 3) {
        const ids = [0, 1, 2].map(k => index ? index.getX(t + k) : t + k), corners = ids.map(i => new T.Vector3().fromBufferAttribute(p, i).applyMatrix4(o.matrixWorld));
        const area = corners[1].clone().sub(corners[0]).cross(corners[2].clone().sub(corners[0])).length() / 2;
        if (area < 1e-4) continue;
        const u = ids.reduce((s, i) => s + uv.getX(i), 0) / 3, v = ids.reduce((s, i) => s + uv.getY(i), 0) / 3;
        const at = Math.min(height - 1, Math.max(0, Math.floor(v * height))) * width + Math.min(width - 1, Math.floor((u % 1 + 1) % 1 * width));
        if (!groups.has(at)) groups.set(at, []);
        groups.get(at).push({middle: corners[0].add(corners[1]).add(corners[2]).multiplyScalar(1 / 3), area});
      }
    }
    assert.ok(groups.size > 0, `${what}: drawn`);
    for (const [t, list] of groups) {
      list.sort((a, b) => b.area - a.area);
      const seen = list.slice(0, 16).some(({middle}) => FROM.some(d => {
        caster.set(middle.clone().addScaledVector(d, 800), d.clone().negate());
        const hit = caster.intersectObject(view.root, true)[0];
        return Boolean(hit && materials(hit.object).some(m => textures(m).includes(texture)));
      }));
      assert.ok(seen, `${what} texel ${t} cannot be seen from above or from the chair (faces turned away, or covered)`);
    }
  }
});

test('the legends and the FN marks: printed upright as read from the chair, each on its own key', () => {
  let asked = 0, spec = null;
  // The page's print is a canvas texture, flipped as canvases are: row 0 at the top.
  const sheet = Object.assign(new T.DataTexture(new Uint8Array(4), 1, 1), {flipY: true});
  const view = createCaseKeyboard(T, {print: s => {asked++; spec = s; return sheet;}});
  assert.equal(asked, 1, 'printed once'); assert.equal(spec, KEYBOARD_PRINT);
  const keys = drawnTexels(view, view.light.texture), {columns, rows, cells} = KEYBOARD_PRINT, inverse = view.root.matrixWorld.clone().invert();
  let area = 0, upright = 0, own = 0, banded = 0;
  for (const o of meshes(view.root)) {
    if (!materials(o).some(m => textures(m).includes(sheet))) continue;
    const uv = o.geometry.attributes[sheet.channel ? `uv${sheet.channel}` : 'uv'], p = o.geometry.attributes.position, index = o.geometry.index, m = inverse.clone().multiply(o.matrixWorld);
    for (let t = 0; t < (index ? index.count : p.count); t += 3) {
      const [a, b, c] = [0, 1, 2].map(k => {const i = index ? index.getX(t + k) : t + k, q = new T.Vector3().fromBufferAttribute(p, i).applyMatrix4(m); return {x: q.x, z: q.z, u: uv.getX(i), v: uv.getY(i)};});
      // It reads only its own cell, so no part of a neighbouring cell's print shows on a cap.
      const row = Math.floor((1 - (a.v + b.v + c.v) / 3) * rows), column = Math.floor((a.u + b.u + c.u) / 3 * columns), e = 1e-6;
      if ([a, b, c].every(q => q.u >= column / columns - e && q.u <= (column + 1) / columns + e && 1 - q.v >= row / rows - e && 1 - q.v <= (row + 1) / rows + e)) banded++;
      else assert.fail(`a legend reads outside its cell: ${[a, b, c].map(q => `${q.u.toFixed(4)},${q.v.toFixed(4)}`).join(' ')}`);
      const e1 = [b.x - a.x, b.z - a.z], e2 = [c.x - a.x, c.z - a.z], det = e1[0] * e2[1] - e1[1] * e2[0];
      if (Math.abs(det) < .5) continue;                    // edge-on from above: not where the print is read
      // How u and v change across the triangle, along x (the owner's right) and z (toward the chair).
      const slope = (f0, f1, f2) => [((f1 - f0) * e2[1] - (f2 - f0) * e1[1]) / det, (e1[0] * (f2 - f0) - e2[0] * (f1 - f0)) / det];
      const [uX, uZ] = slope(a.u, b.u, c.u), [vX, vZ] = slope(a.v, b.v, c.v), w = Math.abs(det) / 2;
      area += w;
      if (uX > 0 && vZ < 0 && Math.abs(uZ) < .3 * uX && Math.abs(vX) < .3 * -vZ) upright += w;
      const cu = (a.u + b.u + c.u) / 3, cv = (a.v + b.v + c.v) / 3, cx = (a.x + b.x + c.x) / 3, cz = (a.z + b.z + c.z) / 3;
      const cell = cells[Math.floor((1 - cv) * rows) * columns + Math.floor(cu * columns)];
      let nearest = null, d = Infinity;
      for (const [i, q] of keys) {const e = Math.hypot(q.x - cx, q.z - cz); if (e < d) {d = e; nearest = KEYBOARD_KEYS[i];}}
      if (cell?.name === nearest) own += w;
    }
  }
  assert.ok(area > 0 && banded > 0, 'the print is drawn on the keys');
  const hint = ' (the print must be read through the uv set laid out for it: its texture.channel)';
  assert.ok(upright / area > .95, `upright from the chair over ${(100 * upright / area).toFixed(1)} % of the print${hint}`);
  assert.ok(own / area > .95, `on its own key over ${(100 * own / area).toFixed(1)} % of the print${hint}`);
});

// The page's own printLegends, taken out of case-view.js, on a canvas that
// keeps what is drawn on it: a mask of the pixels its white shapes cover (fills
// and round-ended strokes, sampled at pixel centres, inside the clip) and that
// its black shapes clear again. `canvas: false` gives a page without a 2D canvas.
function pagePrint({canvas: has2d = true, anisotropy = 16} = {}) {
  const page = code('case-view.js'), from = page.indexOf('function printLegends(');
  assert.ok(from >= 0, 'case-view.js prints the legends');
  let depth = 0, quote = null, to = page.indexOf(') {', from) + 2;   // the body, after the parameters' braces
  for (let i = to; i < page.length; i++) {
    const c = page[i];
    if (quote) {if (c === '\\') i++; else if (c === quote) quote = null; continue;}
    if (c === '"' || c === '\'' || c === '`') quote = c;
    else if (c === '{') depth++;
    else if (c === '}' && --depth === 0) {to = i + 1; break;}
  }
  const drawn = {canvas: null};
  const document = {createElement(tag) {
    assert.equal(tag, 'canvas');
    const canvas = {width: 0, height: 0, ground: null, mask: null, getContext: () => (has2d ? ctx : null)};
    let path = [], clip = null; const saved = [];
    const paint = (x, y, on) => {
      canvas.mask ??= new Uint8Array(canvas.width * canvas.height);
      if (x < 0 || y < 0 || x >= canvas.width || y >= canvas.height) return;
      if (clip && !(x + .5 >= clip[0] && x + .5 <= clip[2] && y + .5 >= clip[1] && y + .5 <= clip[3])) return;
      canvas.mask[y * canvas.width + x] = on ? 1 : 0;
    };
    const white = style => /^#fff(fff)?$|^white$/i.test(style), black = style => /^#000(000)?$|^black$/i.test(style);
    const ctx = {
      fillStyle: '#000', strokeStyle: '#000', lineWidth: 1, lineCap: 'butt', lineJoin: 'miter',
      fillRect(x, y, w, h) {if (black(this.fillStyle) && !canvas.ground) canvas.ground = [x, y, w, h, this.fillStyle];},
      save() {saved.push(clip);}, restore() {clip = saved.pop() ?? null;},
      rect(x, y, w, h) {path.push([[x, y], [x + w, y], [x + w, y + h], [x, y + h]]);},
      clip() {const pts = path.flat(); clip = [Math.min(...pts.map(p => p[0])), Math.min(...pts.map(p => p[1])), Math.max(...pts.map(p => p[0])), Math.max(...pts.map(p => p[1]))];},
      beginPath() {path = [];}, moveTo(x, y) {path.push([[x, y]]);}, lineTo(x, y) {(path.at(-1) ?? (path.push([]), path.at(-1))).push([x, y]);}, closePath() {},
      fill() {
        const on = white(this.fillStyle);
        if (!on && !black(this.fillStyle)) return;
        for (const poly of path) {
          const xs = poly.map(p => p[0]), ys = poly.map(p => p[1]);
          for (let y = Math.floor(Math.min(...ys)); y <= Math.ceil(Math.max(...ys)); y++) for (let x = Math.floor(Math.min(...xs)); x <= Math.ceil(Math.max(...xs)); x++) {
            let inside = false;
            for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
              const [xi, yi] = poly[i], [xj, yj] = poly[j];
              if ((yi > y + .5) !== (yj > y + .5) && x + .5 < (xj - xi) * (y + .5 - yi) / (yj - yi) + xi) inside = !inside;
            }
            if (inside) paint(x, y, on);
          }
        }
      },
      stroke() {
        if (!white(this.strokeStyle) || this.lineCap !== 'round' || this.lineJoin !== 'round') return;
        const r = this.lineWidth / 2;
        for (const line of path) for (let k = 0; k + 1 < line.length; k++) {
          const [[ax, ay], [bx, by]] = [line[k], line[k + 1]], dx = bx - ax, dy = by - ay, len = dx * dx + dy * dy || 1;
          for (let y = Math.floor(Math.min(ay, by) - r); y <= Math.ceil(Math.max(ay, by) + r); y++) for (let x = Math.floor(Math.min(ax, bx) - r); x <= Math.ceil(Math.max(ax, bx) + r); x++) {
            const t = Math.max(0, Math.min(1, ((x + .5 - ax) * dx + (y + .5 - ay) * dy) / len));
            if (Math.hypot(x + .5 - ax - t * dx, y + .5 - ay - t * dy) <= r) paint(x, y, true);
          }
        }
      },
    };
    drawn.canvas = canvas;
    return canvas;
  }};
  const renderer = {capabilities: {getMaxAnisotropy: () => anisotropy}};
  const print = new Function('document', 'T', 'renderer', `${page.slice(from, to)}\nreturn printLegends;`)(document, T, renderer);
  return {print, drawn};
}

test("the page prints every legend and FN mark: each shape where its lists put it, inside its own cell, holes cut out", () => {
  const {print, drawn} = pagePrint(), texture = print(KEYBOARD_PRINT), canvas = drawn.canvas, {columns, rows, width, height, cells} = KEYBOARD_PRINT;
  // A canvas texture of the whole sheet: white on black, read upright (canvases are flipped), mipmapped and
  // filtered at a slant (the graphics' most, up to 8), no colour space.
  assert.ok(texture.isCanvasTexture && texture.image === canvas);
  assert.deepEqual([canvas.width, canvas.height], [columns * width, rows * height]);
  assert.deepEqual(canvas.ground, [0, 0, canvas.width, canvas.height, '#000'], 'black first');
  assert.ok(texture.flipY && texture.colorSpace === T.NoColorSpace && texture.magFilter === T.LinearFilter && texture.minFilter === T.LinearMipmapLinearFilter && texture.generateMipmaps);
  assert.equal(texture.anisotropy, 8);
  assert.equal(pagePrint({anisotropy: 4}).print(KEYBOARD_PRINT).anisotropy, 4);
  const lit = (x, y) => canvas.mask?.[Math.floor(y) * canvas.width + Math.floor(x)] === 1;
  const middle = shape => [shape.filter((_, k) => k % 2 === 0), shape.filter((_, k) => k % 2)].map(list => list.reduce((s, v) => s + v, 0) / list.length);
  cells.forEach((item, i) => {
    const left = (i % columns) * width, top = Math.floor(i / columns) * height;
    // A stroke's segments are drawn where its list puts them, unless a hole or a later shape's cut is there.
    const cut = (x, y) => item.holes.some(h => {let inside = false; for (let a = 0, b = h.length - 2; a < h.length; b = a, a += 2) {
      if ((h[a + 1] > y) !== (h[b + 1] > y) && x < (h[b] - h[a]) * (y - h[a + 1]) / (h[b + 1] - h[a + 1]) + h[a]) inside = !inside;} return inside;});
    for (const line of item.strokes) for (let k = 0; k + 3 < line.length; k += 2) {
      const x = (line[k] + line[k + 2]) / 2, y = (line[k + 1] + line[k + 3]) / 2;
      if (!cut(x, y)) assert.ok(lit(left + x, top + y), `${item.name} (${item.face}): a stroke's middle is drawn`);
    }
    // Holes are black.
    for (const hole of item.holes) {const [x, y] = middle(hole); assert.ok(!lit(left + x, top + y), `${item.name}: a hole is cut out`);}
    // Nothing of it outside its cell: the cell's corners stay black.
    for (const [cx, cy] of [[1, 1], [width - 2, 1], [1, height - 2], [width - 2, height - 2]]) assert.ok(!lit(left + cx, top + cy), `${item.name}: a corner is black`);
  });
  const at = (name, face, x, y) => {const i = cells.findIndex(c => c.name === name && c.face === face); return lit((i % columns) * width + x, Math.floor(i / columns) * height + y);};
  // The signs read the right way up: the up arrow's point at its top, its opening below it.
  const up = cells.find(c => c.name === 'Up' && c.face === 'top').strokes[0], apex = [up[2], up[3]];
  assert.ok(apex[1] < up[1] && at('Up', 'top', apex[0], apex[1]) && !at('Up', 'top', apex[0], up[1]), 'the up arrow points up');
  // Backspace's arrow points left: its head at the left end of its shaft.
  const back = cells.find(c => c.name === 'Backspace' && c.face === 'top').strokes;
  assert.ok(back[0][2] < back[0][0] && back[1][0] < back[1][2], 'the backspace arrow points left');
  // The four panes of the Windows key, with the gap between them.
  const panes = cells.find(c => c.name === 'LWin' && c.face === 'top').fills.map(middle);
  assert.equal(panes.length, 4);
  const [mx, my] = [panes.reduce((s, p) => s + p[0], 0) / 4, panes.reduce((s, p) => s + p[1], 0) / 4];
  assert.ok(!at('LWin', 'top', mx, my) && panes.every(([x, y]) => at('LWin', 'top', x, y)), 'the Windows key\'s panes');
  // Copilot's logo has its cuts.
  assert.ok(cells.find(c => c.name === 'Super' && c.face === 'top').holes.length >= 3, 'the Copilot key\'s logo, cut');
  // Without a 2D canvas, or given nonsense, there is no print and nothing throws.
  assert.equal(pagePrint({canvas: false}).print(KEYBOARD_PRINT), null);
  assert.equal(pagePrint().print({columns: 0, rows: 9, width: 96, height: 48, cells: []}), null);
  assert.equal(pagePrint().print({columns: 8, rows: 9, cells: []}), null);
});

// ---- its card and its cable ---------------------------------------------------------
test("its card: whether the PC sees its hub, and the socket that hub is in", () => {
  const socket = createCaseBoard(T).sockets['lan1-usb-c'];
  assert.equal(keyboardStatus(null, null).state, 'unknown');
  assert.equal(keyboardStatus({devices: 'x'}, socket).state, 'unknown');
  // The keyboard and the deck sit behind its hub; without the hub it is not there.
  assert.equal(keyboardStatus({devices: [{vendor: '1b1c', product: '2b0c', location: '0x80000203', hubs: [1]}]}, null).state, 'missing');
  // A reading: the hub straight in the rear USB-C (a port case-board.js maps), the keyboard on its port 1, the deck on 2.
  const reading = {devices: [{vendor: '1b1c', product: '2b19', location: '0x80000203', hubs: []}, {vendor: '1b1c', product: '2b0c', location: '0x80000203', hubs: [1]},
    {vendor: '1b1c', product: '2b18', location: '0x80000203', hubs: [2]}]};
  assert.equal(usbSocketFor(reading, KEYBOARD_USB.vendor, KEYBOARD_USB.product), 'lan1-usb-c');
  assert.equal(usbSocketFor(reading, '1b1c', '2b0c'), null, 'the keyboard itself sits behind its hub');
  const status = keyboardStatus(reading, socket);
  assert.equal(status.state, 'connected'); assert.ok(status.where.includes(socket.name), status.where);
  assert.equal(keyboardStatus(reading, null).state, 'connected');
  assert.ok(!keyboardStatus(reading, null).where.includes(socket.name));
});

// A cable's path, sampled evenly, its radius and its length.
function cablePath(view, n = 1200) {
  const tube = view.cable.children.find(o => o.name === 'Cable'), path = tube.geometry.parameters.path;
  return {tube, points: path.getSpacedPoints(n), radius: tube.geometry.parameters.radius, length: path.getLength()};
}
const apart = (a, b) => {let best = Infinity; for (const p of a.points) for (const q of b.points) best = Math.min(best, p.distanceToSquared(q)); return Math.sqrt(best);};
// Every socket a cable can be handed: the mapped ones on the I/O shield and the case's front.
const SOCKETS = () => {const board = createCaseBoard(T), model = createCaseModel(T); return [...new Set(Object.values(USB_SOCKETS))].map(id => board.sockets[id] ?? model.sockets[id]);};

test("its cable runs from the plug in its back to a plug in the PC's socket, on the cloth and the desk, or under the case", () => {
  const view = createCaseKeyboard(T), socket = createCaseBoard(T).sockets['lan1-usb-c'], body = localBox(view, true);
  // Its own plug is always seated low in the back, in one of the two sockets at
  // the middle of the back edge (215 to 245 mm from the left end, give or take
  // 10), and leaves straight back.
  const own = view.root.children.find(o => o.name === 'USB-C plug');
  assert.ok(own, 'the plug in its back');
  view.root.updateMatrixWorld(true);
  const at = own.position, out = new T.Vector3(0, 0, 1).applyQuaternion(own.quaternion);
  assert.ok(Math.abs(at.z - body.min.z) < 1 && at.y > 0 && at.y < 12, `in the back face, low: ${at.toArray()}`);
  assert.ok(at.x + KEYBOARD_DIMENSIONS.width / 2 > 205 && at.x + KEYBOARD_DIMENSIONS.width / 2 < 255, `at the middle of the back edge: ${at.x + KEYBOARD_DIMENSIONS.width / 2} mm from the left end`);
  assert.ok(out.distanceTo(new T.Vector3(0, 0, -1)) < 1e-9, 'straight back');
  // To the rear USB-C: a plug seated in the socket, pointing out of it.
  setKeyboardCable(T, view, socket);
  const plug = view.cable.children.find(o => o.name === 'USB-C plug'), {tube, points, radius, length} = cablePath(view);
  assert.ok(plug && tube);
  assert.deepEqual(plug.position.toArray(), socket.position);
  assert.ok(new T.Vector3(0, 0, 1).applyQuaternion(plug.quaternion).distanceTo(new T.Vector3(...socket.outward)) < 1e-9);
  // From the end of one plug's boot to the end of the other's.
  const start = view.root.localToWorld(at.clone().addScaledVector(out, KEYBOARD_PLUG_REACH));
  const end = new T.Vector3(...socket.position).addScaledVector(new T.Vector3(...socket.outward), KEYBOARD_PLUG_REACH);
  assert.ok(points[0].distanceTo(start) < .5 && points.at(-1).distanceTo(end) < .5, `from ${points[0].toArray()} to ${points.at(-1).toArray()}`);
  // Braided, about 4 mm across; long enough to reach, no longer than the 1.8 m cables Corsair ships.
  assert.ok(radius * 2 >= 3.5 && radius * 2 <= 5, `${radius * 2} mm across`);
  assert.ok(length > 900 && length < 1800, `${length.toFixed(0)} mm`);
  // On the desk and the cloth, never through them, nor above its socket.
  for (const p of points) {
    const floor = onPad(p.x, p.z, radius) ? PAD_DIMENSIONS.height : 0;
    assert.ok(p.y >= floor + radius - .01, `through the ${floor ? 'pad' : 'desk'} at ${p.toArray().map(v => v.toFixed(1))}`);
    assert.ok(p.y <= socket.position[1] + 4, 'above its socket');
  }
  // Rebuilt only when the socket changes, the old one let go.
  let disposed = false; tube.geometry.addEventListener('dispose', () => {disposed = true;});
  setKeyboardCable(T, view, {...socket, name: 'the same socket again'});
  assert.equal(cablePath(view).tube, tube, 'the same socket: nothing rebuilt');
  // With no socket known: no plug, along the desk and under the case, below its floor, between its legs.
  setKeyboardCable(T, view, null);
  assert.ok(disposed, 'the old cable is disposed');
  assert.deepEqual(view.cable.children.map(o => o.name), ['Cable']);
  const last = cablePath(view).points.at(-1);
  assert.ok(Math.abs(last.x) < CASE_DIMENSIONS.length / 2 - 20 && Math.abs(last.z) < CASE_DIMENSIONS.width / 2 - 20 && last.y < 26, `ends under the case at ${last.toArray()}`);
  let under = false; view.cable.traverseAncestors(a => {under ||= a === view.root;});
  assert.ok(!under, 'the cable is its own group');
});

test("its cable is clear of the keyboard, the monitor's foot and head, the mouse, the pad's hub box and the case, to any socket", () => {
  const monitor = createCaseMonitor(T), mouse = createCaseMouse(T), pad = createCaseMousepad(T);
  for (const object of [monitor.root, mouse.root, pad.root]) object.updateMatrixWorld(true);
  const toMonitor = monitor.root.matrixWorld.clone().invert(), mouseBox = new T.Box3().setFromObject(mouse.root), hub = new T.Box3();
  pad.root.children.filter(o => /Hub cap|Satin black plastic/.test(o.name)).forEach(o => hub.expandByObject(o));
  // The head: the monitor from the picture's bottom edge up.
  const head = new T.Box3(), v = new T.Vector3();
  monitor.root.traverse(o => {
    if (!o.isMesh) return;
    const p = o.geometry.attributes.position, toLocal = toMonitor.clone().multiply(o.matrixWorld);
    for (let i = 0; i < p.count; i++) if (v.fromBufferAttribute(p, i).applyMatrix4(toLocal).y >= MONITOR_SCREEN.bottom) head.expandByPoint(v.fromBufferAttribute(p, i).applyMatrix4(o.matrixWorld));
  });
  const [L, Wd, H] = [CASE_DIMENSIONS.length / 2, CASE_DIMENSIONS.width / 2, CASE_DIMENSIONS.height];
  for (const socket of [...SOCKETS(), null]) {
    const view = createCaseKeyboard(T); setKeyboardCable(T, view, socket); view.root.updateMatrixWorld(true);
    const {points, radius} = cablePath(view), toKeyboard = view.root.matrixWorld.clone().invert(), body = localBox(view, true), where = socket?.name ?? 'no socket';
    const grown = box => box.clone().expandByScalar(radius);
    for (const p of points) {
      const at = `${where}, at ${p.toArray().map(n => n.toFixed(1))}`, k = p.clone().applyMatrix4(toKeyboard), q = p.clone().applyMatrix4(toMonitor);
      assert.ok(!(k.x > body.min.x - radius && k.x < body.max.x + radius && k.z > body.min.z + .5 && k.y < body.max.y + radius), `through the keyboard: ${at}`);
      if (onMonitorFoot(q.x, q.z, radius)) assert.ok(q.y >= MONITOR_STAND.foot.thickness + radius - .01, `through the monitor's foot: ${at}`);
      assert.ok(!grown(head).containsPoint(p), `through the monitor's head: ${at}`);
      assert.ok(!grown(mouseBox).containsPoint(p), `through the mouse: ${at}`);
      assert.ok(!grown(hub).containsPoint(p), `through the pad's hub box: ${at}`);
      // Never in the case; with no socket known it ends under it, below its floor (26 mm up, between its legs).
      const inCase = p.x > -L - 11 - radius && p.x < L + radius && Math.abs(p.z) < Wd + radius && p.y < H + radius;
      assert.ok(!inCase || (!socket && p.y <= 26 - radius), `inside the case: ${at}`);
    }
  }
});

test("where its cable crosses the mouse's cable it lies over it, and it keeps off the monitor's", () => {
  const board = createCaseBoard(T), pad = createCaseMousepad(T), mouse = createCaseMouse(T), monitor = createCaseMonitor(T);
  // The monitor on its socket as the stream may name it (the PowerColor's port 4, the opening nearest the board), or none.
  const today = displayPlace({displays: [{connector: 'DP', port: 4, ports: 4, connected: true, card: {vendor: '1002', device: '7551', subsystem_vendor: '148c', subsystem_device: '2443'}, nth: 1, alike: 1}]}, createCaseGpus(T).cards);
  assert.ok(today.socket, 'the monitor\'s socket is drawn');
  for (const socket of [...SOCKETS(), null]) {
    const view = createCaseKeyboard(T); setKeyboardCable(T, view, socket);
    const mine = cablePath(view), where = socket?.name ?? 'no socket';
    // Every way the mouse's cable runs: to the pad hub's side socket or its
    // front one, off the pad to under the case, a rear socket.
    for (const theirs of [pad.sockets.side, pad.sockets.front, null, board.sockets['lan1-usb']]) {
      if (socket && theirs && socket.position.every((v, i) => v === theirs.position[i])) continue;   // one socket holds one plug
      setMouseCable(T, mouse, theirs);
      const cable = cablePath(mouse), gap = apart(mine, cable);
      assert.ok(gap >= mine.radius + cable.radius - .05, `to ${where}: through the mouse's cable to ${theirs?.name ?? 'under the case'} (${gap.toFixed(2)} mm between their middles)`);
    }
    for (const theirs of [today.socket, null]) {
      setMonitorCable(T, monitor, theirs);
      const cable = cablePath(monitor), gap = apart(mine, cable);
      assert.ok(gap >= mine.radius + cable.radius - .05, `to ${where}: through the monitor's cable (${gap.toFixed(2)} mm)`);
    }
  }
});

// ---- the keystroke rule ---------------------------------------------------------------
// A module's code without its comments (strings and templates kept).
function code(name) {
  const text = readFileSync(new URL(name, assets), 'utf8');
  let out = '', quote = null;
  for (let i = 0; i < text.length;) {
    const c = text[i], next = text[i + 1];
    if (quote) {out += c; if (c === '\\') {out += next ?? ''; i += 2; continue;} if (c === quote) quote = null; i++; continue;}
    if (c === '/' && next === '/') {while (i < text.length && text[i] !== '\n') i++; continue;}
    if (c === '/' && next === '*') {const end = text.indexOf('*/', i + 2); i = end < 0 ? text.length : end + 2; out += ' '; continue;}
    if (c === '"' || c === '\'' || c === '`') quote = c;
    out += c; i++;
  }
  return out;
}
test("a tapped deck cap squeezes alone, its normals exactly as worked out over the whole shape, and only its stretch is sent again", () => {
  const view = createCaseKeyboard(T), caps = view.deck.caps, g = caps.geometry, p = g.attributes.position, n = g.attributes.normal, each = caps.each * 3;
  const bytes = array => Buffer.from(array.buffer, array.byteOffset, array.byteLength);
  // two squeezes overlapping, as two quick taps make them, and both back at rest
  for (const [key, amount] of [[9, .5], [9, 1], [4, .3], [9, .62], [0, .7], [4, 0], [11, 1], [9, 0], [0, 0], [11, 0]]) {
    const before = p.array.slice();
    pressKeyboardDeck(T, view, key, amount);
    for (let i = 0; i < p.array.length; i++) if (i < key * each || i >= (key + 1) * each) assert.equal(p.array[i], before[i], 'another cap moved');
    const whole = new T.BufferGeometry();
    whole.setAttribute('position', new T.BufferAttribute(p.array.slice(), 3)); whole.setIndex(g.index.clone()); whole.computeVertexNormals();
    assert.equal(Buffer.compare(bytes(n.array), bytes(whole.attributes.normal.array)), 0, `key ${key} at ${amount}: the normals as for the whole shape`);
    for (const attribute of [p, n]) assert.deepEqual(attribute.updateRanges.at(-1), {start: key * each, count: each});
  }
  // at rest again: every point where it began
  assert.equal(Buffer.compare(bytes(p.array), bytes(caps.rest)), 0);
});

const TYPING = /\b(addEventListener|removeEventListener|onkeydown|onkeyup|onkeypress|oninput|onbeforeinput|KeyboardEvent|InputEvent|getModifierState|listenToKeyEvents)\b|['"`](keydown|keyup|keypress|input|beforeinput|textInput|compositionstart|compositionupdate|compositionend)['"`]/;

test('the keystroke rule: nothing drawing the keyboard listens to typing or reads a key', () => {
  // The module touches no page at all.
  const module = code('case-keyboard.js');
  assert.doesNotMatch(module, TYPING);
  assert.doesNotMatch(module, /\b(document|window|navigator|globalThis|EventTarget)\b/);
  // The page's keyboard wiring: every line naming it, and its legends' printer.
  const page = code('case-view.js'), lines = page.split('\n');
  const wiring = lines.filter(line => /\bkeyboard\b|KEYBOARD_|CaseKeyboard|KeyboardCable|keyboard(Status|Socket|Hub|Hit)|printLegends/.test(line));
  assert.ok(wiring.length >= 8, 'the wiring is found');
  for (const line of wiring) assert.doesNotMatch(line, TYPING, line.trim());
  const start = lines.findIndex(line => /function printLegends/.test(line));
  let depth = 0, end = start;
  for (; end < lines.length; end++) {depth += (lines[end].match(/\{/g) ?? []).length - (lines[end].match(/\}/g) ?? []).length; if (end > start && depth <= 0) break;}
  assert.ok(start >= 0 && end > start);
  assert.doesNotMatch(lines.slice(start, end + 1).join('\n'), TYPING, 'the printer');
  // The page's only key listeners: Escape closes its cards, and the camera's
  // arrow keys (OrbitControls) move the camera. Neither reaches the keyboard.
  const listened = [...page.matchAll(/addEventListener\(\s*['"]([A-Za-z]+)['"]/g)].map(m => m[1]).filter(type => /^(key|input|beforeinput|composition|textinput)/i.test(type));
  assert.deepEqual(listened, ['keydown']);
  const escape = lines.find(line => /addEventListener\(\s*['"]keydown['"]/.test(line));
  assert.match(escape, /event\.key === 'Escape'/);
  assert.doesNotMatch(escape, /keyboard|paint|light/i);
  assert.equal(page.match(/\blistenToKeyEvents\b/g)?.length, 1);
  // Nowhere in the page's modules is a key event read.
  for (const name of readdirSync(assets).filter(n => /^case-.*\.js$/.test(n))) assert.doesNotMatch(code(name), /\b(KeyboardEvent|getModifierState)\b/, name);
  assert.doesNotMatch(code('case-lights.js'), TYPING);
});
