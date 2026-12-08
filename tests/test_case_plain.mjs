// The plain case (case-plain.js), built headless with the bundled three.js: the
// box a PC stands in when nobody has drawn its case. These pin its size, that
// every one of its places for a fan is inside it on its own side with nothing
// of the case in a fan's way, its clear pane over the whole glass side, the
// holed steel where air goes, and that it carries no name, mark or print.
// No browser, network or household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const assets = new URL('../ledlab/', import.meta.url);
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

test('it is a box as big as a big tower: the 7000D\'s size, on four feet, the middle of its floor at the origin', () => {
  assert.deepEqual({...CASE_PLAIN_DIMENSIONS}, {length: 550, width: 248, height: 600});
  assert.deepEqual({...CASE_PLAIN_DIMENSIONS}, {...CASE_7000D_DIMENSIONS});          // so it stands in the 7000D's spot and its tabs frame it
  const box = boxOf(model.root), {rear, front, bottom, top, half} = CASE_PLAIN_BODY;
  assert.deepEqual([box.min.toArray(), box.max.toArray()], [[rear, 0, -half], [front, top, half]]);
  assert.deepEqual([front - rear, top, 2 * half], [CASE_PLAIN_DIMENSIONS.length, CASE_PLAIN_DIMENSIONS.height, CASE_PLAIN_DIMENSIONS.width]);
  assert.equal(front, -rear);
  // The feet reach the floor; the body starts above them.
  const feet = boxOf(byName('Feet'));
  assert.deepEqual([feet.min.y, feet.max.y], [0, bottom]);
  assert.equal(boxOf(byName('Frame')).min.y, bottom);
  assert.equal(model.root.userData.units, 'mm');
});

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
  // Smooth satin black steel, never textured (AGENTS.md, "How the 3D page looks").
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

test('its glass side is one clear pane over the whole side, and the fans behind it show', () => {
  const pane = byName('Clear glass'), box = boxOf(pane), {rear, front, bottom, top, half} = CASE_PLAIN_BODY;
  assert.equal(pane.material, model.glass);
  assert.deepEqual([box.min.toArray(), box.max.toArray()], [[rear, bottom, half - GLASS_PLAIN.thickness], [front, top, half]]);
  assert.deepEqual([[...GLASS_PLAIN.x], [...GLASS_PLAIN.y], GLASS_PLAIN.outer], [[rear, front], [bottom, top], half]);
  // Clear: about nine tenths of the light through straight on, every colour alike, as the 7000D's pane.
  const through = (1 - model.glass.opacity) * (1 - .04), {r, g, b} = model.glass.color;
  assert.ok(through > .88 && through < .92 && r === g && g === b, `light through straight on: ${through}`);
  assert.ok(model.glass.transparent && !model.glass.depthWrite && pane.renderOrder === 2 && !pane.castShadow);
  // A straight look through the glass at each place of the board's side and of the top meets nothing but the pane on its way.
  const ray = new T.Raycaster(), others = meshes.filter(mesh => mesh !== pane);
  for (const at of [...CASE_PLAIN_MOUNTS.tray.fans, ...CASE_PLAIN_MOUNTS.top.fans, CASE_PLAIN_COOLER.cpu]) {
    ray.set(new T.Vector3(at[0] + 7, at[1] - 7, 400), new T.Vector3(0, 0, -1));
    const before = ray.intersectObjects(others, false).filter(hit => hit.point.z > at[2]);
    assert.deepEqual(before.map(hit => hit.object.name), [], `the look at ${at} is clear to the fan`);
  }
});

test('air goes through holed steel: the front, the top, the back, the floor, and the far side over the board\'s side fans', () => {
  const holed = byName('Holed steel'), {rear, front, bottom, top, half} = CASE_PLAIN_BODY;
  // Six sheets worth of triangles would be twelve; it has five sheets: every side but the glass, the far side's a window.
  assert.equal(holed.geometry.attributes.position.count, 5 * 6);
  const sheets = [...triangles(holed)], flat = k => sheets.filter(piece => piece.max.getComponent(k) - piece.min.getComponent(k) < .001).map(piece => piece.min.getComponent(k));
  assert.deepEqual([...new Set(flat(0))].sort((a, b) => a - b), [rear + 2, front - 2]);
  assert.deepEqual([...new Set(flat(1))].sort((a, b) => a - b), [bottom + 2, top - 2]);
  assert.deepEqual([...new Set(flat(2))], [-half + 2]);
  // The holes are cut by a picture of them (one tile, repeated), about half the steel open, and sharp at any distance.
  const material = holed.material;
  assert.ok(material.alphaMap?.isDataTexture && material.alphaTest === .5 && material.alphaToCoverage && material.side === T.DoubleSide);
  const {data, width, height} = material.alphaMap.image;
  let open = 0;
  for (let i = 0; i < width * height; i++) open += data[4 * i] < 128;
  assert.ok(open / (width * height) > .4 && open / (width * height) < .56, `${(100 * open / (width * height)).toFixed(0)} % of the steel is open`);
  // The far side's field covers the board's side fans, each wholly; the rest of that side is a plain sheet.
  for (const at of CASE_PLAIN_MOUNTS.tray.fans) {
    assert.ok(VENT_PLAIN.x[0] <= at[0] - 60 && at[0] + 60 <= VENT_PLAIN.x[1] && VENT_PLAIN.y[0] <= at[1] - 60 && at[1] + 60 <= VENT_PLAIN.y[1], `the fan at ${at} blows through holes`);
  }
  const ray = new T.Raycaster();
  const from = (x, y) => {ray.set(new T.Vector3(x, y, -400), new T.Vector3(0, 0, 1)); return ray.intersectObjects(meshes, false)[0]?.object.name;};
  assert.equal(from(150, 310), 'Plain case · Holed steel');
  assert.equal(from(-100, 310), 'Plain case · Far side and tray');
  // The tray's plate ends short of those fans, so they show from the glass side too.
  assert.ok(TRAY_PLAIN.x[1] < Math.min(...CASE_PLAIN_MOUNTS.tray.fans.map(at => at[0])) - 70);
});

test('it builds the same every time and shares nothing between two of it', () => {
  const again = createCasePlain(T, {anisotropy: 1});
  assert.notEqual(again.root, model.root);
  assert.notEqual(again.glass, model.glass);
  const shape = built => {const out = []; built.root.traverse(o => {if (o.isMesh) out.push([o.name, o.geometry.attributes.position.count]);}); return out;};
  assert.deepEqual(shape(again), shape(model));
});
