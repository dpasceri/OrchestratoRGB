// The Corsair 7000D AIRFLOW's model, built headless with the bundled three.js:
// its size against Corsair's, its fan and radiator places against Corsair's
// table, its cost, its named parts, and no broken numbers in any geometry.
import test from 'node:test';
import assert from 'node:assert/strict';
import { counted } from './build_work.mjs';

const assets = new URL('../ledlab/', import.meta.url);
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

test('the case builds in a blink, as a few dozen draws, at Corsair\'s size', () => {
  const {value: model, work, ms} = counted(T, () => createCase7000D(T)), {draws, triangles} = stats(model.root);
  assert.ok(draws <= 40, `draws ${draws}`);
  assert.ok(triangles <= 110000, `triangles ${triangles}`);
  // What it makes, counted (build_work.mjs): about 8.8 million numbers. And how
  // long its first build takes, as this thread's processor time: within its 1.5 s.
  assert.ok(work <= 25_000_000, `${work} numbers made`);
  assert.ok(ms < 1500, `built in ${Math.round(ms)} ms of processor time`);
  // Corsair: 550 long, 248 wide, 600 tall. The 550 includes the side panels'
  // hinges behind the back (the box of the case is 539.5); within 1 mm.
  assert.deepEqual(CASE_7000D_DIMENSIONS, {length: 550, width: 248, height: 600});
  const box = new T.Box3().setFromObject(model.root), size = box.getSize(new T.Vector3());
  assert.ok(Math.abs(size.x - 550) <= 1 && Math.abs(size.y - 600) <= 1 && Math.abs(size.z - 248) <= 1, size.toArray().join(' × '));
  assert.ok(Math.abs(box.min.x + 275) <= 1 && Math.abs(box.max.x - 275) <= 1 && Math.abs(box.min.z + 124) <= 1, 'centred on the floor');
  assert.equal(box.min.y, 0);
  assert.ok(Math.abs(CASE_7000D_BODY.front - CASE_7000D_BODY.rear - 539.5) < 1e-9);
});

test('every geometry is whole: no NaN or infinity in positions, normals or texture coordinates', () => {
  const model = createCase7000D(T);
  model.root.traverse(o => {
    if (!o.isMesh) return;
    for (const name of ['position', 'normal', 'uv']) {
      const attribute = o.geometry.attributes[name];
      if (!attribute) continue;
      assert.ok(attribute.array.every(Number.isFinite), `${o.name} ${name}`);
    }
  });
});

test('the panels a view takes off are their own named parts; the glass, the sockets and the markings are handed back', () => {
  const model = createCase7000D(T);
  const names = {glass: 'Tempered glass side panel', cable: 'Solid steel side panel', front: 'Front airflow panel', top: 'Top airflow panel', door: 'Rear compartment door'};
  for (const [key, name] of Object.entries(names)) {
    const panel = model.panels[key];
    assert.ok(panel?.isObject3D, key); assert.equal(panel.name, name); assert.ok(model.root.getObjectByName(name) === panel, `${name} is found by its name`);
    let meshes = 0; panel.traverse(o => {if (o.isMesh) meshes++;});
    assert.ok(meshes >= 1, `${key} has meshes`);
  }
  // Taking a panel off hides it and nothing else.
  const before = stats(model.root).draws;
  model.panels.glass.visible = false;
  let shown = 0; model.root.traverse(o => {if (o.isMesh) {let p = o, seen = true; while (p) {if (!p.visible) seen = false; p = p.parent;} if (seen) shown++;}});
  assert.ok(shown < before && shown > before - 4, `${shown} of ${before}`);
  const pane = [];
  model.panels.glass.traverse(o => {if (o.isMesh && o.material === model.glass) pane.push(o);});
  assert.equal(pane.length, 1);
  // The front I/O: four USB 3.0, a USB-C and the headset jack, on the top's front edge, facing up.
  assert.deepEqual(Object.keys(model.sockets).sort(), ['front-audio', 'front-usb-a-1', 'front-usb-a-2', 'front-usb-a-3', 'front-usb-a-4', 'front-usb-c']);
  for (const socket of Object.values(model.sockets)) {
    assert.deepEqual(socket.outward, [0, 1, 0]);
    assert.ok(socket.position[1] > 595 && socket.position[0] > 230 && socket.position[0] < 267, socket.name);
  }
  assert.deepEqual(FRONT_IO_7000D.map(p => p.kind), ['button', 'usb-a', 'usb-a', 'usb-a', 'usb-a', 'usb-c', 'audio', 'button']);
  assert.ok(FRONT_IO_7000D.every((p, i) => i === 0 || p.z < FRONT_IO_7000D[i - 1].z), 'from the glass side across');
  assert.ok(model.markings.some(m => m.label === '//7000D'));
});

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

