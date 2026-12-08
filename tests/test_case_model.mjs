// The Fans view's model, fans and motion, built headless with the bundled
// three.js; synthetic fans only, no browser, network or household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import {counted} from './build_work.mjs';

const assets = new URL('../ledlab/', import.meta.url);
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

test('the case and its fans build in a blink, as a few dozen draws', () => {
  // A model that cuts every Y hole into triangles makes 697 draws, about
  // 970,000 triangles and 3.2 s of frozen tab before the first frame.
  const {value: {model, views}, work, ms} = counted(T, () => ({model: createCaseModel(T), views: inventory.map(fan => createCaseFan(T, fan, pose(fan.id)))}));
  const caseStats = stats(model.root), group = new T.Group();
  views.forEach(view => group.add(view.root));
  const fanStats = stats(group);
  assert.ok(caseStats.draws <= 40, `case draws ${caseStats.draws}`);
  assert.ok(caseStats.triangles <= 110000, `case triangles ${caseStats.triangles}`);
  assert.ok(fanStats.draws <= 12 * 4, `fan draws ${fanStats.draws}`);
  assert.ok(fanStats.triangles <= 120000, `fan triangles ${fanStats.triangles}`);
  // What they make, counted (build_work.mjs): about 6.6 million numbers. And how
  // long their first build takes, as this thread's processor time: within 1.5 s.
  assert.ok(work <= 35_000_000, `${work} numbers made`);
  assert.ok(ms < 1500, `built in ${Math.round(ms)} ms of processor time`);
  // The envelope is Corsair's 556 × 542 × 250 mm round posts at ±278; the
  // front buttons stand 2 mm proud, the rear handle and thumbscrews up to 11.
  const box = new T.Box3().setFromObject(model.root), size = box.getSize(new T.Vector3()), half = CASE_DIMENSIONS.length / 2;
  assert.ok(box.max.x - half <= 2.5 && -half - box.min.x <= 11.5, `${box.min.x} to ${box.max.x}`);
  assert.ok(Math.abs(size.y - CASE_DIMENSIONS.height) <= 1 && Math.abs(size.z - CASE_DIMENSIONS.width) <= 1, size.toArray().join(' × '));
  assert.equal(box.min.y, 0);
  assert.deepEqual(CASE_MOUNTS['fan-1'].position, [...REAR_FAN_MOUNT]);
});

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

test('each observed LED lights its own face and angle; an unavailable fan is dark', () => {
  const rowOf = (data, row) => Array.from({length: LIGHT_TEXELS}, (_, j) => Array.from(data.slice((row * LIGHT_TEXELS + j) * 4, (row * LIGHT_TEXELS + j) * 4 + 3)));
  const lit = (data, row) => rowOf(data, row).some(rgb => rgb.some(Boolean));
  for (const [model, rows] of [['QX', [0, 1, 2, 3]], ['LX', [0, 2]]]) {
    for (const [k, [start, count, row]] of FAN_MODELS[model].segments.entries()) {
      const colors = Array.from({length: model === 'QX' ? 34 : 18}, (_, i) => i >= start && i < start + count ? [0, 0, 255] : [0, 0, 0]);
      const data = new Uint8Array(LIGHT_TEXELS * 4 * 4);
      fillFanLight(data, 'fan-4', FAN_MODELS[model].segments, colors);
      assert.deepEqual([0, 1, 2, 3].filter(r => lit(data, r)), [row], `${model} segment ${k}`);
      assert.ok(rows.includes(row));
    }
  }
  // One lit LED of fan-2, whose ring datum is 120°: its brightest texel sits at its own angle.
  for (const index of [0, 5, 11]) {
    const colors = Array.from({length: 34}, (_, i) => i === index ? [255, 40, 0] : [0, 0, 0]);
    const data = new Uint8Array(LIGHT_TEXELS * 4 * 4);
    fillFanLight(data, 'fan-2', FAN_MODELS.QX.segments, colors);
    const red = rowOf(data, 0).map(rgb => rgb[0]), brightest = red.indexOf(Math.max(...red));
    const angle = ((ledAngle('fan-2', 12, index) % (2 * Math.PI)) + 2 * Math.PI) % (2 * Math.PI);
    const expected = Math.floor(angle / (2 * Math.PI) * LIGHT_TEXELS);
    const gap = Math.min(Math.abs(brightest - expected), LIGHT_TEXELS - Math.abs(brightest - expected));
    assert.ok(gap <= 1, `LED ${index}: texel ${brightest}, expected ${expected}`);
  }
  const view = createCaseFan(T, inventory.find(f => f.id === 'fan-4'), pose('fan-4'));
  assert.equal(paintCaseFan(T, view, {status: 'ok', colors: Array.from({length: 34}, () => [255, 255, 255])}), true);
  assert.ok(view.average.every(v => Math.abs(v - 1) < 1e-6));
  for (const fan of [{status: 'unavailable', colors: null}, {status: 'ok', colors: Array.from({length: 33}, () => [9, 9, 9])}, {status: 'ok', colors: Array.from({length: 34}, () => [9, 9, 256])}]) {
    assert.equal(paintCaseFan(T, view, fan), false);
    assert.ok(view.light.data.every(v => v === 0)); assert.deepEqual(view.average, [0, 0, 0]);
  }
});

