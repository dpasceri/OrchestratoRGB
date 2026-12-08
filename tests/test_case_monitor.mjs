// The LG 39GX950B on the mouse pad, built headless with the bundled three.js:
// its budget, LG's numbers, the picture, where it stands, its card, the port
// bay and the sockets in it, the cable hole, the column's curved back, the
// marks LG puts on it and the DisplayPort cable's path. No browser, network or
// household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import { counted, cpuMs } from './build_work.mjs';

const assets = new URL('../ledlab/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {createCaseMonitor, setMonitorCable, monitorStatus, dpPlug, onMonitorFoot,
  MONITOR_DIMENSIONS, MONITOR_SCREEN, MONITOR_POSE, MONITOR_INFO, MONITOR_STAND, MONITOR_MARKS} = await import(new URL('case-monitor.js', assets));
const {PAD_DIMENSIONS, PAD_POSE, caseToPad, onPad} = await import(new URL('case-mousepad.js', assets));
const {CASE_DIMENSIONS} = await import(new URL('case-model.js', assets));

const stats = root => {
  let draws = 0, triangles = 0;
  root.traverse(o => {if (o.isMesh) {draws++; triangles += (o.geometry.index ? o.geometry.index.count : o.geometry.attributes.position.count) / 3;}});
  return {draws, triangles};
};
// The model's bounds in its own frame (root's local frame).
const localBox = view => {
  view.root.updateMatrixWorld(true);
  const inverse = view.root.matrixWorld.clone().invert(), box = new T.Box3(), v = new T.Vector3();
  view.root.traverse(o => {
    if (!o.isMesh) return;
    const p = o.geometry.attributes.position, m = inverse.clone().multiply(o.matrixWorld);
    for (let i = 0; i < p.count; i++) box.expandByPoint(v.fromBufferAttribute(p, i).applyMatrix4(m));
  });
  return box;
};
const near = (a, b, tolerance, what) => assert.ok(Math.abs(a - b) <= tolerance, `${what}: ${a} against ${b}`);

test('it builds in a blink, as a few draws for the phone', () => {
  // What it makes, counted (build_work.mjs): about 0.8 million numbers. And how
  // long it takes: this thread's processor time, the best of three builds, within its
  // 60 ms. By the clock, node --test running the other test files beside this one makes a
  // 12 to 27 ms build measure 60 to 110; this thread's own time leaves that out.
  const {value: view, work} = counted(T, () => createCaseMonitor(T));
  assert.ok(work <= 1_500_000, `${work} numbers made`);
  const ms = cpuMs(() => createCaseMonitor(T));
  assert.ok(ms < 60, `built in ${ms.toFixed(1)} ms of processor time`);
  const {draws, triangles} = stats(view.root);
  assert.ok(draws <= 12, `draws ${draws}`);
  assert.ok(triangles <= 30000, `triangles ${triangles}`);
  // Only the big parts cast shadows; everything receives them.
  view.root.traverse(o => {
    if (!o.isMesh) return;
    assert.ok(o.receiveShadow, `${o.name} receives`);
    if (o.castShadow) assert.match(o.name, /plastic|metal/, `${o.name} casts`);
  });
  // No image textures: at most tiny generated ones.
  view.root.traverse(o => {
    if (!o.isMesh) return;
    for (const key of ['map', 'alphaMap', 'emissiveMap', 'normalMap', 'roughnessMap']) {
      const texture = o.material[key];
      if (texture) assert.ok(texture.isDataTexture && texture.image.width * texture.image.height <= 256, `${o.name} ${key}`);
    }
  });
});