test('the slots, the I/O window, the board\'s datum and the power supply\'s bay agree with each other and with ATX', () => {
  assert.equal(SLOT_COVERS_7000D.length, 8);
  for (let i = 1; i < 8; i++) assert.ok(Math.abs(SLOT_COVERS_7000D[i - 1] - SLOT_COVERS_7000D[i] - 20.32) < .011);
  assert.equal(VERTICAL_SLOTS_7000D.z.length, 3);
  // The slot plane is the floor of the pocket the I/O window and the slots are
  // set in, about 18.7 mm in from the back face (Corsair's quick start drawing
  // and the glass-off render's covers; tests/test_case_7000d_board.mjs).
  assert.ok(SLOT_PLANE_7000D - CASE_7000D_BODY.rear > 17 && SLOT_PLANE_7000D - CASE_7000D_BODY.rear < 20.5, `${SLOT_PLANE_7000D}`);
  // ATX: the board's rear edge 2.1 mm in front of the slot plane, its I/O
  // under the window, which is ATX's aperture: 2.44 mm above the board's top
  // edge, 6.25 × 1.75 in, its foot 0.15 in below the board's component face.
  assert.ok(Math.abs(ATX_DATUM_7000D.rear - SLOT_PLANE_7000D - 2.1) < 1e-9);
  assert.ok(Math.abs(IO_WINDOW_7000D.y[1] - ATX_DATUM_7000D.top - 2.44) < .01, `${IO_WINDOW_7000D.y[1] - ATX_DATUM_7000D.top}`);
  assert.ok(Math.abs(IO_WINDOW_7000D.y[1] - IO_WINDOW_7000D.y[0] - 6.25 * 25.4) < .01 && Math.abs(IO_WINDOW_7000D.z[1] - IO_WINDOW_7000D.z[0] - 1.75 * 25.4) < .01);
  assert.ok(Math.abs(ATX_DATUM_7000D.face - IO_WINDOW_7000D.z[0] - .15 * 25.4) < .01);
  assert.ok(ATX_DATUM_7000D.face > ATX_DATUM_7000D.tray && ATX_DATUM_7000D.face < IO_WINDOW_7000D.z[0] + 10);
  // A 305 mm board hangs above the PSU shroud (its top at y 149.1).
  assert.ok(ATX_DATUM_7000D.top - 305 > 149.1);
  // The power supply's bay: in the case, under the shroud, Corsair's 225 mm long.
  const {min, max} = PSU_BAY_7000D;
  assert.ok(inBody(min) && inBody(max) && max[1] < 149.1);
  assert.equal(max[0] - min[0], 225);
});

