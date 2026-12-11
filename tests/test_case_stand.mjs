// The Corsair ST100 RGB headset stand, built headless with the bundled three.js: nine
// colours by its id light it, and anything else leaves it dark. No browser, network or
// household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import {counted, cpuMs} from './build_work.mjs';

const assets = new URL('../orchestratorgb/page/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {createCaseStand, paintCaseStand, setStandCable, STAND_LEDS, STAND_POSE, STAND_DIMENSIONS, PERIMETER} =
  await import(new URL('case-stand.js', assets));

const meshes = root => {const found = []; root.traverse(o => {if (o.isMesh) found.push(o);}); return found;};
const near = (a, b, tolerance, what) => assert.ok(Math.abs(a - b) <= tolerance, `${what}: ${a} against ${b}`);
const inPlug = object => {let found = false; object.traverseAncestors(a => {found ||= a.name === 'USB Micro-B plug';}); return found;};
// Every vertex of the meshes `keep` picks, in the stand's own frame.
function points(view, keep = () => true) {
  view.root.updateMatrixWorld(true);
  const inverse = view.root.matrixWorld.clone().invert(), out = [];
  for (const o of meshes(view.root)) {
    if (!keep(o)) continue;
    const p = o.geometry.attributes.position, m = inverse.clone().multiply(o.matrixWorld);
    for (let i = 0; i < p.count; i++) out.push(new T.Vector3().fromBufferAttribute(p, i).applyMatrix4(m));
  }
  return out;
}

test('its lights: nine colours by id light it; anything else leaves it dark', () => {
  const view = createCaseStand(T), nine = STAND_LEDS.map((_, i) => [30 * i, 255 - 25 * i, 128]);
  assert.equal(paintCaseStand(T, view, {status: 'ok', colors: nine}), true);
  assert.equal(view.live, true);
  assert.ok(view.light.data.some((v, i) => i % 4 !== 3 && v > 0), 'the pipe lit');
  assert.ok(view.logo.emissive.r + view.logo.emissive.g + view.logo.emissive.b > 0, 'the logo lit');
  for (const source of [{status: 'ok', colors: nine.slice(1)}, {status: 'stale', colors: nine}, {status: 'ok', colors: [...nine.slice(1), [256, 0, 0]]}, null]) {
    assert.equal(paintCaseStand(T, view, source), false);
    assert.ok(view.light.data.every((v, i) => v === (i % 4 === 3 ? 255 : 0)), 'the pipe dark');
    assert.deepEqual(view.logo.emissive.toArray(), [0, 0, 0]);
  }
});
