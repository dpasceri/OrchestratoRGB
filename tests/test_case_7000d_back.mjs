// The 7000D model's back and hinges, against Corsair's rear render
// (7000D_AIRFLOW_BLACK_15) and the side renders: the parts are there, at the
// render's places, and the case keeps its box and every geometry is whole.
import test from 'node:test';
import assert from 'node:assert/strict';

const assets = new URL('../ledlab/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {createCase7000D, CASE_7000D_BODY, TRIANGLE_MESHES_7000D, triangleHoleDistance} = await import(new URL('case-7000d.js', assets));
const REAR = CASE_7000D_BODY.rear;

// Every triangle of the case's own meshes (not the panels a view takes off).
function triangles(model, filter = () => true) {
  const out = [];
  model.root.updateMatrixWorld(true);
  for (const mesh of model.root.children) {
    if (!mesh.isMesh || !filter(mesh)) continue;
    const p = mesh.geometry.attributes.position, index = mesh.geometry.index, v = new T.Vector3();
    const point = i => v.fromBufferAttribute(p, i).applyMatrix4(mesh.matrixWorld).toArray();
    const n = index ? index.count : p.count;
    for (let i = 0; i < n; i += 3) out.push([0, 1, 2].map(k => point(index ? index.getX(i + k) : i + k)));
  }
  return out;
}
// Whether any triangle has a corner inside the box [x0, x1] × [y0, y1] × [z0, z1].
const anyIn = (tris, [x0, x1], [y0, y1], [z0, z1]) => tris.some(t => t.some(([x, y, z]) => x >= x0 && x <= x1 && y >= y0 && y <= y1 && z >= z0 && z <= z1));

const model = createCase7000D(T);
const all = triangles(model);

test('the case keeps its box: 550 long with the hinges, nothing past them', () => {
  const box = new T.Box3().setFromObject(model.root);
  assert.ok(Math.abs(box.min.x + 275) < 1e-6, `rear tip ${box.min.x}`);
  assert.ok(Math.abs(box.max.z - 124) < 1e-6 && Math.abs(box.min.z + 124) < 1e-6);
});

test('every geometry is whole after the back\'s changes', () => {
  for (const t of all) for (const p of t) assert.ok(p.every(Number.isFinite));
});

test('the hinges: the case\'s knuckles only on their lower part, as the side renders show', () => {
  // Behind the back, beyond the rib (x < -273), only knuckle and hook: the
  // knuckle runs 500..529.5 and 34.5..63.3, and nothing stands between the
  // knuckle and the hook.
  const behind = all.filter(t => t.every(([x]) => x < -273.2));
  for (const sz of [-1, 1]) {
    const z = sz > 0 ? [106, 117] : [-117, -106];
    assert.ok(anyIn(behind, [-276, -273], [500, 529.5], z), 'upper knuckle');
    assert.ok(anyIn(behind, [-276, -273], [34.5, 63.3], z), 'lower knuckle');
    assert.ok(!anyIn(behind, [-276, -273.2], [532, 553], z), 'nothing in the panel tab\'s place, top');
    assert.ok(!anyIn(behind, [-276, -273.2], [66, 87], z), 'nothing in the panel tab\'s place, bottom');
  }
});

test('the vertical slots\' lip stands out to x -272.8; the rubber studs are flush', () => {
  assert.ok(anyIn(all, [-272.9, -272.7], [265.2, 269.3], [40.7, 105.9]), 'the lip');
  // Nothing proud of the back round the studs' rings.
  const proud = all.filter(t => t.some(([x]) => x < REAR - .3));
  for (const y of [462.9, 315, 177.7]) assert.ok(!anyIn(proud, [-270, REAR - .3], [y - 4, y + 4], [-97, -88]), `stud at ${y}`);
});

test('the fan grille\'s holes lie in the render\'s plus-shaped field, not outside it', () => {
  // The perforation's own planes on the back face: their corners stay within
  // the field (top band 35.75 half wide to 67.2 up, middle band 64.8 to 40.5).
  const mesh = model.root.children.find(m => m.isMesh && m.material.userData.spec === TRIANGLE_MESHES_7000D.rear);
  assert.ok(mesh, 'the rear perforation');
  const fan = triangles(model, m => m === mesh).flat().filter(([x, y]) => x < REAR + 2 && y > 330 && y < 500);
  assert.ok(fan.length > 0);
  for (const [, y, z] of fan) {
    const u = Math.abs(z - 40.8), v = Math.abs(y - 420.3);
    // Half a millimetre for the inside corners' fillets.
    assert.ok((u <= 36.25 && v <= 67.3) || (u <= 64.9 && v <= 41), `(${z.toFixed(2)}, ${y.toFixed(2)}) outside the field`);
    assert.ok(!(u > 37 && v > 42), 'the old field\'s corners are gone');
  }
});

test('the rear and slot patterns are the fitted ones; a hole on every cover\'s two rows', () => {
  assert.equal(TRIANGLE_MESHES_7000D.rear.web, 1.3);
  const slot = TRIANGLE_MESHES_7000D.slot;
  assert.ok(Math.abs(slot.a - 2 * slot.d / Math.sqrt(3)) < .01, 'equilateral');
  // A web on the cover's middle line, a hole a quarter pitch above and below it.
  assert.ok(triangleHoleDistance(slot, 0, 0) > 0, 'steel on the web');
  for (const U of [slot.d / 2, -slot.d / 2]) {
    let open = false;
    for (let V = 0; V < slot.a; V += .1) if (triangleHoleDistance(slot, U, V) < 0) open = true;
    assert.ok(open, `a hole in the row at ${U}`);
  }
});

test('the rear steel stops at 593.7 between the top\'s channels, and at 115.8 each side', () => {
  const face = all.filter(t => t.every(([x]) => Math.abs(x - REAR) < .01));
  assert.ok(!anyIn(face, [REAR - .01, REAR + .01], [593.9, 600], [-94, 94]), 'no steel above 593.7 in the middle');
  assert.ok(anyIn(face, [REAR - .01, REAR + .01], [599, 600], [95, 116]), 'full height at the sides');
  assert.ok(!anyIn(face, [REAR - .01, REAR + .01], [100, 500], [116, 124]), 'no steel past 115.8');
});
