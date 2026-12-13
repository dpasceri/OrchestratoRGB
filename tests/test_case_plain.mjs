// The plain case (case-plain.js), built headless with the bundled three.js: the box a PC
// stands in when nobody has drawn its case. These pin that it carries no name, mark or
// print, and that every one of its places for a fan is inside it on its own side with
// nothing of the case in a fan's way. No browser, network or household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const assets = new URL('../orchestratorgb/page/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {createCasePlain, CASE_PLAIN_BODY, CASE_PLAIN_DIMENSIONS, CASE_PLAIN_MOUNTS, CASE_PLAIN_COOLER, GLASS_PLAIN, TRAY_PLAIN, VENT_PLAIN,
  PLAIN_STEP, PLAIN_INSET} = await import(new URL('case-plain.js', assets));
const {CASE_7000D_DIMENSIONS} = await import(new URL('case-7000d.js', assets));

const model = createCasePlain(T);
model.root.updateMatrixWorld(true);
const meshes = [];
model.root.traverse(object => {if (object.isMesh) meshes.push(object);});
const byName = name => meshes.find(mesh => mesh.name === `Plain case · ${name}`);
const boxOf = object => new T.Box3().setFromObject(object);
// The space a fan of `size` takes in a place: its middle, 25 thick along the way out.
function fanBox(at, facing, size) {
  const half = facing.map(n => n ? 12.5 : size / 2);
  return new T.Box3(new T.Vector3(...at.map((n, k) => n - half[k])), new T.Vector3(...at.map((n, k) => n + half[k])));
}
// Every triangle of a mesh, as the box it lies in.
function* triangles(mesh) {
  const p = mesh.geometry.attributes.position;
  for (let i = 0; i < p.count; i += 3) {
    yield new T.Box3().setFromPoints([0, 1, 2].map(k => new T.Vector3().fromBufferAttribute(p, i + k).applyMatrix4(mesh.matrixWorld)));
  }
}
const overlap = (a, b, by = .01) => [0, 1, 2].every(k => a.min.getComponent(k) < b.max.getComponent(k) - by && b.min.getComponent(k) < a.max.getComponent(k) - by);

test('it is five parts, each one mesh, and carries no name, mark or print', () => {
  assert.deepEqual(meshes.map(mesh => mesh.name).sort(), ['Clear glass', 'Far side and tray', 'Feet', 'Frame', 'Holed steel'].map(name => `Plain case · ${name}`).sort());
  assert.deepEqual(model.markings, []);
  assert.equal(model.root.name, 'A plain case');
  // No maker's word anywhere in what it says of itself, and no texture but the holes'.
  const words = [model.root.name, model.root.userData.accuracy, ...meshes.map(mesh => mesh.name)].join(' ');
  assert.doesNotMatch(words, /corsair|7000|5000|lian|fractal|nzxt|logo/i);
  for (const mesh of meshes) assert.equal(mesh.material.map ?? null, null, `${mesh.name} has no picture on it`);
  const source = readFileSync(new URL('case-plain.js', assets), 'utf8');
  assert.doesNotMatch(source, /marking\(|CanvasTexture|fillText|document|fetch\(|localStorage/);      // pure geometry: no print, no page, no network
  // Smooth satin black steel, never textured (docs/VIEWER.md, "How the 3D page looks").
  const steel = byName('Frame').material;
  assert.ok(steel.color.getHex() <= 0x202428 && steel.roughness < .5 && !steel.normalMap && !steel.bumpMap, 'the frame is smooth dark steel');
});

test('every place for a fan is inside the box, 20 mm in from its own side, on one 120 mm step, with nothing of the case in its way', () => {
  const {rear, front, bottom, top, half} = CASE_PLAIN_BODY;
  const faces = {'1,0,0': front, '-1,0,0': rear, '0,1,0': top, '0,-1,0': bottom, '0,0,1': half, '0,0,-1': -half};
  assert.deepEqual(Object.keys(CASE_PLAIN_MOUNTS), ['front', 'top', 'rear', 'bottom', 'glass', 'tray']);
  assert.deepEqual(Object.values(CASE_PLAIN_MOUNTS).map(mount => mount.fans.length), [4, 4, 2, 4, 4, 4]);
  assert.equal(new Set(Object.values(CASE_PLAIN_MOUNTS).map(mount => String(mount.facing))).size, 6, 'a row on every side of the box');
  assert.deepEqual([PLAIN_STEP, PLAIN_INSET], [120, 20]);
  const solid = ['Frame', 'Far side and tray', 'Feet', 'Holed steel', 'Clear glass'].map(byName), all = [];
  for (const [row, {facing, fans}] of Object.entries(CASE_PLAIN_MOUNTS)) {
    const axis = facing.findIndex(n => n);
    fans.forEach((at, i) => {
      assert.equal(at[axis] + PLAIN_INSET * facing[axis], faces[String(facing)], `${row}-${i + 1} is 20 mm in from the outside of its side`);
      if (i) assert.equal(Math.hypot(...at.map((n, k) => n - fans[i - 1][k])), PLAIN_STEP, `${row}-${i + 1} is one step from ${row}-${i}`);
      // A 120 there, and a 140 (a fan is drawn at the size its owner says): no steel, glass or foot in either's space.
      for (const size of [120, 140]) {
        const fan = fanBox(at, facing, size);
        for (const mesh of solid) for (const piece of triangles(mesh)) assert.ok(!overlap(fan, piece), `${mesh.name} stands in the way of a ${size} in ${row}-${i + 1}`);
      }
      all.push([`${row}-${i + 1}`, fanBox(at, facing, 120)]);
    });
  }
  // No two fans against the case take the same space.
  all.forEach(([name, fan], i) => all.slice(i + 1).forEach(([other, theirs]) => assert.ok(!overlap(fan, theirs), `${name} and ${other} take the same space`)));
  // The cooler's head and its cap on it, inside the box, in front of the tray's plate, looking at the glass.
  assert.deepEqual([...CASE_PLAIN_COOLER.facing], [0, 0, 1]);
  assert.deepEqual(CASE_PLAIN_COOLER.cpu.slice(0, 2), CASE_PLAIN_COOLER['cpu-cap'].slice(0, 2));
  assert.ok(TRAY_PLAIN.face < CASE_PLAIN_COOLER.cpu[2] && CASE_PLAIN_COOLER.cpu[2] < CASE_PLAIN_COOLER['cpu-cap'][2] && CASE_PLAIN_COOLER['cpu-cap'][2] < half);
  assert.ok(TRAY_PLAIN.x[0] < CASE_PLAIN_COOLER.cpu[0] && CASE_PLAIN_COOLER.cpu[0] < TRAY_PLAIN.x[1], 'the head stands over the tray\'s plate');
});