test("its size is LG's, at the middle of the stand's travel", () => {
  const view = createCaseMonitor(T), box = localBox(view), size = box.getSize(new T.Vector3());
  // LG: 921.4 mm wide; 605.4 mm high with the stand up, 495.4 down (110 mm of travel, the manual).
  assert.equal(MONITOR_DIMENSIONS.width, 921.4);
  assert.equal(MONITOR_DIMENSIONS.height, (605.4 + 495.4) / 2);
  near(size.x, MONITOR_DIMENSIONS.width, 1, 'width');
  near(size.y, MONITOR_DIMENSIONS.height, 1, 'height');
  near(box.min.y, 0, .01, 'the foot on the surface');
  // LG lists 322.8 mm with the stand, but its own side, top and front views
  // all show the foot 248 mm deep with the screen's ends over its front edge;
  // the drawing follows them (case-monitor.js says why).
  assert.equal(MONITOR_DIMENSIONS.depth, 322.8);
  near(size.z, MONITOR_DIMENSIONS.drawnDepth, 1, 'depth as drawn');
  near(MONITOR_STAND.foot.front - MONITOR_STAND.foot.back, 248, .01, 'the foot');
  // x = 0 is the middle.
  near(box.min.x + box.max.x, 0, .5, 'centred');
  assert.equal(view.root.name, MONITOR_INFO.model);
  assert.deepEqual(view.root.userData.dimensions, MONITOR_DIMENSIONS);
  assert.equal(view.root.userData.units, 'mm');
});

test('the picture is the lit panel only: curved 1500R, 909.31 × 383.62 mm, uv from its bottom left', () => {
  const view = createCaseMonitor(T), {screen} = view;
  assert.ok(screen.isMesh && screen.parent === view.root);
  assert.equal(screen.name, 'Monitor · Picture');
  const p = screen.geometry.attributes.position, uv = screen.geometry.attributes.uv, n = screen.geometry.attributes.normal;
  // 5120 × 2160 at LG's 0.1776 mm pitch.
  near(MONITOR_SCREEN.width, 5120 * .1776, 1e-9, 'width'); near(MONITOR_SCREEN.height, 2160 * .1776, 1e-9, 'height');
  assert.equal(MONITOR_SCREEN.radius, 1500);
  const columns = p.count / 2;
  assert.ok(columns - 1 >= 40 && columns - 1 <= 56, `${columns - 1} segments along the curve`);
  const rows = [[], []];
  for (let i = 0; i < p.count; i++) rows[uv.getY(i) > .5 ? 1 : 0].push({x: p.getX(i), y: p.getY(i), z: p.getZ(i), u: uv.getX(i), v: uv.getY(i), nz: n.getZ(i)});
  for (const row of rows) {
    row.sort((a, b) => a.u - b.u);
    // On the panel's curve: 1500 mm from an axis 1500 mm in front of its middle.
    row.forEach(q => near(Math.hypot(q.x, q.z - 1500), 1500, .01, 'radius'));
    // u runs evenly along the arc, from the owner's left; the arc is the picture's width.
    let s = 0;
    row.forEach((q, i) => {
      if (i) s += Math.hypot(q.x - row[i - 1].x, q.z - row[i - 1].z);
      near(q.u, s / MONITOR_SCREEN.width, 2e-4, 'u along the arc');
      assert.ok(q.nz > 0, 'faces the owner');
    });
    near(s, MONITOR_SCREEN.width, .5, 'arc length');
    assert.ok(row[0].x < 0 && row.at(-1).x > 0);
    near(row[0].x + row.at(-1).x, 0, .01, 'x = 0 is the middle');
  }
  // v: 0 along the bottom edge, 1 along the top; (0,0) bottom left as the owner sees it, (1,1) top right.
  assert.ok(rows[0].every(q => q.v === 0) && rows[1].every(q => q.v === 1));
  near(rows[1][0].y - rows[0][0].y, MONITOR_SCREEN.height, .01, 'height');
  assert.ok(rows[0][0].u === 0 && rows[0][0].x < 0 && rows[1].at(-1).u === 1 && rows[1].at(-1).x > 0 && rows[1].at(-1).y > rows[0][0].y);
  // A black glossy placeholder the page replaces.
  assert.ok(screen.material.color.r < .02 && screen.material.roughness < .3);
  // Nothing in front of it: from the owner's side the first thing hit is the picture.
  view.root.updateMatrixWorld(true);
  const caster = new T.Raycaster();
  for (const [u, v] of [[.02, .02], [.5, .5], [.98, .98], [.02, .98], [.98, .02], [.3, .7]]) {
    const angle = (u - .5) * MONITOR_SCREEN.width / 1500, x = 1500 * Math.sin(angle), z = 1500 - 1500 * Math.cos(angle);
    const y = MONITOR_SCREEN.bottom + v * MONITOR_SCREEN.height;
    const from = view.root.localToWorld(new T.Vector3(x * 1.4, y, z + 1400)), to = view.root.localToWorld(new T.Vector3(x, y, z));
    caster.set(from, to.clone().sub(from).normalize());
    const hit = caster.intersectObject(view.root, true)[0];
    assert.equal(hit?.object, screen, `at u ${u}, v ${v}: ${hit?.object.name}`);
  }
});