test('every fan is drawn pushing air out of the face its saved airflow names', () => {
  // QX fans are standard: air in past the hub cap, out past the struts. LX
  // fans are lit on F: standard when air leaves away from F, the reverse-blade
  // LX-R when it leaves through F.
  assert.deepEqual(fanVariant('QX', -1), {exit: -1, hubFace: 1, spin: 1});
  assert.deepEqual(fanVariant('QX', 1), {exit: 1, hubFace: -1, spin: -1});
  assert.deepEqual(fanVariant('LX', -1), {exit: -1, hubFace: 1, spin: 1});
  assert.deepEqual(fanVariant('LX', 1), {exit: 1, hubFace: 1, spin: 1});
  assert.deepEqual(fanVariant('QX', 0), fanVariant('QX', -1));
  // The edge that leads the rotation sits on the intake side of each blade.
  for (const exit of [-1, 1]) for (const spin of [-1, 1]) {
    const g = bladeGeometry(T, {count: 1, rRoot: 20, rTip: 60, span: [.5, .8], pitch: [14, 9], exit, spin}), p = g.attributes.position;
    let lead = null;
    for (let i = 0; i < p.count; i++) {
      const r = Math.hypot(p.getX(i), p.getY(i)), along = spin * Math.atan2(p.getY(i), p.getX(i));
      if (Math.abs(r - 40) < 3 && (!lead || along > lead.along)) lead = {along, z: p.getZ(i)};
    }
    assert.equal(Math.sign(lead.z), -exit, `exit ${exit}, spin ${spin}`);
  }
  // A saved airflow that flips swaps the rotor and struts for the other variant.
  const view = createCaseFan(T, inventory.find(f => f.id === 'fan-13'), pose('fan-13'));
  const rotor = view.blades.geometry;
  setCaseFanPose(T, view, {...pose('fan-13'), airflow: -1});
  assert.notEqual(view.blades.geometry, rotor);
  assert.equal(view.spin, 1);
});

