// The 7000D AIRFLOW's top, against Corsair's straight-on renders of the top
// panel (CC-8900553) and the I/O panel (CC-8900545): the sockets in their
// order where the I/O panel puts them, the top panel's length and holes, the
// channels along its long edges, the release tab; no broken numbers.
import test from 'node:test';
import assert from 'node:assert/strict';

const assets = new URL('../ledlab/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {createCase7000D, FRONT_IO_7000D, TRIANGLE_MESHES_7000D, triangleHoleDistance} = await import(new URL('case-7000d.js', assets));

const model = createCase7000D(T);
model.root.updateMatrixWorld(true);
const meshes = [];
model.root.traverse(o => {if (o.isMesh) meshes.push(o);});
// Every triangle of a mesh whose three corners pass `keep`, in world space.
function triangles(mesh, keep = () => true) {
  const p = mesh.geometry.attributes.position, index = mesh.geometry.index, out = [];
  const n = index ? index.count : p.count, v = () => new T.Vector3();
  for (let i = 0; i < n; i += 3) {
    const corners = [0, 1, 2].map(k => v().fromBufferAttribute(p, index ? index.getX(i + k) : i + k).applyMatrix4(mesh.matrixWorld));
    if (corners.every(keep)) out.push(corners);
  }
  return out;
}
// The material's colour of whatever faces up highest at (x, z) within `reach` mm of the top.
function topAt(x, z, reach = 3) {
  const ray = new T.Raycaster(new T.Vector3(x, 700, z), new T.Vector3(0, -1, 0), 0, 100 + reach);
  const hit = ray.intersectObjects(meshes.filter(m => m.material.visible !== false && !m.material.transparent), false)[0];
  return hit ? {y: hit.point.y, color: hit.object.material.color.getHex(), name: hit.object.name} : null;
}

test('the sockets run power, four USB-A, USB-C, the headset jack, reset from the glass side, where the I/O panel puts them', () => {
  // The I/O panel's render, 6.766 px/mm: the centres across the bar, and
  // 15.5 mm in front of its seam with the top panel at 238.
  const part = {'front-power': 53.8, 'front-usb-a-1': 34.4, 'front-usb-a-2': 18.3, 'front-usb-a-3': 2.3, 'front-usb-a-4': -13.5, 'front-usb-c': -28.2, 'front-audio': -42.2, 'front-reset': -57.6};
  for (const port of FRONT_IO_7000D) {
    assert.ok(Math.abs(port.z - part[port.id]) <= .6, `${port.id} at ${port.z}`);
    assert.ok(Math.abs(port.position[0] - 253.5) <= .5, `${port.id} at x ${port.position[0]}`);
  }
  // Seen from above, each opening is drawn where its socket is: the USB
  // openings black with a yellow tongue, the keys black, nothing mirrored.
  for (const port of FRONT_IO_7000D) {
    const [x, , z] = port.position;
    const hit = topAt(x, port.kind === 'usb-a' ? z - 1.8 : z, 1);
    assert.ok(hit && hit.y > 599.4, `${port.id}: something on top`);
    if (port.kind === 'usb-a') {
      assert.equal(hit.color, 0x000000, `${port.id}: the opening is black`);
      assert.equal(topAt(x, z + .4).color, 0xc6b02c, `${port.id}: its tongue is yellow`);
    }
  }
  // The third USB-A is at z 2.8: black there, bare steel at its mirror image's place.
  assert.equal(topAt(253.3, 2.8 - 1.8).color, 0x000000, 'the third USB opening');
  assert.notEqual(topAt(253.3, -2.8 - 1.8).color, 0x000000, 'nothing at its mirror image');
});

test('the top panel: 497.9 mm from the I/O seam back, its holes 14 whole bands with the pitch along it the render gives', () => {
  const top = model.panels.top, box = new T.Box3().setFromObject(top);
  assert.ok(Math.abs(box.max.x - 238) < .01 && Math.abs(box.min.x - (238 - 497.9)) < .01, `${box.min.x} to ${box.max.x}`);
  assert.ok(Math.abs(box.max.z - 95.1) < .01, 'the release tab reaches 1 mm past the glass-side edge');
  assert.equal(TRIANGLE_MESHES_7000D.top.a, 11.907);
  // The perforated planes' outline: holes from 24.6 mm in at the back to
  // 24.8 mm in at the front, to |z| 72.6 (the outermost webs).
  const holes = meshes.find(m => m.name === 'Top airflow panel · top perforation');
  assert.ok(holes, 'the perforation is its own part');
  const hb = new T.Box3().setFromObject(holes);
  assert.ok(Math.abs(hb.max.z - 72.58) < .2 && Math.abs(hb.min.z + 72.58) < .2, `across ${hb.min.z} ${hb.max.z}`);
  // The field's outline runs along the webs' middles, so the holes stop a
  // little inside it: 2.4 mm at the ends.
  assert.ok(Math.abs(hb.max.x - (213.17 + 2.38)) < .5 && Math.abs(hb.min.x - (-235.28 - 2.38)) < 1, `along ${hb.min.x} ${hb.max.x}`);
  // A crossing on the middle web at 197.53, as in the render: steel there,
  // holes at the cells beside it.
  const spec = TRIANGLE_MESHES_7000D.top, origin = 197.53 - 18 * spec.a;
  const at = (x, z) => triangleHoleDistance(spec, -z, x - origin);
  assert.ok(at(197.53, 0) > 0 && at(197.53 + 11.907, 0) > 0, 'steel at the crossings');
  assert.ok(at(197.53 + spec.a / 2, -spec.d / 3) < 0, 'a hole between them');
});

test('a sunk channel along each long edge, its floor rising outward, a wall at full height at the back', () => {
  for (const sz of [-1, 1]) {
    for (const x of [-200, 0, 200]) {
      const inner = topAt(x, sz * 97, 30), outer = topAt(x, sz * 113, 30);
      assert.ok(inner && inner.y > 583 && inner.y < 587, `inner floor ${sz} at ${x}: ${inner?.y}`);
      assert.ok(outer && outer.y > 590 && outer.y < 594, `outer floor ${sz} at ${x}: ${outer?.y}`);
    }
    const wall = topAt(-264, sz * 105, 30);
    assert.ok(wall && wall.y > 599, `the back wall ${sz}: ${wall?.y}`);
  }
});

test('nothing in the top is broken, and the top costs what it may', () => {
  let draws = 0, count = 0;
  for (const m of meshes) {
    for (const name of ['position', 'normal', 'uv']) {
      const a = m.geometry.attributes[name];
      if (a) assert.ok(a.array.every(Number.isFinite), `${m.name} ${name}`);
    }
    draws++; count += (m.geometry.index ? m.geometry.index.count : m.geometry.attributes.position.count) / 3;
  }
  assert.ok(draws <= 40 && count <= 110000, `${draws} draws, ${count} triangles`);
  assert.ok(model.markings.some(m => m.label === 'CORSAIR'), 'the release tab\'s print');
  assert.ok(new T.Box3().setFromObject(model.root).max.y <= 600.05, 'nothing stands above the side panels\' edges');
});