test('the inside as the glass-off render shows it: the tray, its cut-outs, the plate behind the CPU, the cover, the shroud', () => {
  const model = createCase7000D(T);
  model.root.updateMatrixWorld(true);
  // Everything but the panels a view takes off to see in (the door stays: it
  // closes the compartment behind the tray).
  const hidden = [model.panels.glass, model.panels.front, model.panels.top, model.panels.cable];
  const meshes = [];
  model.root.traverse(o => {
    if (!o.isMesh) return;
    for (let p = o; p; p = p.parent) if (hidden.includes(p)) return;
    meshes.push(o);
  });
  const ray = new T.Raycaster();
  const first = (from, dir) => {ray.set(new T.Vector3(...from), new T.Vector3(...dir).normalize()); return ray.intersectObjects(meshes, false)[0];};
  const tray = ATX_DATUM_7000D.tray;
  // Looking in from the glass side: the tray's face, a pressed panel on it,
  // the plate behind the CPU cut-out, and past the plate's edge the door.
  assert.ok(Math.abs(first([-150, 300, 300], [0, 0, -1]).point.z - tray) < .1, 'the tray between its panels');
  assert.ok(Math.abs(first([-100, 540, 300], [0, 0, -1]).point.z - (tray + .6)) < .1, 'a pressed panel at the top');
  const plate = first([-150, 400, 300], [0, 0, -1]).point.z;
  assert.ok(plate < tray - 1 && plate > tray - 3, `the plate behind the CPU cut-out at ${plate}`);
  assert.ok(first([-214, 400, 300], [0, 0, -1]).point.z < -118, 'between the cut-out\'s edge and the plate, the door');
  assert.ok(first([-50, 400, 300], [0, 0, -1]).point.z < -118, 'the cut-out\'s right part, the door');
  // The top cable cut-outs and the three along the tray's foot are open.
  for (const [x, y] of [[-190, 525], [30, 525], [-185, 153], [-108, 153], [-31, 153]]) {
    assert.ok(first([x, y, 300], [0, 0, -1]).point.z < tray - 1, `open at ${x}, ${y}`);
  }
  // The cable cover: its face off the tray, its fold slanting back, its face on the tray.
  assert.ok(Math.abs(first([60, 300, 300], [0, 0, -1]).point.z + 59) < .1);
  const fold = first([115, 300, 300], [0, 0, -1]).point.z;
  assert.ok(fold < -60 && fold > tray, `the fold at ${fold}`);
  assert.ok(Math.abs(first([170, 300, 300], [0, 0, -1]).point.z - (tray + 1)) < .1);
  // The shroud's top at 149.1: steel over the PSU, its vent, open over the
  // front part; its face at z 99.5.
  assert.ok(Math.abs(first([-100, 400, 90], [0, -1, 0]).point.y - 149.1) < .5, 'the shroud top');
  assert.ok(first([190, 400, 30], [0, -1, 0]).point.y < 140, 'open over the front part');
  assert.ok(Math.abs(first([0, 100, 300], [0, 0, -1]).point.z - 99.5) < .1, 'the shroud\'s face');
  // The standoffs stand 6.35 mm off the tray, under the ATX board's face; a
  // hole for another board (a lobe of the big panel) has a low ring, no standoff.
  const standoff = first([...STANDOFFS_7000D.H.map((c, i) => c + [2, 0][i]), 300], [0, 0, -1]).point.z;
  assert.ok(Math.abs(standoff - (tray + 6.35)) < .1 && standoff < ATX_DATUM_7000D.face, `a standoff's top at ${standoff}`);
  const ring = first([-110.3 + 3, 288.1, 300], [0, 0, -1]).point.z;
  assert.ok(ring > tray + 1 && ring < tray + 2, `the ring round a lobe's hole at ${ring}`);
  // Behind the tray the compartment's steel is darker than the tray's, as the
  // renders show it through the CPU cut-out and the cable side's vent.
  const shade = first([-214, 400, 300], [0, 0, -1]).object.material.color.getHSL({}).l;
  const steel = first([-150, 300, 300], [0, 0, -1]).object.material.color.getHSL({}).l;
  assert.ok(shade < steel, `${shade} < ${steel}`);
});