test("only the side row the glass shows wears the QX's X cover and Corsair hub, on the face its air leaves by", () => {
  assert.deepEqual(Object.keys(CASE_MOUNTS).filter(id => CASE_MOUNTS[id].xCover).sort(), ['fan-13', 'fan-15', 'fan-18']);
  const face = fans.FAN_DEPTH / 2;
  // How far the frame stands out of its exit face, and how far from the
  // middle it does so 1 mm proud: the X's struts reach toward the corners.
  const cover = view => {
    const p = view.frame.geometry.attributes.position;
    let proud = 0, reach = 0;
    for (let i = 0; i < p.count; i++) {
      const out = view.exit * p.getZ(i);
      proud = Math.max(proud, out);
      if (out > face + .9) reach = Math.max(reach, Math.hypot(p.getX(i), p.getY(i)));
    }
    return {proud, reach};
  };
  // Corsair's sails lie on the cap, 1 mm proud, lit by the hub's light row.
  const sails = view => {
    const p = view.lights.geometry.attributes.position, uv = view.lights.geometry.attributes.uv, rows = new Set();
    let count = 0, widest = 0;
    for (let i = 0; i < p.count; i++) {
      if (Math.abs(view.exit * p.getZ(i) - (face + 1)) > .01) continue;
      count++; widest = Math.max(widest, Math.hypot(p.getX(i), p.getY(i))); rows.add(Math.floor(uv.getY(i) * fans.LIGHT_ROWS));
    }
    return {count, widest, rows: [...rows]};
  };
  for (const fan of inventory) {
    const view = createCaseFan(T, fan, pose(fan.id)), {proud, reach} = cover(view), logo = sails(view);
    if (CASE_MOUNTS[fan.id].xCover) {
      assert.ok(proud > face + .9 && reach > 80, `${fan.id}: ${proud}, ${reach}`);
      assert.ok(logo.count > 100 && logo.widest < view.size * .107, `${fan.id} sails: ${JSON.stringify(logo)}`);
      assert.deepEqual(logo.rows, [view.exit > 0 ? 2 : 3]);
    } else {
      assert.ok(proud < face + .6, `${fan.id} keeps its plain struts: ${proud}`);
      assert.equal(logo.count, 0, `${fan.id} has no sails`);
    }
  }
  // A flipped airflow moves the cover and its hub ring to the other face.
  const view = createCaseFan(T, inventory.find(f => f.id === 'fan-15'), pose('fan-15')), lights = view.lights.geometry;
  setCaseFanPose(T, view, {...pose('fan-15'), airflow: -1});
  assert.equal(view.exit, -1);
  assert.ok(cover(view).proud > face + .9);
  assert.notEqual(view.lights.geometry, lights);
});

test('fans turn at their measured speed, stop on stale data and air follows only a saved direction', () => {
  const view = createCaseFan(T, inventory.find(f => f.id === 'fan-15'), pose('fan-15'));
  const state = motion.createFanMotion(T, view);
  motion.setMotionTelemetry(state, {status: 'ok', rpm: 1200, valid_for_ms: 5000}, 0);
  assert.equal(motion.motionRPM(state, 4999), 1200);
  assert.equal(motion.motionRPM(state, 5000), null);
  for (let t = 0; t < 2000; t += 16) motion.advanceFanMotion(T, state, .016, t);
  const before = view.rotor.rotation.z;
  motion.advanceFanMotion(T, state, .05, 2050);
  const turned = view.rotor.rotation.z - before, expected = view.spin * 1200 / 60 * 2 * Math.PI * motion.ROTATION_TIME_SCALE * .05;
  assert.ok(Math.abs(turned - expected) < Math.abs(expected) * .01, `turned ${turned}, expected ${expected}`);
  assert.equal(view.light.uniforms.uRotor.value, view.rotor.rotation.z);
  assert.equal(state.flow.mesh.visible, true);
  // Paused: nothing turns, though the reading stays.
  motion.advanceFanMotion(T, state, .05, 2100, {running: false});
  assert.equal(view.rotor.rotation.z, before + turned);
  // Stale: the rotor stops and the air fades away.
  for (let t = 5000; t < 7000; t += 16) motion.advanceFanMotion(T, state, .016, t);
  const stopped = view.rotor.rotation.z;
  motion.advanceFanMotion(T, state, .05, 7050);
  assert.equal(view.rotor.rotation.z, stopped); assert.equal(state.flow.mesh.visible, false);
  // A fresh reading spins the rotor up again from rest.
  motion.setMotionTelemetry(state, {status: 'ok', rpm: 900, valid_for_ms: 5000}, 8000);
  motion.advanceFanMotion(T, state, .016, 8000);
  const first = view.rotor.rotation.z - stopped, full = view.spin * 900 / 60 * 2 * Math.PI * motion.ROTATION_TIME_SCALE * .016;
  assert.ok(Math.sign(first) === Math.sign(full) && Math.abs(first) < Math.abs(full) * .3, `first step ${first}, full ${full}`);
  // No saved direction: no air, though the fan turns.
  setCaseFanPose(T, view, {...pose('fan-15'), airflow: 0});
  for (let t = 8016; t < 9500; t += 16) motion.advanceFanMotion(T, state, .016, t);
  assert.equal(state.flow.mesh.visible, false); assert.notEqual(view.rotor.rotation.z, stopped);
  // A low floor fan's inlet stops at the floor.
  const floor = createCaseFan(T, inventory.find(f => f.id === 'fan-5'), {...pose('fan-5'), position: caseToLayout([120, 40, 0])});
  const air = motion.createFanMotion(T, floor);
  motion.setMotionTelemetry(air, {status: 'ok', rpm: 1100, valid_for_ms: 5000}, 0);
  floor.root.updateMatrixWorld(true);
  motion.advanceFanMotion(T, air, .016, 16);
  assert.ok(Math.abs(air.flow.uniforms.uInlet.value - 32) < 1e-6, String(air.flow.uniforms.uInlet.value));
});

