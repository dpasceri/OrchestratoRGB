// The FRAME 5000D's model (case-model.js), run headless with the bundled three.js: every
// mesh of the case is Corsair's Y, upright Ys in rows 0.29 of a pitch apart with steel
// between every hole. No browser, network or household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import {counted} from './build_work.mjs';

const assets = new URL('../orchestratorgb/page/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {createCaseModel, paintCaseLighting, FRONT_LINE, caseSeeThrough, yLattice, Y_ROW, Y_MESHES, REAR_FAN_MOUNT, CASE_DIMENSIONS} = await import(new URL('case-model.js', assets));
const fans = await import(new URL('case-fans.js', assets));
const motion = await import(new URL('case-motion.js', assets));
const {ledAngle} = await import(new URL('fan-layout.js', assets));
const {CASE_MOUNTS, caseToLayout, createCaseFan, setCaseFanPose, paintCaseFan, fillFanLight, fanVariant, bladeGeometry, FAN_MODELS, LIGHT_TEXELS} = fans;

// Synthetic inventory and poses in the editor's conventions: front and rear
// fans turned to face +X, floor fans facing up, the rest facing the glass.
const QX = new Set(['fan-1', 'fan-2', 'fan-4', 'fan-6', 'fan-13', 'fan-15', 'fan-18']);
const inventory = Object.keys(CASE_MOUNTS).map(id => ({id, channel: Number(id.slice(4)), name: `Synthetic ${id}`, model: QX.has(id) ? 'QX' : 'LX', led_count: QX.has(id) ? 34 : 18}));
const pose = id => {
  const {position} = CASE_MOUNTS[id], x = position[0];
  const rotation = Math.abs(x) > 200 ? [0, 90, 0] : position[1] < 60 ? [-90, 0, 0] : [0, 0, 0];
  const airflow = id === 'fan-1' || Math.abs(x) > 200 || position[2] > 50 ? -1 : 1;
  return {position: caseToLayout(position), rotation, airflow};
};
const stats = root => {
  let draws = 0, triangles = 0;
  root.traverse(o => {
    if (!o.isMesh || o.material.visible === false) return;
    draws++; triangles += (o.geometry.index ? o.geometry.index.count : o.geometry.attributes.position.count) / 3;
  });
  return {draws, triangles};
};

test("every mesh is Corsair's Y: upright Ys, rows 0.29 of a pitch apart, steel between every hole", () => {
  // Measured on review photographs: the arms of one row reach between the
  // stems of the next, leaving a thin woven web.
  for (const [name, [pitch, length, radius]] of Object.entries(Y_MESHES)) {
    const d = yLattice({length, radius});
    // The measured sizes: 21.6 mm on the front, 16.5 to 17 on the rear, the fine panels about 6, the PSU's 12.2.
    const [low, high] = {front: [20, 23], rear: [15.5, 18], slot: [8, 11], roof: [5.5, 7.5], side: [5.5, 7.5], psu: [11.5, 13]}[name];
    assert.ok(pitch >= low && pitch <= high, `${name} pitch ${pitch} mm`);
    assert.ok(d(0, 0) < 0 && d(.5, Y_ROW) < 0 && d(1, 2 * Y_ROW) < 0, 'a hole at every lattice point');
    assert.ok(d(0, -.2) < 0 && d(0, .14) > 0, 'the stem points down, steel between the arms');
    assert.ok(d(.38, .15) > 0 && d(-.38, .15) > 0, 'steel between an arm and the next row\'s stem');
    for (const [x, y] of [[.13, .07], [.31, -.4], [.7, .22]]) {
      assert.ok(Math.abs(d(x, y) - d(x + 1, y)) < 1e-9 && Math.abs(d(x, y) - d(x + .5, y + Y_ROW)) < 1e-9, 'it repeats along both lattice vectors');
    }
  }
});
