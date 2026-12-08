// The GALLEON 100 SD's palm rest, built headless with the bundled three.js, on
// the keyboard's front as the page draws it. These pin its size against
// Corsair's figures and the two top views it was traced from, its place
// against the keyboard and on the mouse pad, its budget, that it gives no light
// and touches no page, and that a tap on it is a tap on the keyboard. No
// browser, network or household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import {counted, cpuMs} from './build_work.mjs';
import {readFileSync} from 'node:fs';

const assets = new URL('../ledlab/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {createPalmRest, PALM_REST_DIMENSIONS, PALM_REST_REACH} = await import(new URL('case-palm-rest.js', assets));
const {createCaseKeyboard, keyboardDeckPart} = await import(new URL('case-keyboard.js', assets));
const {createCaseMousepad, PAD_DIMENSIONS, caseToPad, onPad} = await import(new URL('case-mousepad.js', assets));

const meshes = root => {const found = []; root.traverse(o => {if (o.isMesh) found.push(o);}); return found;};
const materials = mesh => [mesh.material].flat();
const near = (a, b, tolerance, what) => assert.ok(Math.abs(a - b) <= tolerance, `${what}: ${a} against ${b}`);
// Bounds in `frame`'s own axes of the meshes under `root` (or of those `keep` picks).
function boxIn(frame, root, keep = () => true) {
  frame.updateMatrixWorld(true);
  const inverse = frame.matrixWorld.clone().invert(), box = new T.Box3(), v = new T.Vector3();
  for (const o of meshes(root)) {
    if (!keep(o)) continue;
    const p = o.geometry.attributes.position, m = inverse.clone().multiply(o.matrixWorld);
    for (let i = 0; i < p.count; i++) box.expandByPoint(v.fromBufferAttribute(p, i).applyMatrix4(m));
  }
  return box;
}
const inPlug = object => {let found = false; object.traverseAncestors(a => {found ||= a.name === 'USB-C plug';}); return found;};
// The keyboard with its rest on its front, as the page adds it.
function keyboardWithRest() {
  const keyboard = createCaseKeyboard(T), rest = createPalmRest(T);
  keyboard.root.add(rest.root);
  return {keyboard, rest};
}

test('its interface: frozen figures, a root in millimetres, nothing else to wire', () => {
  assert.ok(Object.isFrozen(PALM_REST_DIMENSIONS));
  // Corsair's quick start guide: 448 x 89 x 21 mm.
  assert.deepEqual({...PALM_REST_DIMENSIONS}, {width: 448, depth: 89, height: 21});
  const view = createPalmRest(T);
  assert.ok(view.root.isGroup);
  assert.equal(view.root.userData.units, 'mm');
  assert.deepEqual(view.root.userData.dimensions, PALM_REST_DIMENSIONS);
  // Its own frame is the keyboard's: no pose of its own.
  assert.deepEqual(view.root.position.toArray(), [0, 0, 0]);
  assert.deepEqual(view.root.quaternion.toArray(), [0, 0, 0, 1]);
  assert.ok(Number.isFinite(PALM_REST_REACH));
});

test('built headless, inside a small budget, with sound geometry', () => {
  // What it makes, counted (build_work.mjs): about 23,000 numbers. And how long it
  // takes: this thread's processor time, the best of three builds, within its 60 ms.
  const {value: view, work} = counted(T, () => createPalmRest(T));
  assert.ok(work <= 200_000, `${work} numbers made`);
  const ms = cpuMs(() => createPalmRest(T));
  assert.ok(ms < 60, `built in ${ms.toFixed(1)} ms of processor time`);
  const parts = meshes(view.root);
  // Merged by material: the cushion, the base, the plate and its print.
  assert.ok(parts.length <= 4, `${parts.length} draws`);
  const triangles = parts.reduce((n, o) => n + (o.geometry.index ? o.geometry.index.count : o.geometry.attributes.position.count) / 3, 0);
  assert.ok(triangles <= 5000, `${triangles} triangles`);
  for (const o of parts) {
    const g = o.geometry, count = g.attributes.position.count;
    for (const [name, attribute] of Object.entries(g.attributes)) assert.ok(attribute.array.every(Number.isFinite), `${o.name}: a NaN in its ${name}`);
    assert.ok(g.attributes.normal, `${o.name} has normals`);
    if (g.index) assert.ok(g.index.array.every(i => i >= 0 && i < count), `${o.name}: an index out of range`);
    assert.ok(o.receiveShadow, `${o.name} receives shadows`);
  }
  // The cushion and the base cast the rest's shadow.
  assert.ok(parts.filter(o => o.castShadow).length >= 2);
});

test('its size is Corsair\'s and the top views\'', () => {
  const box = boxIn(createPalmRest(T).root, createPalmRest(T).root), size = box.getSize(new T.Vector3());
  // As wide as the keyboard (448.4 mm measured on Corsair's top view, 448 published).
  near(size.x, PALM_REST_DIMENSIONS.width, .5, 'width');
  near((box.min.x + box.max.x) / 2, 0, 1e-6, 'centred on the keyboard');
  // 88.6 and 88.8 mm deep on the two top views, 89 published.
  near(size.z, 88.7, .3, 'depth as measured'); near(size.z, PALM_REST_DIMENSIONS.depth, .5, 'depth as published');
  // 21 mm at its highest, lying on the surface.
  near(size.y, PALM_REST_DIMENSIONS.height, .25, 'height');
  near(box.min.y, 0, 1e-6, 'on the surface');
  near(PALM_REST_REACH, box.max.z, 1e-4, 'PALM_REST_REACH is its front edge');
});

test('its top: highest a third of the way in, lower at the front, as the fitted render shows', () => {
  const view = createPalmRest(T), cushion = meshes(view.root).find(o => /leatherette/.test(o.name)), p = cushion.geometry.attributes.position;
  const back = boxIn(view.root, view.root).min.z;
  // The highest point of the cushion within a millimetre of x = 0, at depth d from the back face.
  const height = d => {let best = -Infinity; for (let i = 0; i < p.count; i++) if (Math.abs(p.getX(i)) < 1.5 && Math.abs(p.getZ(i) - back - d) < 2.5) best = Math.max(best, p.getY(i)); return best;};
  // Silhouette heights from Elgato's render through a camera fitted to 55 key
  // legends (about a millimetre): rounding over at the back, 21 mm from 15 to 30
  // mm in, falling to about 18.5 mm two thirds of the way.
  for (const [d, h] of [[7, 20.2], [12, 20.75], [21, 21], [29, 20.9], [41, 20.6], [53, 19.9], [67, 18.5]]) near(height(d), h, 1, `the top ${d} mm in`);
  assert.ok(height(86) < height(67) && height(86) > 12, `low at the front: ${height(86)}`);
});

test('it meets the keyboard\'s front edge without sinking into it, end to end', () => {
  const {keyboard, rest} = keyboardWithRest();
  const body = boxIn(keyboard.root, keyboard.root, o => !inPlug(o) && !isRest(o, rest)), mine = boxIn(keyboard.root, rest.root);
  const gap = mine.min.z - body.max.z;
  assert.ok(gap >= 0 && gap <= .5, `its back face ${gap.toFixed(3)} mm in front of the keyboard's front edge`);
  near(mine.min.x, body.min.x, .5, 'its left end with the keyboard\'s'); near(mine.max.x, body.max.x, .5, 'its right end with the keyboard\'s');
  near(mine.min.y, body.min.y, .01, 'on the same surface');
  // Its back edge stands below the keyboard's top face at the front (17.8 mm), so
  // the keyboard's front bevel shows over it, as in every photo of the two together.
  const back = boxIn(keyboard.root, rest.root, o => /leatherette/.test(o.name));
  const cushion = meshes(rest.root).find(o => /leatherette/.test(o.name)).geometry.attributes.position;
  let edge = -Infinity;
  for (let i = 0; i < cushion.count; i++) if (cushion.getZ(i) <= back.min.z + 1) edge = Math.max(edge, cushion.getY(i));
  assert.ok(edge < 17.8, `its back edge ${edge.toFixed(2)} mm high`);
});
const isRest = (object, rest) => {let mine = false; object.traverseAncestors(a => {mine ||= a === rest.root;}); return mine || object === rest.root;};

test('with the keyboard it lies wholly on the cloth of the mouse pad, inside the stitched rim', () => {
  const {keyboard, rest} = keyboardWithRest();
  keyboard.root.updateMatrixWorld(true);
  const v = new T.Vector3();
  let lowest = Infinity;
  for (const o of meshes(rest.root)) {
    const p = o.geometry.attributes.position;
    for (let i = 0; i < p.count; i++) {
      v.fromBufferAttribute(p, i).applyMatrix4(o.matrixWorld);
      lowest = Math.min(lowest, v.y);
      if (!onPad(v.x, v.z, -5.5)) assert.fail(`${o.name} leaves the cloth at ${caseToPad(v.toArray()).map(n => n.toFixed(1))}`);
    }
  }
  near(lowest, PAD_DIMENSIONS.height, 1e-6, 'on the cloth\'s top');
});

test('a tap on it is a tap on the keyboard: found before the pad, and never a deck key or dial', () => {
  const {keyboard, rest} = keyboardWithRest(), pad = createCaseMousepad(T), caster = new T.Raycaster();
  keyboard.root.updateMatrixWorld(true); pad.root.updateMatrixWorld(true);
  const box = boxIn(keyboard.root, rest.root);
  const ours = object => {let mine = false; object.traverseAncestors(a => {mine ||= a === keyboard.root;}); return mine;};
  for (const from of [[0, 1, 0], [0, .5, 1]]) for (let i = 0; i <= 8; i++) for (let j = 0; j <= 3; j++) {
    const target = keyboard.root.localToWorld(new T.Vector3(box.min.x + (box.max.x - box.min.x) * (.03 + .94 * i / 8), 8, box.min.z + (box.max.z - box.min.z) * (.15 + .7 * j / 3)));
    const direction = new T.Vector3(...from).normalize().transformDirection(keyboard.root.matrixWorld);
    caster.set(target.clone().addScaledVector(direction, 600), direction.clone().negate());
    const hit = caster.intersectObjects([keyboard.root, pad.root], true)[0];
    assert.ok(hit && ours(hit.object) && isRest(hit.object, rest), `at ${i}, ${j} from ${from}: ${hit?.object.name}`);
    assert.equal(keyboardDeckPart(keyboard, hit), null, 'a tap on the rest presses nothing');
  }
});

test('it gives no light: nothing glows, nothing is unlit, no light and no picture', () => {
  const view = createPalmRest(T);
  view.root.traverse(o => assert.ok(!o.isLight, `${o.name} is a light`));
  for (const o of meshes(view.root)) for (const m of materials(o)) {
    assert.ok(m.isMeshStandardMaterial, `${o.name}: a lit material`);
    assert.equal(m.emissive.r + m.emissive.g + m.emissive.b, 0, `${o.name} glows`);
    assert.ok(!Object.values(m).some(v => v?.isTexture), `${o.name} reads a picture`);
    assert.ok(!m.transparent, `${o.name} is see-through`);
  }
});

test('pure geometry: it touches no page, network, storage or input', () => {
  const text = readFileSync(new URL('case-palm-rest.js', assets), 'utf8').replace(/\/\*[\s\S]*?\*\/|\/\/[^\n]*/g, '');
  assert.doesNotMatch(text, /\b(document|window|navigator|globalThis|fetch|XMLHttpRequest|WebSocket|EventSource|localStorage|sessionStorage|indexedDB|addEventListener|KeyboardEvent)\b/);
  assert.doesNotMatch(text, /^\s*import\b/m, 'it imports nothing: three.js comes in as T');
});
