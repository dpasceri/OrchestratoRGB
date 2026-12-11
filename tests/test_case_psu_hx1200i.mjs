// The HX1200i SHIFT power supply's model, built headless with the bundled three.js: its size
// against Corsair's, fan down, centred on its own origin. No browser, network or household
// data.
import test from 'node:test';
import assert from 'node:assert/strict';
import {counted} from './build_work.mjs';
import {readFileSync} from 'node:fs';

const assets = new URL('../orchestratorgb/page/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const psu = await import(new URL('case-psu-hx1200i.js', assets));
const {createHX1200iShift, HX1200I_SHIFT_DIMENSIONS: SIZE, HX1200I_SHIFT_FRAME: FRAME, HX1200I_SHIFT_HOLES: HOLES, HX1200I_SHIFT_INFO: INFO} = psu;

const {value: built, work, ms} = counted(T, () => createHX1200iShift(T));
built.root.updateMatrixWorld(true);
const meshes = [];
built.root.traverse(o => {if (o.isMesh) meshes.push(o);});
const named = name => meshes.find(m => m.name === `HX1200i SHIFT · ${name}`);
const near = (a, b, tolerance, what) => assert.ok(Math.abs(a - b) <= tolerance, `${what}: ${a} against ${b} ± ${tolerance}`);
// Every vertex of the meshes `keep` accepts, in the supply's frame.
function* vertices(keep = () => true) {
  const v = new T.Vector3();
  for (const mesh of meshes) {
    if (!keep(mesh)) continue;
    const p = mesh.geometry.attributes.position;
    for (let i = 0; i < p.count; i++) yield v.fromBufferAttribute(p, i).applyMatrix4(mesh.matrixWorld);
  }
}
const ray = new T.Raycaster();
const first = (from, dir) => {ray.set(new T.Vector3(...from), new T.Vector3(...dir).normalize()); return ray.intersectObjects(meshes, false)[0];};

test("its box is Corsair's 200 x 150 x 86 mm, fan down, centred on its own origin", () => {
  assert.deepEqual({...SIZE}, {length: 200, width: 150, height: 86});
  assert.deepEqual({...FRAME}, {back: -100, front: 100, fan: -43, top: 43, label: 75, shift: -75});
  // Each face where Corsair's size puts it: a ray at a plain spot meets it there.
  for (const [from, dir, axis, at, what] of [[[90, -200, 0], [0, 1, 0], 'y', -43, 'the fan face'], [[0, 200, 0], [0, -1, 0], 'y', 43, 'the top'],
    [[-80, 20, 200], [0, 0, -1], 'z', 75, 'the label side'], [[-90, 10, -200], [0, 0, 1], 'z', -75, 'the SHIFT side'],
    [[-200, 0, -74], [1, 0, 0], 'x', -100, 'the back'], [[200, 40, 0], [-1, 0, 0], 'x', 100, 'the label\'s end']]) {
    near(first(from, dir).point[axis], at, .01, what);
  }
  // Only the inlet's flange, the rocker and screw heads stand off the box, none by more than 4 mm.
  const all = new T.Box3().setFromObject(built.root);
  assert.ok(all.min.x > -104 && all.max.x < 102 && all.min.y > -43.5 && all.max.y < 43.1 && all.min.z > -76.5 && all.max.z < 75.1, `${all.min.toArray()} ${all.max.toArray()}`);
  // The cross-section's chamfers, measured on both ends' outlines: the side faces stop 6.4 mm above the fan face and 5.35 mm under the top.
  let low = Infinity, high = -Infinity;
  for (const v of vertices(m => m === named('Powder-coated steel'))) if (Math.abs(v.z - 75) < 1e-3) {low = Math.min(low, v.y); high = Math.max(high, v.y);}
  near(low, -43 + 6.4, .01, 'the label side\'s foot'); near(high, 43 - 5.35, .01, 'the label side\'s top');
});
