// The MSI MAG B550 TOMAHAWK MAX WIFI's model, built headless with the bundled three.js: its
// PCB is ATX's 12 × 9.6 in, 1.6 mm thick, in the board's own frame. No browser, network or
// household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import {counted} from './build_work.mjs';
import {readFileSync} from 'node:fs';

const assets = new URL('../orchestratorgb/page/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const board = await import(new URL('case-board-b550tomahawk.js', assets));
const {createB550Tomahawk, b550Point, B550_DIMENSIONS: SIZE, B550_HOLES: HOLES, B550_HOLE_DIAMETER, B550_IO_SHIELD: SHIELD,
  B550_SOCKET, B550_DIMM_SLOTS, B550_DIMM_RUN, B550_PCIE_SLOTS, B550_INFO, B550_RETENTION, B550_IO_COVER} = board;

const {value: built, work, ms} = counted(T, () => createB550Tomahawk(T));
built.root.updateMatrixWorld(true);
const meshes = [];
built.root.traverse(o => {if (o.isMesh) meshes.push(o);});
const vertices = function* (list = meshes) {
  const v = new T.Vector3();
  for (const mesh of list) {
    const p = mesh.geometry.attributes.position;
    for (let i = 0; i < p.count; i++) yield v.fromBufferAttribute(p, i).applyMatrix4(mesh.matrixWorld);
  }
};
// Every triangle of the named meshes as three [u, v, h] points (the board alone: u = x, v = -y, h = z).
const triangles = names => {
  const out = [];
  for (const mesh of meshes.filter(m => names.includes(m.material.name))) {
    const p = mesh.geometry.attributes.position;
    for (let i = 0; i < p.count; i += 3) out.push([0, 1, 2].map(k => [p.getX(i + k), -p.getY(i + k), p.getZ(i + k)]));
  }
  return out;
};
const inTriangle = ([u, v], t) => {
  const s = (a, b) => (b[0] - a[0]) * (v - a[1]) - (b[1] - a[1]) * (u - a[0]);
  const d1 = s(t[0], t[1]), d2 = s(t[1], t[2]), d3 = s(t[2], t[0]);
  return !((d1 < 0 || d2 < 0 || d3 < 0) && (d1 > 0 || d2 > 0 || d3 > 0));
};
// The highest flat face over a point, of the named meshes.
const topAt = (names, u, v) => {
  let top = -Infinity;
  for (const t of triangles(names)) {
    if (Math.abs(t[0][2] - t[1][2]) > 1e-3 || Math.abs(t[0][2] - t[2][2]) > 1e-3) continue;
    if (inTriangle([u, v], t)) top = Math.max(top, t[0][2]);
  }
  return top;
};
// The highest surface over a point, flat or sloping, of the named meshes.
const heightAt = (names, u, v) => {
  let top = -Infinity;
  for (const t of triangles(names)) {
    const [a, b, c] = t, d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1]);
    if (Math.abs(d) < 1e-9) continue;
    const l1 = ((b[1] - c[1]) * (u - c[0]) + (c[0] - b[0]) * (v - c[1])) / d, l2 = ((c[1] - a[1]) * (u - c[0]) + (a[0] - c[0]) * (v - c[1])) / d, l3 = 1 - l1 - l2;
    if (l1 >= -1e-6 && l2 >= -1e-6 && l3 >= -1e-6) top = Math.max(top, l1 * a[2] + l2 * b[2] + l3 * c[2]);
  }
  return top;
};
const pcb = meshes.find(m => m.material.name === 'PCB');
const inch = 25.4;

test("the PCB is ATX's 12 × 9.6 in, 1.6 mm thick, in the board's own frame", () => {
  assert.ok(Math.abs(SIZE.height - 12 * inch) < 1e-9 && Math.abs(SIZE.depth - 9.6 * inch) < 1e-9, `${SIZE.height} × ${SIZE.depth}`);
  // Alone, x = u (rear edge at 0, front edge at +243.84), y = -v (top edge at 0), z = h (component face at 0).
  const box = new T.Box3();
  for (const v of vertices([pcb])) box.expandByPoint(v);
  assert.ok(Math.abs(box.min.x) < 1e-3 && Math.abs(box.max.x - SIZE.depth) < 1e-3, `u ${box.min.x} to ${box.max.x}`);
  assert.ok(Math.abs(box.max.y) < 1e-3 && Math.abs(box.min.y + SIZE.height) < 1e-3, `v ${-box.max.y} to ${-box.min.y}`);
  assert.ok(Math.abs(box.max.z) < 1e-3 && Math.abs(box.min.z + SIZE.pcb) < 1e-3, `h ${box.min.z} to ${box.max.z}`);
  // Nothing but the shield and what stands out through it reaches behind the rear edge.
  const all = new T.Box3().setFromObject(built.root);
  assert.ok(all.min.x >= SHIELD.face - 10, `rearmost ${all.min.x}`);
  assert.ok(all.max.x <= SIZE.depth + 1e-3 && all.min.y >= -SIZE.height - 1e-3, 'within the front and bottom edges');
  // The tallest part is the I/O cover, its top 42 mm up (MSI's renders, triangulated).
  assert.ok(all.max.z > 41.9 && all.max.z < 42.5, `tallest ${all.max.z}`);
});
