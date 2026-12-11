// The Corsair 7000D AIRFLOW's model, built headless with the bundled three.js: its fan and
// radiator places against Corsair's table.
import test from 'node:test';
import assert from 'node:assert/strict';
import { counted } from './build_work.mjs';

const assets = new URL('../orchestratorgb/page/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const model7000 = await import(new URL('case-7000d.js', assets));
const {createCase7000D, CASE_7000D_DIMENSIONS, CASE_7000D_BODY, CASE_7000D_MOUNTS, SLOT_COVERS_7000D, SLOT_PLANE_7000D, VERTICAL_SLOTS_7000D,
  IO_WINDOW_7000D, REAR_FAN_7000D, ATX_DATUM_7000D, STANDOFFS_7000D, PSU_BAY_7000D, FRONT_IO_7000D, TRIANGLE_MESHES_7000D, triangleHoleDistance, case7000DSeeThrough} = model7000;

const stats = root => {
  let draws = 0, triangles = 0;
  root.traverse(o => {
    if (!o.isMesh || o.material.visible === false) return;
    draws++; triangles += (o.geometry.index ? o.geometry.index.count : o.geometry.attributes.position.count) / 3;
  });
  return {draws, triangles};
};
const inBody = ([x, y, z]) => x > CASE_7000D_BODY.rear && x < CASE_7000D_BODY.front && y > CASE_7000D_BODY.bottom && y < CASE_7000D_BODY.top && Math.abs(z) < CASE_7000D_BODY.half;

test("the fan and radiator places are Corsair's table", () => {
  // Quick start guide 49-002326: front 4x 120 / 3x 140, top 3x 120 / 3x 140,
  // rear 120 / 140, motherboard tray 4x 120; radiators front 480 / 420, top
  // 420 / 360, rear 140 / 120, tray 480 / 420. Up to 12 120s or 7 140s.
  const count = (place, size) => (CASE_7000D_MOUNTS[place].fans[size] ?? []).length;
  assert.deepEqual(Object.keys(CASE_7000D_MOUNTS), ['front', 'top', 'rear', 'tray']);
  assert.deepEqual(['front', 'top', 'rear', 'tray'].map(p => [count(p, 120), count(p, 140)]), [[4, 3], [3, 3], [1, 1], [4, 0]]);
  assert.deepEqual(['front', 'top', 'rear', 'tray'].map(p => CASE_7000D_MOUNTS[p].radiators), [[480, 420], [420, 360], [140, 120], [480, 420]]);
  assert.equal(['front', 'top', 'rear', 'tray'].reduce((n, p) => n + count(p, 120), 0), 12);
  assert.equal(['front', 'top', 'rear', 'tray'].reduce((n, p) => n + count(p, 140), 0), 7);
  for (const [place, mount] of Object.entries(CASE_7000D_MOUNTS)) {
    assert.equal(Math.hypot(...mount.facing), 1, `${place} faces a direction`);
    for (const [size, centres] of Object.entries(mount.fans)) {
      for (const c of centres) assert.ok(inBody(c), `${place} ${size} at ${c}`);
      // A row of fans sits one fan apart along the tray, side by side, not overlapping.
      for (let i = 1; i < centres.length; i++) assert.ok(Math.abs(Math.hypot(...centres[i].map((v, k) => v - centres[i - 1][k])) - Number(size)) < 1e-9);
    }
  }
  // The rear fan sits on the rear grille's centre; the grille is open there and steel is not.
  const [rz, ry] = REAR_FAN_7000D, rear = CASE_7000D_MOUNTS.rear.fans[140][0];
  assert.deepEqual([rear[2], rear[1]], [rz, ry]);
  assert.equal(case7000DSeeThrough(new T.Vector3(-1500, ry, rz), new T.Vector3(rear[0], ry, rz)), true);
  assert.equal(case7000DSeeThrough(new T.Vector3(-1500, 60, -110), new T.Vector3(0, 60, -110)), false);
});