test('with cableCover false the cable cover is off, as Corsair has it for fans on the tray: its places show the tray and the opening behind', () => {
  const on = createCase7000D(T), off = createCase7000D(T, {cableCover: false});
  // Looking in from the glass side, past everything a view takes off to see in.
  const first = (model, from) => {
    model.root.updateMatrixWorld(true);
    const hidden = [model.panels.glass, model.panels.front, model.panels.top, model.panels.cable], meshes = [];
    model.root.traverse(o => {
      if (!o.isMesh) return;
      for (let p = o; p; p = p.parent) if (hidden.includes(p)) return;
      meshes.push(o);
    });
    return new T.Raycaster(new T.Vector3(...from), new T.Vector3(0, 0, -1)).intersectObjects(meshes, false)[0];
  };
  const tray = ATX_DATUM_7000D.tray;
  // Where the cover's face stood off the tray, the tray itself.
  assert.ok(Math.abs(first(on, [60, 300, 300]).point.z + 59) < .1, 'the cover\'s face, with it on');
  assert.ok(Math.abs(first(off, [60, 300, 300]).point.z - tray) < .1, 'the tray, with it off');
  // Where its fold and its face on the tray were, the opening the tray's fans
  // breathe through: open past the tray, through the bracket's window, where
  // the four 120s of Corsair's table stand.
  for (const [x, y] of [[115, 300], [170, 250], [170, 370], [170, 480], [CASE_7000D_MOUNTS.tray.fans[120][1][0], CASE_7000D_MOUNTS.tray.fans[120][1][1]]]) {
    assert.ok(first(on, [x, y, 300]).point.z > tray - .1, `covered at ${x}, ${y} with it on`);
    const hit = first(off, [x, y, 300]);
    assert.ok(!hit || hit.point.z < tray - 3, `open at ${x}, ${y} with it off (${hit?.object.name} at ${hit?.point.z})`);
  }
  // Its print goes with it, and only that.
  const gone = on.markings.filter(m => !off.markings.some(k => k.label === m.label && k.position.every((n, i) => n === m.position[i])));
  assert.deepEqual(gone.map(m => [m.label, m.position]), [['CORSAIR', [57.8, 173.1, -58.9]]]);
  assert.equal(off.markings.length, on.markings.length - 1);
});

test("every vent is Corsair's triangle pattern: a hole in every cell, steel on every web and crossing, repeating", () => {
  for (const [name, spec] of Object.entries(TRIANGLE_MESHES_7000D)) {
    const {d, a} = spec, at = (U, V) => triangleHoleDistance(spec, U, V);
    // The two cells beside a web's crossing at the origin: their centres are holes.
    assert.ok(at(d / 3, a / 2) < 0 && at(2 * d / 3, 0) < 0, `${name}: holes at the cells' centres`);
    // Crossings and the middles of webs are steel.
    for (const [U, V] of [[0, 0], [0, a], [d, a / 2], [0, a / 2], [d / 2, a / 4]]) assert.ok(at(U, V) > 0, `${name}: steel at ${U}, ${V}`);
    // It repeats by a web's crossings along both lattice directions.
    for (const [U, V] of [[1.3, .7], [d * .6, a * .2], [d * 1.7, a * .9]]) {
      assert.ok(Math.abs(at(U, V) - at(U + 2 * d, V)) < 1e-9 && Math.abs(at(U, V) - at(U, V + a)) < 1e-9 && Math.abs(at(U, V) - at(U + d, V + a / 2)) < 1e-9, `${name} repeats`);
    }
  }
  // The measured pitches: the front and top 10.37 mm between webs, the cable
  // side 13.56, the rear 7.25.
  assert.deepEqual(['front', 'top', 'side', 'rear'].map(n => TRIANGLE_MESHES_7000D[n].d), [10.369, 10.369, 13.56, 7.25]);
});

test('a line of sight through the glass, the front mesh or the cable side\'s vent is clear; one through solid steel is not', () => {
  const inside = new T.Vector3(150, 300, -40);
  assert.equal(case7000DSeeThrough(new T.Vector3(1500, 300, -40), inside), true);
  assert.equal(case7000DSeeThrough(new T.Vector3(150, 300, 1500), inside), true);
  assert.equal(case7000DSeeThrough(new T.Vector3(150, 300, -1500), inside), true);
  assert.equal(case7000DSeeThrough(new T.Vector3(-100, 300, -1500), new T.Vector3(-100, 300, 0)), false);
  assert.equal(case7000DSeeThrough(new T.Vector3(1500, 580, 0), new T.Vector3(200, 580, 0)), false, 'the front\'s solid top margin');
  assert.equal(case7000DSeeThrough(new T.Vector3(0, 300, 0), inside), true, 'from inside');
});
