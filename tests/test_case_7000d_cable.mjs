// The 7000D AIRFLOW's cable side panel, from outside: its edges where
// Corsair's straight-on render puts them, its folds, its two hinge tabs, the
// catches on its inner face, the vent's holes fitted to the render, the dark
// gap at the front, and that it is still its own part a view can take off.
import test from 'node:test';
import assert from 'node:assert/strict';

const assets = new URL('../ledlab/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {createCase7000D, TRIANGLE_MESHES_7000D, triangleHoleDistance} = await import(new URL('case-7000d.js', assets));

const model = createCase7000D(T);
const panel = model.panels.cable;
model.root.updateMatrixWorld(true);
const box = new T.Box3().setFromObject(panel);
const near = (a, b, tol = .05) => Math.abs(a - b) <= tol;

test('the panel is its own named part, and taking it off hides it and nothing else', () => {
  assert.equal(panel.name, 'Solid steel side panel');
  assert.ok(model.root.getObjectByName('Solid steel side panel') === panel, 'the panel is found by its name');
  let meshes = 0; panel.traverse(o => {if (o.isMesh) meshes++;});
  assert.ok(meshes >= 1 && meshes <= 5, `${meshes} meshes`);
  panel.visible = false;
  let hidden = 0; model.root.traverse(o => {if (o.isMesh) {let p = o; while (p && p.visible) p = p.parent; if (p) hidden++;}});
  panel.visible = true;
  assert.equal(hidden, meshes);
});

test('its edges sit where the render puts them, its tabs behind the back, inside the case\'s 550 mm', () => {
  // Front 243.5, bottom 20.7, top 599.5, outer face on the case's side.
  assert.ok(near(box.max.x, 243.5) && near(box.min.y, 20.7) && near(box.max.y, 599.5), `${box.min.toArray()} ${box.max.toArray()}`);
  assert.ok(near(box.min.z, -124) && box.max.z <= -116.6, `z ${box.min.z} ${box.max.z}`);
  // The hinge tabs reach 9.6 mm behind the back edge (-265), not past the knuckles' -275.
  assert.ok(near(box.min.x, -274.6) && box.min.x >= -275);
  // Something solid at each tab's height behind the back edge, nothing between them.
  const raycaster = new T.Raycaster();
  const hits = y => {raycaster.set(new T.Vector3(-270, y, -300), new T.Vector3(0, 0, 1)); return raycaster.intersectObject(panel, true).length;};
  for (const y of [540, 75]) assert.ok(hits(y) > 0, `tab at ${y}`);
  for (const y of [300, 110, 520]) assert.equal(hits(y), 0, `no tab at ${y}`);
});

test('the folds and the catches are on the inner face, the vent is open, the steel round it solid', () => {
  const raycaster = new T.Raycaster();
  const first = (x, y) => {raycaster.set(new T.Vector3(x, y, 300), new T.Vector3(0, 0, -1)); return raycaster.intersectObject(panel, true)[0];};
  // From inside: the catches stand off the inner face at y 451 and 164.5.
  for (const y of [451, 164.5]) assert.ok(first(235.5, y).point.z > -120, `catch at ${y}`);
  assert.ok(first(0, 300).point.z <= -122.9, 'plain steel in the middle');
});

test('the vent\'s holes: the lattice\'s crossing at 207.45, 560.6, the field within its filter', () => {
  // A hole's centre and a crossing, in world coordinates, with the strip's lattice.
  const spec = TRIANGLE_MESHES_7000D.side, o = [207.45, 560.6];
  const at = (x, y) => triangleHoleDistance(spec, x - o[0], y - o[1]);
  assert.ok(at(o[0], o[1]) > 0, 'steel at the crossing');
  assert.ok(at(o[0] + spec.d / 3, o[1] + spec.a / 2) < 0, 'a hole beside it');
  // The perforated planes lie within the filter behind them, x 84-223, y 51-569.
  let planes = 0;
  panel.traverse(o2 => {
    if (!o2.isMesh || !o2.material.userData.spec) return;
    planes++;
    const b = new T.Box3().setFromObject(o2);
    assert.ok(b.min.x > 84 && b.max.x < 223 && b.min.y > 51 && b.max.y < 569, `${b.min.toArray()} ${b.max.toArray()}`);
  });
  assert.equal(planes, 1);
});

test('the gap between the panel and the bezel is dark, and every number is whole', () => {
  const raycaster = new T.Raycaster();
  raycaster.set(new T.Vector3(244.5, 300, -300), new T.Vector3(0, 0, 1));
  const hit = raycaster.intersectObject(model.root, true)[0];
  assert.ok(hit && hit.object.material.color.getHex() === 0x000000, hit?.object.name);
  panel.traverse(o => {
    if (!o.isMesh) return;
    for (const name of ['position', 'normal', 'uv']) {
      const attribute = o.geometry.attributes[name];
      if (attribute) assert.ok(attribute.array.every(Number.isFinite), `${o.name} ${name}`);
    }
  });
});
