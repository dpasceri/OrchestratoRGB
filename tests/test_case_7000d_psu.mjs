// The 7000D with the HX1200i SHIFT in its bay, built headless with
// the bundled three.js: where the supply stands (its holes on the rear
// plate's, its back on the plate on its fan cover's screws), that it fits
// (the shroud, the floor, the rear plate's opening, the drive cage's wall,
// the room beside its sockets) with nothing of it inside the plate, what the
// shroud's window and the rear opening show of it, and that it can be left
// out.
import test from 'node:test';
import assert from 'node:assert/strict';

const assets = new URL('../ledlab/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {createCase7000D, PSU_BAY_7000D, PSU_SEAT_7000D, SLOT_PLANE_7000D, CASE_7000D_BODY} = await import(new URL('case-7000d.js', assets));
const {HX1200I_SHIFT_DIMENSIONS: SIZE, HX1200I_SHIFT_HOLES: HOLES, HX1200I_SHIFT_TAB: TAB} = await import(new URL('case-psu-hx1200i.js', assets));
// The rear plate round the opening (case-7000d.js): pressed in 1.5 mm, 0.8 thick; its four oblong holes, 7.3 by 4 mm.
const PLATE_INNER = CASE_7000D_BODY.rear + 1.5 + .8, OBLONGS = [[-69.1, 109.4], [69.1, 109.4], [-69.1, 34.9], [69.1, 34.9]];
// The opening's outline: 143.2 mm across from y 37.2 to 104.2, its middle 123.6 mm from 33.2 to 108.4.
const inOpening = (y, z) => (Math.abs(z) <= 61.8 && y >= 33.2 && y <= 108.4) || (Math.abs(z) <= 71.6 && y >= 37.2 && y <= 104.2);

const model = createCase7000D(T);
model.root.updateMatrixWorld(true);
const {supply} = model;
const meshesOf = (root, skip = []) => {
  const out = [];
  root.traverse(o => {if (!o.isMesh) return; for (let p = o; p; p = p.parent) if (skip.includes(p)) return; out.push(o);});
  return out;
};
const inSupply = o => {for (let p = o; p; p = p.parent) if (p === supply.root) return true; return false;};
const ray = new T.Raycaster();
const first = (meshes, from, dir) => {ray.set(new T.Vector3(...from), new T.Vector3(...dir).normalize()); return ray.intersectObjects(meshes, false)[0];};
const stats = root => {
  let draws = 0, triangles = 0;
  root.traverse(o => {if (o.isMesh) {draws++; triangles += (o.geometry.index ? o.geometry.index.count : o.geometry.attributes.position.count) / 3;}});
  return {draws, triangles};
};

test('the supply is in by default, moved into the bay without turning: fan down, sockets toward the cable side', () => {
  assert.ok(supply?.root?.isObject3D && supply.root.parent === model.root, 'in the case');
  assert.equal(supply.root.name, 'Corsair HX1200i SHIFT');
  assert.deepEqual(supply.root.position.toArray(), [...PSU_SEAT_7000D]);
  assert.deepEqual(supply.root.quaternion.toArray(), [0, 0, 0, 1]);
  // Its back on the pressed plate's inner face by the height of its fan
  // cover's screws; up and across, the middle of the plate's four holes.
  const [x, y, z] = PSU_SEAT_7000D;
  assert.ok(Math.abs(x - SIZE.length / 2 - (PLATE_INNER + TAB.screws)) < 1e-9, `back at ${x - SIZE.length / 2}`);
  assert.ok(Math.abs(y - (34.9 + 109.4) / 2) < 1e-9, `up ${y}`); assert.equal(z, 0);
  // The SHIFT sockets face -Z, the cable side; the AC inlet faces the back.
  for (const s of supply.sockets) assert.deepEqual(s.outward, [0, 0, -1]);
  assert.deepEqual(supply.ports.find(p => p.name === 'AC inlet').outward, [-1, 0, 0]);
  // Its words are printed with the case's.
  for (const m of supply.markings) assert.ok(model.markings.includes(m));
});

test('it fits: inside the bay, under the shroud, off the floor, short of the drive cage\'s wall', () => {
  const [sx, sy, sz] = PSU_SEAT_7000D, back = sx - SIZE.length / 2;
  const steel = new T.Box3(new T.Vector3(back, sy - SIZE.height / 2, sz - SIZE.width / 2), new T.Vector3(sx + SIZE.length / 2, sy + SIZE.height / 2, sz + SIZE.width / 2));
  const {min, max} = PSU_BAY_7000D;
  // The drive cage's wall stands at the bay's end, 225 mm in: 21.9 mm in front of the supply.
  assert.ok(steel.min.x >= min[0] && steel.max.x <= max[0] - 20, `along ${steel.min.x} to ${steel.max.x}`);
  // Up, the plate's holes set it: its bottom over the bay's floor, its top
  // 1.65 mm over the bay's (ATX's height centred on the opening, an estimate).
  assert.ok(steel.min.y >= min[1] && steel.max.y <= max[1] + 1.7, `up ${steel.min.y} to ${steel.max.y}`);
  assert.ok(steel.min.z >= min[2] && steel.max.z <= max[2], `across ${steel.min.z} to ${steel.max.z}`);
  // What stands out of its back above the fan cover's tab (the inlet, the rocker,
  // their screws) passes through the rear opening (z ±71.6, y 33.2 to 108.4).
  const v = new T.Vector3();
  for (const mesh of meshesOf(supply.root)) {
    const p = mesh.geometry.attributes.position;
    for (let i = 0; i < p.count; i++) {
      v.fromBufferAttribute(p, i).applyMatrix4(mesh.matrixWorld);
      if (v.x > back - .05 || v.y < sy - 43 + 10.8) continue;
      assert.ok(Math.abs(v.z) <= 71.6 && v.y >= 33.2 && v.y <= 108.4, `${mesh.name} at ${v.toArray().map(n => n.toFixed(1))} meets the rear plate`);
    }
  }
  // The shroud's top is 149.1 high and its face at z 99.5: the supply is under and behind it.
  assert.ok(steel.max.y < 149.1 - 30 && steel.max.z < 99.5 - 20);
  // The floor's steel is under it, with room for the fan's air.
  assert.ok(steel.min.y - CASE_7000D_BODY.bottom > 5, `${steel.min.y - CASE_7000D_BODY.bottom} mm over the case's underside`);
  // Nothing of the case is inside the supply's box: rays through it from every side
  // meet the supply's own steel before any of the case's parts.
  const meshes = meshesOf(model.root, [model.panels.glass, model.panels.cable, model.panels.front, model.panels.top, model.panels.door]);
  for (const [from, dir] of [[[sx, sy, 300], [0, 0, -1]], [[sx, 300, sz], [0, -1, 0]], [[sx, sy - 10, -300], [0, 0, 1]], [[300, sy, sz], [-1, 0, 0]]]) {
    const hits = (ray.set(new T.Vector3(...from), new T.Vector3(...dir).normalize()), ray.intersectObjects(meshes, false));
    const firstSupply = hits.findIndex(h => inSupply(h.object));
    assert.ok(firstSupply >= 0, `a ray from ${from} meets the supply`);
    const inside = hits.filter(h => !inSupply(h.object) && Math.abs(h.point.x - sx) < 99.9 && Math.abs(h.point.y - sy) < 42.9 && Math.abs(h.point.z - sz) < 74.9);
    assert.equal(inside.length, 0, `case parts inside the supply: ${inside.map(h => h.object.name)}`);
  }
});

test("its corner holes line up with the rear plate's four oblong holes, as a 3.5 mm screw through both needs", () => {
  for (const [hz, hy] of HOLES.slice(0, 4)) {
    const z = PSU_SEAT_7000D[2] + hz, y = PSU_SEAT_7000D[1] + hy;
    const hole = OBLONGS.find(([oz, oy]) => Math.abs(z - oz) <= 3.65 - 1.75 && Math.abs(y - oy) <= 2 - 1.75 + 1e-9);
    assert.ok(hole, `the supply's hole at z ${z}, y ${y} is not over an oblong hole`);
  }
});

test('nothing of it is inside the rear plate: behind its inner face only what passes through the opening; the fan cover\'s screws touch it', () => {
  const v = new T.Vector3();
  let behind = 0, nearest = Infinity;
  for (const mesh of meshesOf(supply.root)) {
    const p = mesh.geometry.attributes.position;
    for (let i = 0; i < p.count; i++) {
      v.fromBufferAttribute(p, i).applyMatrix4(mesh.matrixWorld);
      if (!inOpening(v.y, v.z)) nearest = Math.min(nearest, v.x - PLATE_INNER);
      if (v.x < PLATE_INNER - 1e-3) {behind++; assert.ok(inOpening(v.y, v.z), `${mesh.name} at ${v.toArray().map(n => n.toFixed(1))} is inside the plate`);}
    }
  }
  assert.ok(behind > 0, 'the inlet and the rocker stand into the opening');
  assert.ok(Math.abs(nearest) < 1e-3, `the nearest part beside the opening is ${nearest} mm off the plate`);
});

test('the SHIFT sockets have more than the 30 mm Corsair asks for to the steel on the cable side', () => {
  const meshes = meshesOf(model.root).filter(o => !inSupply(o));
  for (const s of supply.sockets) {
    const p = new T.Vector3(...s.position).add(supply.root.position);
    const hit = first(meshes, p.toArray(), [0, 0, -1]);
    assert.ok(hit, `${s.name}: something beside it`);
    assert.ok(p.z - hit.point.z > 30, `${s.name}: ${p.z - hit.point.z} mm to ${hit.object.name}`);
  }
});

test('the shroud\'s window shows the printed side; the rear opening shows the inlet and the switch', () => {
  // From the glass side, with the glass off: through the window's acrylic, the supply's side with HX1200i on it.
  const meshes = meshesOf(model.root, [model.panels.glass]);
  const window = first(meshes, [-150, 70, 300], [0, 0, -1]);
  assert.equal(window.object.name, 'Case · PSU window');
  const behind = (ray.set(new T.Vector3(-150, 70, 300), new T.Vector3(0, 0, -1)), ray.intersectObjects(meshes, false)).find(h => h.object !== window.object);
  assert.ok(inSupply(behind.object) && Math.abs(behind.point.z - 75) < .1, `behind the window: ${behind.object.name} at z ${behind.point.z}`);
  // From behind: the inlet's flange and the rocker in the rear opening.
  const all = meshesOf(model.root);
  for (const [z, y, what] of [[47, PSU_SEAT_7000D[1] + 12, 'inlet'], [23, PSU_SEAT_7000D[1] - 5, 'rocker']]) {
    const hit = first(all, [-400, y, z], [1, 0, 0]);
    assert.ok(hit && inSupply(hit.object), `the ${what} seen from behind: ${hit?.object.name}`);
  }
});

test('supply: false leaves it out and changes nothing else', () => {
  const bare = createCase7000D(T, {supply: false}), a = stats(model.root), b = stats(bare.root);
  assert.equal(bare.supply, null);
  assert.equal(a.draws - b.draws, stats(supply.root).draws);
  assert.equal(model.markings.length - bare.markings.length, supply.markings.length);
  assert.deepEqual(new T.Box3().setFromObject(bare.root).getSize(new T.Vector3()).toArray(), new T.Box3().setFromObject(model.root).getSize(new T.Vector3()).toArray());
});