test("it stands centred on the pad's back edge, facing the pad's front", () => {
  const view = createCaseMonitor(T);
  view.root.updateMatrixWorld(true);
  const toPad = p => caseToPad(view.root.localToWorld(new T.Vector3(...p)).toArray());
  // The middle of the screen on the pad's middle; the foot on the pad's top.
  near(toPad([0, 0, 0])[0], 0, 1e-6, 'pad x');
  near(view.root.position.y, PAD_DIMENSIONS.height, 1e-9, 'on the pad');
  near(toPad([0, 0, MONITOR_STAND.foot.back])[2], -PAD_DIMENSIONS.depth / 2, 1e-6, "the foot's rear edge");
  // The foot's rear edge is what is furthest back.
  near(localBox(view).min.z, MONITOR_STAND.foot.back, .5, 'nothing behind the foot');
  // Facing the pad's front edge: its +Z is the pad's +Z.
  const facing = new T.Vector3(0, 0, 1).applyQuaternion(view.root.quaternion);
  const turn = PAD_POSE.rotationY * Math.PI / 180;
  near(facing.x, Math.sin(turn), 1e-9, 'facing x'); near(facing.z, Math.cos(turn), 1e-9, 'facing z');
  assert.equal(MONITOR_POSE.rotationY, PAD_POSE.rotationY);
  // The whole foot is on the pad (its rear corners exactly on the back edge).
  for (const [x, z] of MONITOR_STAND.foot.outline) {
    const w = view.root.localToWorld(new T.Vector3(x, 0, z));
    assert.ok(onPad(w.x, w.z, .01), `foot corner ${x}, ${z}`);
  }
});

test("its card: what the stream's screen reading says, and where its socket is", () => {
  const checking = {state: 'unknown', text: 'Checking', where: 'Waiting for the PC\'s report'};
  assert.deepEqual(monitorStatus(null, 'In the card'), checking);
  assert.deepEqual(monitorStatus({saver: false, scene: null, lit: null}, null), checking);
  assert.deepEqual(monitorStatus({lit: false, saver: false, scene: null}, 'In the PowerColor card'), {state: 'unknown', text: 'Asleep', where: 'In the PowerColor card'});
  assert.deepEqual(monitorStatus({lit: true, saver: true, scene: 'ember'}, 'In the card'), {state: 'connected', text: 'Playing the ember screen saver', where: 'In the card'});
  assert.deepEqual(monitorStatus({lit: true, saver: true, scene: null}, null), {state: 'connected', text: 'Playing the screen saver', where: 'Its socket on the PC is not known yet'});
  assert.deepEqual(monitorStatus({lit: true, saver: false, scene: null}, null), {state: 'connected', text: 'On', where: 'Its socket on the PC is not known yet'});
  assert.deepEqual(monitorStatus({lit: false}, null).where, 'Its socket on the PC is not known yet');
  assert.ok(Object.isFrozen(MONITOR_INFO) && /LG UltraGear/.test(MONITOR_INFO.model) && /39GX950B/.test(MONITOR_INFO.model));
  assert.equal(MONITOR_INFO.kind, 'Monitor · LG');
  assert.ok(MONITOR_INFO.stats.some(s => /5K2K/.test(s) && /5120 × 2160/.test(s)) && MONITOR_INFO.stats.some(s => /165 Hz/.test(s)));
});

