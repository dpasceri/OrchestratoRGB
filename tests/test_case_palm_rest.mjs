// The GALLEON 100 SD's palm rest, built headless with the bundled three.js: its size
// against Corsair's figures and the two top views it was traced from. No browser, network
// or household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import {counted, cpuMs} from './build_work.mjs';
import {readFileSync} from 'node:fs';

const assets = new URL('../orchestratorgb/page/', import.meta.url);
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

const isRest = (object, rest) => {let mine = false; object.traverseAncestors(a => {mine ||= a === rest.root;}); return mine || object === rest.root;};
