// The 7000D AIRFLOW's front and feet as laid over Corsair's renders: the front
// panel's holes (pitch, phase, the bottom row, the gap over the sails), the
// sails, the pillars' caps and the slot beside them, the lip over the panel,
// and both feet's channels, pads and combs where the renders put them.
import test from 'node:test';
import assert from 'node:assert/strict';

const assets = new URL('../ledlab/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {createCase7000D, TRIANGLE_MESHES_7000D, triangleHoleDistance} = await import(new URL('case-7000d.js', assets));

const model = createCase7000D(T);
model.root.updateMatrixWorld(true);
const meshes = [];
model.root.traverse(o => {if (o.isMesh) meshes.push(o);});
// Every triangle of the case whose centroid lies in a box, with its mesh.
function trianglesIn([x0, x1], [y0, y1], [z0, z1], only = () => true) {
  const hits = [];
  for (const mesh of meshes) {
    if (!only(mesh)) continue;
    const p = mesh.geometry.attributes.position, idx = mesh.geometry.index;
    const n = idx ? idx.count : p.count, v = i => new T.Vector3().fromBufferAttribute(p, idx ? idx.getX(i) : i).applyMatrix4(mesh.matrixWorld);
    for (let i = 0; i < n; i += 3) {
      const c = v(i).add(v(i + 1)).add(v(i + 2)).multiplyScalar(1 / 3);
      if (c.x >= x0 && c.x <= x1 && c.y >= y0 && c.y <= y1 && c.z >= z0 && c.z <= z1) hits.push(mesh);
    }
  }
  return hits;
}

test('nothing in the front or the feet is broken: no NaN anywhere, within the case\'s box', () => {
  for (const mesh of meshes) for (const name of ['position', 'normal', 'uv']) {
    const a = mesh.geometry.attributes[name];
    if (a) assert.ok(a.array.every(Number.isFinite), `${mesh.name} ${name}`);
  }
  const box = new T.Box3().setFromObject(model.root);
  assert.ok(box.min.y === 0 && box.max.x <= 275 + 1e-6, 'feet on the floor, nothing past the front');
});

test("the front panel's holes: equilateral pitch, 2.1 mm webs, holes where the render has them and steel where it has none", () => {
  const spec = TRIANGLE_MESHES_7000D.front;
  // Laid over the front render the crossings are 11.98 apart: equilateral for 10.369 between webs.
  assert.ok(Math.abs(spec.a - 2 * spec.d / Math.sqrt(3)) < .02, `a ${spec.a}`);
  assert.equal(spec.web, 2.1);
  // The panel is one mesh in the front group, its holes a texture over the field's plane.
  const panel = model.panels.front.children.find(o => /front perforation/.test(o.name));
  assert.ok(panel, 'the field');
  const box = new T.Box3().setFromObject(panel);
  // The field's plane runs along the webs' middles round its outer cells: the
  // holes reach down to y 53.5 and up to 553, out to z ±72.6.
  assert.ok(box.min.y < 52.5 && box.min.y > 49.5, `field bottom ${box.min.y}`);
  assert.ok(box.max.y > 552.5 && box.max.y < 556, `field top ${box.max.y}`);
  assert.ok(Math.abs(box.max.z - 72.6) < 1.5 && Math.abs(box.min.z + 72.6) < 1.5, `field sides ${box.min.z} ${box.max.z}`);
  // Over the sails no field: nothing of it within 9 of the middle below y 66.
  assert.equal(trianglesIn([260, 270], [40, 66], [-9, 9], m => m === panel).length, 0, 'the gap over the sails');
  // Phase: in the front render, a crossing of the webs sits on the middle at y 2.55 + n·11.98.
  const at = (z, y) => triangleHoleDistance(spec, z, y - 2.55);
  for (const n of [5, 25, 45]) assert.ok(at(0, 2.55 + n * spec.a) > 0, `steel at the crossing ${n}`);
  assert.ok(at(spec.d / 3, 2.55 + 25 * spec.a + spec.a / 2) < 0, 'a hole beside it');
});

test("the sails are their own soft grey print on the panel, 13.6 wide at the render's place", () => {
  const sails = model.panels.front.children.filter(o => o.isMesh && o.material.color && o.material.color.getHex() === 0x3a3e42);
  assert.equal(sails.length, 1);
  const box = new T.Box3().setFromObject(sails[0]);
  assert.ok(Math.abs(box.max.z - box.min.z - 13.3) < .6, `width ${box.max.z - box.min.z}`);
  assert.ok(Math.abs(box.max.z - 7.2) < .6 && Math.abs(box.min.y - 56.6) < .8 && Math.abs(box.max.y - 69.3) < .8, `${box.min.toArray()} ${box.max.toArray()}`);
  assert.ok(box.min.x > 267, 'in front of the panel');
});

test('the pillars: caps stop at z 96, a black slot beside them, the chamfer ends at z 95, the lip as wide as the panel', () => {
  const coat = meshes.filter(m => m.parent === model.root && m.material.metalness === .55 && m.material.roughness === .36);
  assert.ok(coat.length >= 1);
  const isCoat = m => coat.includes(m);
  // Nothing of the caps or pillars in front of the panel inside z ±94.9.
  assert.equal(trianglesIn([267.5, 276], [0, 601], [-94.9, 94.9], isCoat).length, 0);
  // The caps' front faces reach z 96 at both ends of each pillar.
  for (const y of [[594, 600], [22, 31]]) for (const s of [1, -1]) assert.ok(trianglesIn([274.9, 275.1], y, s > 0 ? [96, 110] : [-110, -96], isCoat).length > 0, `cap ${y} ${s}`);
  // The top cap is an L: open above the chamfer behind its front leg.
  assert.equal(trianglesIn([250, 266], [594, 600], [97, 115], isCoat).length, 0, 'the recess inside the L');
  // The black slot behind the gap and the line under the lip.
  const black = meshes.filter(m => m.material.color && m.material.color.getHex() === 0 && m.parent === model.root);
  assert.ok(trianglesIn([257, 260], [594, 600], [94.5, 96], m => black.includes(m)).length > 0, 'slot');
  assert.ok(trianglesIn([262, 265], [591, 595], [-90, 90], m => black.includes(m)).length > 0, 'line under the lip');
  // The lip: the bar's top runs forward over the panel to x 274.5, z ±94.5, its top at the bar's.
  const lip = trianglesIn([274.4, 274.6], [593.3, 599.6], [-94.6, 94.6]);
  assert.ok(trianglesIn([268, 274], [599.4, 599.6], [-90, 90]).length > 0, 'a top over the panel');
  assert.equal(trianglesIn([267, 276], [599.6, 601], [-94.6, 94.6]).length, 0, 'nothing above the bar there');
  assert.ok(lip.length > 0, 'the lip');
});

test('the feet: channels, pads and combs where the four renders put them', () => {
  const rubber = m => m.material.roughness === .95;
  // Front foot: channel to x 274.5, pad x 244.5-271.5, z 97.5-116.5, under y 2.5.
  const pads = trianglesIn([240, 275], [0, 2.6], [97, 117], rubber);
  assert.ok(pads.length > 0, 'front pad');
  const rearPads = trianglesIn([-265, -235], [0, 2.6], [-117, -97], rubber);
  assert.ok(rearPads.length > 0, 'rear pad');
  // Nothing of the feet stands past the front foot's end or behind the rear foot's.
  assert.equal(trianglesIn([274.6, 280], [0, 21], [-125, 125]).length, 0, 'front end at 274.5');
  assert.equal(trianglesIn([-270, -265.5], [0, 18], [-100, 100]).length, 0, 'rear end at -265.4');
  // The notch: open air over the channel's wall at the very front and back.
  // The side panels hang lower than the frame (the glass to 19.75) and are not the feet's.
  const fixed = m => m.parent === model.root;
  assert.equal(trianglesIn([268, 274], [18, 21], [100, 123], fixed).length, 0, 'front notch');
  assert.equal(trianglesIn([-265, -259], [18, 21], [100, 123], fixed).length, 0, 'rear notch');
  // The combs' black fins: eight a side, 2.5 thick, one at z 113.5-116, a window beside it.
  assert.ok(trianglesIn([245, 266], [12, 21], [113.6, 115.9], rubber).length > 0, 'a fin');
  assert.equal(trianglesIn([246, 265], [12, 21], [110, 113], () => true).length, 0, 'a window');
  // The outer wall and its round corner: steel at z 123.6, y 10, none at z 125.
  assert.ok(trianglesIn([244, 274], [8, 16], [122.6, 124.6]).length > 0, 'outer wall');
});