test('the DisplayPort input and plug: the connector out of the back of the port plate', () => {
  const view = createCaseMonitor(T), {dp} = view.inputs;
  const out = new T.Vector3(...dp.outward);
  near(out.length(), 1, 1e-9, 'unit outward');
  assert.ok(out.z < 0 && out.y < 0, 'back and down');
  // The plates hang under the lip below the seam, facing as much down as back
  // (the reviews' photos from below see them face on).
  near(out.y, out.z, 1e-9, 'at 45°');
  const up = dp.position[1] - (MONITOR_DIMENSIONS.height - 405);
  assert.ok(up > 55 && up < 72, `the sockets' row ${up.toFixed(1)} mm above the head's bottom, just under the lip`);
  assert.ok(dp.position[0] > 0, "on the owner's right of the middle");
  // Under the head's back, in front of the stand.
  assert.ok(dp.position[2] < 0 && dp.position[2] > MONITOR_STAND.column.front);
  // The plug: its shell is the connector's 16.1 × 4.76 mm into the socket, the rest outside.
  const plug = dpPlug(T, new T.MeshStandardMaterial(), new T.MeshStandardMaterial()), shell = new T.Box3().setFromObject(plug.children[0]);
  near(shell.max.x - shell.min.x, 16.1, .01, 'shell width'); near(shell.max.y - shell.min.y, 4.76, .01, 'shell height');
  assert.ok(shell.max.z <= 0 && shell.min.z < -8);
  assert.ok(new T.Box3().setFromObject(plug.children[1]).min.z > 0, 'the moulding outside the socket');
});

// The first thing a ray from `from` toward `to` (the monitor's own mm) meets, and where.
const firstHit = (view, from, to) => {
  view.root.updateMatrixWorld(true);
  const a = view.root.localToWorld(new T.Vector3(...from)), b = view.root.localToWorld(new T.Vector3(...to));
  const hit = new T.Raycaster(a, b.clone().sub(a).normalize()).intersectObject(view.root, true)[0];
  return hit && {name: hit.object.name, at: view.root.worldToLocal(hit.point.clone())};
};
// The model's vertices in its own frame, mesh by mesh name.
const vertices = (view, name) => {
  const mesh = view.root.children.find(o => o.name === name), p = mesh.geometry.attributes.position;
  return Array.from({length: p.count}, (_, i) => new T.Vector3().fromBufferAttribute(p, i));
};
const BOTTOM = MONITOR_DIMENSIONS.height - 405, zFront = x => 1500 - Math.sqrt(1500 * 1500 - x * x), face = x => zFront(x) - 46.17;

test("the port bay is open from the seam down between the lower part's side walls, as the reviews' photos show", () => {
  const view = createCaseMonitor(T);
  // From behind, below the seam's lip and clear of the column, a ray goes well past the face into the bay (to the plates or the label wall).
  for (const [x, up] of [[-90, 40], [95, 20], [-105, 50], [100, 30], [85, 64]]) {
    const hit = firstHit(view, [x, BOTTOM + up, -900], [x, BOTTOM + up, 0]);
    assert.ok(hit && hit.at.z > face(x) + 10, `into the bay at ${x}, ${up}: ${hit?.name} at ${hit?.at.z.toFixed(1)}`);
    if (up > 58) assert.equal(hit.name, 'Monitor · Port plate', 'under the lip, the plates');
  }
  // Beside it, on the side walls, on the lip and above the seam, the face stops it.
  for (const [x, up] of [[128, 60], [-128, 60], [-120, 10], [90, 120], [-95, 75]]) {
    const hit = firstHit(view, [x, BOTTOM + up, -900], [x, BOTTOM + up, 0]);
    assert.ok(hit && Math.abs(hit.at.z - face(x)) < 1.2, `the face at ${x}, ${up}: ${hit?.name} at ${hit?.at.z.toFixed(1)} against ${face(x).toFixed(1)}`);
  }
});