test('a fan seen through glass or mesh is visible, one behind solid steel is not', () => {
  const front = new T.Vector3(239, 302, 0), side = new T.Vector3(156, 302, -40);
  assert.equal(caseSeeThrough(new T.Vector3(1500, 300, 0), front), true);
  assert.equal(caseSeeThrough(new T.Vector3(0, 300, 1500), front), true);
  assert.equal(caseSeeThrough(new T.Vector3(-1500, 300, 0), front), false);
  assert.equal(caseSeeThrough(new T.Vector3(156, 302, -1500), side), true);
  assert.equal(caseSeeThrough(new T.Vector3(-150, 300, -1500), new T.Vector3(-150, 300, 0)), false);
  assert.equal(caseSeeThrough(new T.Vector3(0, 300, 0), front), true);
});

test('the front line and the power button show the strip as it sits on the case', () => {
  const model = createCaseModel(T), {strip, button} = model.lighting, texels = strip.data.length / 4;
  assert.deepEqual([FRONT_LINE.tail, FRONT_LINE.strip, texels], [2, 13, 60]);
  const px = t => Array.from(strip.data.slice(t * 4, t * 4 + 3)), brightest = c => Array.from({length: texels}, (_, t) => t).reduce((a, b) => px(b)[c] > px(a)[c] ? b : a);
  const lit = (at, color) => Array.from({length: 13}, (_, i) => i === at ? color : [0, 0, 0]);
  // One colour from end to end stays that colour everywhere, on the line and round the ring.
  const teal = [0, 180, 160], ring = () => Array.from({length: 36}, (_, j) => Array.from(button.data.slice(j * 4, j * 4 + 3)));
  assert.deepEqual(paintCaseLighting(T, model, {status: 'ok', colors: Array(13).fill(teal), tail: [teal, teal, teal]}), {strip: true, tail: true});
  for (let t = 0; t < texels; t++) assert.deepEqual(px(t), teal, `texel ${t}`);
  // On the button an LED's number is its share of full light, not a screen colour: 28 of 255
  // is 11 % light, which a screen shows with about 93, so a strip dimmed at night still lights it.
  const screen = v => Math.round(255 * (v <= .0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - .055)), shown = color => color.map(c => screen(c / 255));
  assert.deepEqual(shown([0, 28, 255]), [0, 93, 255]);
  assert.ok(ring().every(c => c[0] === 0 && c[1] > 60 && c[1] <= shown(teal)[1] && Math.abs(c[1] / c[2] - shown(teal)[1] / shown(teal)[2]) < .06), 'the ring keeps the hue');
  assert.deepEqual(ring().reduce((a, b) => b[1] > a[1] ? b : a), shown(teal), 'and its brightest place shows the lights at full');
  // The fans' display knee keeps a bright light its own colour instead of letting it blow out.
  paintCaseLighting(T, model, {status: 'ok', colors: Array(13).fill([255, 128, 0]), tail: []}, fans.kneeScale);
  const bright = ring().reduce((a, b) => b[0] > a[0] ? b : a), light = v => {const c = v / 255; return c <= .04045 ? c / 12.92 : ((c + .055) / 1.055) ** 2.4;};
  assert.ok(bright[0] < 200 && bright[0] > 150 && Math.abs(light(bright[1]) / light(bright[0]) - 128 / 255) < .03, `orange stays orange: ${bright}`);
  // Facing the front: LED 0 is the right end, LED 12 sits two lights in from the left,
  // and the two positions after the strip are the left end, the later one outermost.
  paintCaseLighting(T, model, {status: 'ok', colors: lit(0, [255, 0, 0]), tail: [[0, 255, 0], [0, 0, 255], [255, 255, 255]]});
  assert.ok(brightest(0) >= 56, 'LED 0 at the right end'); assert.ok([5, 6].includes(brightest(1)), 'position 13'); assert.ok(brightest(2) <= 2, 'position 14');
  assert.ok(px(0)[0] < 5 && px(1)[0] < 5, 'the third position after the strip (white here) is not seen');
  paintCaseLighting(T, model, {status: 'ok', colors: lit(12, [255, 0, 0]), tail: []});
  assert.ok([9, 10].includes(brightest(0)), 'LED 12');
  // Each light glows into its neighbours: lights three apart leave no dark gap.
  paintCaseLighting(T, model, {status: 'ok', colors: Array.from({length: 13}, (_, i) => [5, 8].includes(i) ? [0, 255, 0] : [0, 0, 0]), tail: []});
  const [peak, dip] = [px(4 * (14 - 8) + 2)[1], px(4 * (14 - 6.5) + 2)[1]];
  assert.ok(dip > 60 && dip < peak, `a dip of ${dip} under peaks of ${peak}`);
  // The button: three lights that repeat LEDs 0, 1 and 2, at half past ten, half past one and half past four.
  const ringAt = clock => {const j = Math.floor((((90 - clock * 30) % 360 + 360) % 360) / 10); return Array.from(button.data.slice(j * 4, j * 4 + 3));};
  const strongest = c => c.indexOf(Math.max(...c));
  paintCaseLighting(T, model, {status: 'ok', colors: [[255, 0, 0], [0, 255, 0], [0, 0, 255], ...Array(10).fill([255, 255, 255])], tail: []});
  assert.deepEqual([10.5, 1.5, 4.5].map(clock => strongest(ringAt(clock))), [0, 1, 2]);
  const sum = c => c[0] + c[1] + c[2];
  assert.ok(sum(ringAt(7.5)) < sum(ringAt(1.5)), 'the lower left, where no light sits, is the dimmest');
  assert.ok(button.material.emissiveIntensity > 0 && button.tabs.emissiveIntensity > 0);
  assert.ok(model.root.getObjectByName('ARGB power-button ring').material === button.material, "the ring wears the button's material");
  assert.ok(model.root.getObjectByName('Front I/O readout') === undefined, 'the case has no second line under the ports');
  // Offline: everything dark.
  assert.deepEqual(paintCaseLighting(T, model, {status: 'unavailable', colors: null}), {strip: false, tail: false});
  assert.ok(Array.from(strip.data).every((v, i) => i % 4 === 3 || v === 0));
  assert.deepEqual([button.material.emissiveIntensity, button.tabs.emissiveIntensity], [0, 0]);
});
