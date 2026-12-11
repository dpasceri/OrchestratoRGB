// The NIGHTSWORD RGB, built headless with the bundled three.js: a frame of its four colours
// lights its four parts, and any other frame leaves them dark. No browser, network or
// household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const assets = new URL('../orchestratorgb/page/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {createCaseMouse, paintCaseMouse, MOUSE_POSE} = await import(new URL('case-mouse.js', assets));

const meshes = root => {const found = []; root.traverse(o => {if (o.isMesh) found.push(o);}); return found;};
const near = (a, b, tolerance, what) => assert.ok(Math.abs(a - b) <= tolerance, `${what}: ${a} against ${b}`);
// The mouse in its own axes (+X its nose, +Y up, +Z its right), unturned at the origin.
function alone() {
  const view = createCaseMouse(T);
  view.root.position.set(0, 0, 0); view.root.rotation.set(0, 0, 0); view.root.updateMatrixWorld(true);
  return view;
}
const boxOf = (objects) => {const box = new T.Box3(); for (const o of objects) box.expandByObject(o); return box;};

test('a frame of four colours lights the four parts; any other frame leaves them dark', () => {
  const view = alone(), colors = [[255, 0, 0], [0, 255, 0], [0, 0, 255], [255, 255, 255]];
  assert.equal(paintCaseMouse(T, view, {status: 'ok', colors}), true);
  view.leds.forEach((material, i) => assert.deepEqual(material.color.getHex(T.SRGBColorSpace), new T.Color().setRGB(...colors[i].map(c => c / 255), T.SRGBColorSpace).getHex(T.SRGBColorSpace)));
  for (const broken of [null, {status: 'ok', colors: colors.slice(1)}, {status: 'unavailable', colors}, {status: 'ok', colors: [[256, 0, 0], ...colors.slice(1)]}]) {
    assert.equal(paintCaseMouse(T, view, broken), false);
    assert.ok(view.leds.every(m => m.color.getHex() === 0));
  }
});