test('the glass has a black plastic edge, and the cable hole is where the back and front views put it', () => {
  const view = createCaseMonitor(T);
  // The 1.5 mm edge round the glass is black like the border, not the back's plum.
  const top = firstHit(view, [200, MONITOR_DIMENSIONS.height - .7, 900], [200, MONITOR_DIMENSIONS.height - .7, 0]);
  assert.equal(top?.name, 'Monitor · Glass border');
  // 63 × 21 mm, its middle 136 mm up: from behind, a ray through it passes the column; 12 mm higher or 34 mm aside one meets it.
  assert.deepEqual({...MONITOR_STAND.hole}, {width: 63, height: 21, y: 136});
  const through = firstHit(view, [0, 136, -900], [0, 136, 0]);
  assert.ok(!through || through.at.z > 0, `through the hole: ${through?.name} at ${through?.at.z.toFixed(1)}`);
  for (const [x, y] of [[0, 148], [0, 124], [34, 136], [-34, 136]]) {
    const hit = firstHit(view, [x, y, -900], [x, y, 0]);
    assert.ok(hit && hit.at.z < MONITOR_STAND.column.back + 6, `the column round it at ${x}, ${y}: ${hit?.name} at ${hit?.at.z.toFixed(1)}`);
  }
});

test("the column's back bows out in its middle, as LG's top view shows, and the marks are on it", () => {
  const view = createCaseMonitor(T), {column} = MONITOR_STAND;
  // The back's middle at the column's full depth; its sides `bulge` mm further forward.
  const backAt = x => firstHit(view, [x, 300, -900], [x, 300, 0]).at.z;
  near(backAt(0), column.back, .6, "the back's middle");
  near(backAt(60) - backAt(0), column.bulge * (60 / column.half) ** 2, 2.5, 'the back 60 mm out');
  // UltraGear in dots down its back, 146 mm long, its dots on the curve.
  const {from, to} = MONITOR_MARKS.column, dots = vertices(view, 'Monitor · Opening')
    .filter(p => Math.abs(p.x) < 14 && p.y > from - 1 && p.y < to + 1 && p.z < column.back + 2);
  assert.ok(dots.length / 6 > 200, `${dots.length / 6} dots`);
  const ys = dots.map(p => p.y);
  assert.ok(Math.max(...ys) - Math.min(...ys) > 135, 'along the line');
  // LG's logo on its top, the UltraGear print on the foot's front right.
  assert.ok(vertices(view, 'Monitor · Opening').some(p => Math.abs(p.x) < 9 && p.y > column.top && p.z > column.back && p.z < column.front), "LG's logo on its top");
  const print = vertices(view, 'Monitor · Port plate').filter(p => p.y < 4);
  assert.ok(print.length && print.every(p => p.x > MONITOR_MARKS.foot.left - .5 && p.x < MONITOR_MARKS.foot.left + MONITOR_MARKS.foot.length + .5), 'the print on the foot');
  assert.ok(print.every(p => onMonitorFoot(p.x, p.z) && p.z < MONITOR_STAND.foot.front - MONITOR_MARKS.foot.fromFront + .5), 'inside the foot, behind its front edge');
});

test('on the housing: the raised UG mark, the VESA plate and the release knob under it', () => {
  const view = createCaseMonitor(T), {logo, vesa, knob} = MONITOR_MARKS;
  // Some rays across the mark's box meet it, raised off the face.
  let onMark = 0;
  for (let x = -25; x <= 25; x += 5) for (let up = -20; up <= 20; up += 5) {
    const hit = firstHit(view, [x, BOTTOM + logo.middle + up, -900], [x, BOTTOM + logo.middle + up, 0]);
    if (hit?.name === 'Monitor · Dark metal') {onMark++; near(hit.at.z, face(x) - logo.raised, .2, 'raised');}
  }
  assert.ok(onMark > 20, `${onMark} rays on the mark`);
  // The plate stands proud of the face (seen past the column's side).
  const y = BOTTOM + vesa.middle + 20, plate = firstHit(view, [-400, y, -600], [-55, y, face(-55)]);
  assert.equal(plate?.name, 'Monitor · Satin dark plastic');
  near(plate.at.x, -55, .5, 'on the plate'); near(plate.at.z, face(plate.at.x) - vesa.raised, .2, 'the VESA plate');
  // The knob, from below the head (the column hides it from behind).
  const k = firstHit(view, [0, BOTTOM + knob.height, -60], [0, BOTTOM + knob.height, 0]);
  near(k.at.z, face(0) - knob.raised + .2, .3, 'the knob');
});

// Every point along a cable's path, in case mm.
const pathPoints = view => {
  const tube = view.cable.children.find(o => o.name === 'Cable');
  return {tube, points: tube.geometry.parameters.path.getSpacedPoints(800), radius: tube.geometry.parameters.radius};
};
const EXAMPLE = Object.freeze({position: [-274.6, 171.5, -30], outward: [-1, 0, 0], name: 'the example socket'});
for (const socket of [null, EXAMPLE]) {
  test(`its cable ${socket ? 'to a card socket' : 'with no socket known'}: on the desk, never through it, the pad, the foot, the stand or the case`, () => {
    const view = createCaseMonitor(T);
    setMonitorCable(T, view, socket);
    assert.notEqual(view.cable.parent, view.root);
    const {points, radius} = pathPoints(view);
    near(radius * 2, 6, .5, 'a 6 mm cable');
    const [L, W, H] = [CASE_DIMENSIONS.length / 2, CASE_DIMENSIONS.width / 2, CASE_DIMENSIONS.height];
    view.root.updateMatrixWorld(true);
    const inverse = view.root.matrixWorld.clone().invert(), {column, hole, foot} = MONITOR_STAND;
    for (const p of points) {
      const at = p.toArray().map(v => v.toFixed(1)).join(', ');
      assert.ok(p.y >= radius - .01, `under the desk at ${at}`);
      if (onPad(p.x, p.z, radius)) assert.ok(p.y >= PAD_DIMENSIONS.height + radius - .01, `through the pad at ${at}`);
      const inBox = Math.abs(p.x) < L + radius && Math.abs(p.z) < W + radius && p.y < H + radius;
      // With no socket it ends under the case, as the other cables do: only
      // below the case's floor (26 mm up, between its legs), never in its body.
      if (socket) assert.ok(!inBox, `inside the case at ${at}`);
      else assert.ok(!inBox || p.y <= 26 - radius, `inside the case at ${at}`);
      const q = p.clone().applyMatrix4(inverse);
      if (onMonitorFoot(q.x, q.z, radius)) assert.ok(q.y >= foot.thickness + radius - .01, `through the foot at ${at}`);
      // Through the column only by its cable hole.
      if (Math.abs(q.x) < column.half + radius && q.z < column.front + radius && q.z > column.flare - radius && q.y < column.top + radius)
        assert.ok(Math.abs(q.x) <= hole.width / 2 - radius && Math.abs(q.y - hole.y) <= hole.height / 2 - radius, `through the column at ${at}`);
    }
    // It starts at the monitor's plug and, with a socket, ends at the plug seated in it.
    const {dp} = view.inputs, start = view.root.localToWorld(new T.Vector3(...dp.position).addScaledVector(new T.Vector3(...dp.outward), 34.4));
    assert.ok(points[0].distanceTo(start) < .5, `starts at ${points[0].toArray()}`);
    if (socket) {
      const plug = view.cable.children.find(o => o.name === 'DisplayPort plug');
      assert.deepEqual(plug.position.toArray(), socket.position);
      const axis = new T.Vector3(0, 0, 1).applyQuaternion(plug.quaternion);
      assert.ok(axis.distanceTo(new T.Vector3(...socket.outward)) < 1e-9);
      assert.ok(points.at(-1).distanceTo(new T.Vector3(...socket.position).addScaledVector(axis, 34.4)) < .5);
    }
  });
}

test('the cable is rebuilt only when the socket changes, its old geometry disposed', () => {
  const view = createCaseMonitor(T);
  setMonitorCable(T, view, null);
  const first = pathPoints(view).tube;
  let disposed = false; first.geometry.addEventListener('dispose', () => {disposed = true;});
  setMonitorCable(T, view, null);
  assert.equal(pathPoints(view).tube, first);
  setMonitorCable(T, view, {...EXAMPLE});
  assert.notEqual(pathPoints(view).tube, first);
  assert.ok(disposed);
  const second = pathPoints(view).tube;
  setMonitorCable(T, view, {position: [...EXAMPLE.position], outward: [...EXAMPLE.outward], name: 'the same socket again'});
  assert.equal(pathPoints(view).tube, second);
});
