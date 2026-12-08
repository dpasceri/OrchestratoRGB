// The HX1200i SHIFT power supply's model, built headless with the bundled
// three.js: its size against Corsair's, its faces, sockets and ports where the
// photographs put them, its grilles' Ys, its printed words drawn by the module
// itself, its cost, no lights, and pure geometry. No browser, network or
// household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import {counted} from './build_work.mjs';
import {readFileSync} from 'node:fs';

const assets = new URL('../ledlab/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const psu = await import(new URL('case-psu-hx1200i.js', assets));
const {createHX1200iShift, HX1200I_SHIFT_DIMENSIONS: SIZE, HX1200I_SHIFT_FRAME: FRAME, HX1200I_SHIFT_HOLES: HOLES, HX1200I_SHIFT_INFO: INFO} = psu;

const {value: built, work, ms} = counted(T, () => createHX1200iShift(T));
built.root.updateMatrixWorld(true);
const meshes = [];
built.root.traverse(o => {if (o.isMesh) meshes.push(o);});
const named = name => meshes.find(m => m.name === `HX1200i SHIFT · ${name}`);
const near = (a, b, tolerance, what) => assert.ok(Math.abs(a - b) <= tolerance, `${what}: ${a} against ${b} ± ${tolerance}`);
// Every vertex of the meshes `keep` accepts, in the supply's frame.
function* vertices(keep = () => true) {
  const v = new T.Vector3();
  for (const mesh of meshes) {
    if (!keep(mesh)) continue;
    const p = mesh.geometry.attributes.position;
    for (let i = 0; i < p.count; i++) yield v.fromBufferAttribute(p, i).applyMatrix4(mesh.matrixWorld);
  }
}
const ray = new T.Raycaster();
const first = (from, dir) => {ray.set(new T.Vector3(...from), new T.Vector3(...dir).normalize()); return ray.intersectObjects(meshes, false)[0];};

test('it builds in well under a second, as seven draws and under 16,000 triangles, every number finite', () => {
  // What it makes, counted (build_work.mjs): about 6.2 million numbers. And how
  // long its first build takes, as this thread's processor time: within its 1.5 s.
  assert.ok(work <= 23_000_000, `${work} numbers made`);
  assert.ok(ms < 1500, `built in ${Math.round(ms)} ms of processor time`);
  const triangles = meshes.reduce((n, m) => n + (m.geometry.index ? m.geometry.index.count : m.geometry.attributes.position.count) / 3, 0);
  assert.ok(meshes.length <= 7, `${meshes.length} draws`);
  // About 5,000 of them are its words, drawn as strokes in the steel's batch
  // (no page prints them); the rest is the box, its parts and the fan.
  assert.ok(triangles <= 16000, `${triangles} triangles`);
  for (const mesh of meshes) for (const [name, a] of Object.entries(mesh.geometry.attributes)) assert.ok(a.array.every(Number.isFinite), `${mesh.name}: ${name}`);
  assert.deepEqual(Object.keys(INFO).sort(), ['about', 'kind', 'model']);
});

test("its box is Corsair's 200 x 150 x 86 mm, fan down, centred on its own origin", () => {
  assert.deepEqual({...SIZE}, {length: 200, width: 150, height: 86});
  assert.deepEqual({...FRAME}, {back: -100, front: 100, fan: -43, top: 43, label: 75, shift: -75});
  // Each face where Corsair's size puts it: a ray at a plain spot meets it there.
  for (const [from, dir, axis, at, what] of [[[90, -200, 0], [0, 1, 0], 'y', -43, 'the fan face'], [[0, 200, 0], [0, -1, 0], 'y', 43, 'the top'],
    [[-80, 20, 200], [0, 0, -1], 'z', 75, 'the label side'], [[-90, 10, -200], [0, 0, 1], 'z', -75, 'the SHIFT side'],
    [[-200, 0, -74], [1, 0, 0], 'x', -100, 'the back'], [[200, 40, 0], [-1, 0, 0], 'x', 100, 'the label\'s end']]) {
    near(first(from, dir).point[axis], at, .01, what);
  }
  // Only the inlet's flange, the rocker and screw heads stand off the box, none by more than 4 mm.
  const all = new T.Box3().setFromObject(built.root);
  assert.ok(all.min.x > -104 && all.max.x < 102 && all.min.y > -43.5 && all.max.y < 43.1 && all.min.z > -76.5 && all.max.z < 75.1, `${all.min.toArray()} ${all.max.toArray()}`);
  // The cross-section's chamfers, measured on both ends' outlines: the side faces stop 6.4 mm above the fan face and 5.35 mm under the top.
  let low = Infinity, high = -Infinity;
  for (const v of vertices(m => m === named('Powder-coated steel'))) if (Math.abs(v.z - 75) < 1e-3) {low = Math.min(low, v.y); high = Math.max(high, v.y);}
  near(low, -43 + 6.4, .01, 'the label side\'s foot'); near(high, 43 - 5.35, .01, 'the label side\'s top');
});

test('eleven SHIFT sockets face the -Z side, the 12V-2x6 nearest the ports, with Corsair\'s Type 5 pin counts', () => {
  const {sockets} = built;
  assert.deepEqual(sockets.map(s => s.kind), ['12V-2x6', 'PCIe 8-pin', 'PCIe 8-pin', 'ATX 18-pin', 'ATX 10-pin', 'SATA/PATA 6-pin', 'EPS 8-pin', 'EPS 8-pin',
    'SATA/PATA 6-pin', 'SATA/PATA 6-pin', 'SATA/PATA 6-pin']);
  assert.deepEqual(sockets.map(s => s.pins), [16, 8, 8, 18, 10, 6, 8, 8, 6, 6, 6]);
  for (const s of sockets) {
    assert.deepEqual(s.outward, [0, 0, -1]);
    assert.ok(Math.abs(s.position[2] + 72.8) < 1e-9, `${s.name}: its housing's face 2.2 mm in from the -Z side`);
    assert.ok(Math.abs(s.position[0]) < 75 && Math.abs(s.position[1]) < 30, `${s.name} within the printed boxes`);
  }
  // From the ports' end: the 12V-2x6, then the PCIe pair, the motherboard's, the SATA/PATA, the CPUs.
  const x = name => sockets.find(s => s.name === name).position[0];
  assert.ok(x('12V-2x6') > x('PCIe 1') && x('PCIe 1') > x('Motherboard 18-pin') && x('Motherboard 18-pin') > x('Motherboard 10-pin') && x('Motherboard 10-pin') > x('CPU 1')
    && x('CPU 1') > x('CPU 2'), 'in the photographs\' order');
  // A ray at a socket from the -Z side meets its housing, sunk 2.2 mm.
  for (const s of sockets) {
    const hit = first([s.position[0], s.position[1], -200], [0, 0, 1]);
    assert.ok(hit && hit.point.z > -73 && hit.point.z < -72.7, `${s.name} at ${hit?.point.z}`);
  }
});

test('the iCUE LINK ports, USB-C and fan-speed socket are on the label\'s end by the sockets\' side; the AC inlet on the back', () => {
  const ports = Object.fromEntries(built.ports.map(p => [p.name, p]));
  assert.deepEqual(Object.keys(ports), ['iCUE LINK 1', 'iCUE LINK 2', 'USB-C', 'Fan speed', 'AC inlet']);
  for (const name of ['iCUE LINK 1', 'iCUE LINK 2', 'USB-C', 'Fan speed']) {
    const p = ports[name];
    assert.equal(p.position[0], 100); assert.deepEqual(p.outward, [1, 0, 0]);
    assert.ok(p.position[2] < -50 && p.position[2] > -72, `${name} toward the SHIFT side at z ${p.position[2]}`);
  }
  assert.ok(ports['iCUE LINK 1'].position[1] > ports['iCUE LINK 2'].position[1] && ports['iCUE LINK 2'].position[1] > ports['USB-C'].position[1], 'two LINK ports over the USB-C');
  const inlet = ports['AC inlet'];
  assert.equal(inlet.position[0], -100); assert.deepEqual(inlet.outward, [-1, 0, 0]);
  assert.ok(inlet.position[2] > 40 && inlet.position[2] < 56, `the inlet toward the label side at z ${inlet.position[2]}`);
  // Behind the inlet's opening its earth pin; beside it the rocker stands out of the back.
  const pin = first([-150, -6.5, 49], [1, 0, 0]);
  assert.ok(pin && pin.object === named('Metal') && pin.point.x > -100 && pin.point.x < -96, `the earth pin at ${pin?.point.x}`);
  const opening = first([-150, 3, 42], [1, 0, 0]);
  assert.ok(opening && opening.point.x > -95, `the inlet's opening is a hole 8 mm deep: ${opening?.point.x}`);
  const rocker = first([-150, -5, 23], [1, 0, 0]);
  assert.ok(rocker && rocker.point.x < -103, `the rocker at ${rocker?.point.x}`);
});

test("the back's holes are ATX's: 6 mm in from the edges, 138 by 74 mm apart", () => {
  const corners = HOLES.slice(0, 4);
  assert.deepEqual(corners.map(([z, y]) => [Math.abs(z), Math.abs(y)]), [[69, 37], [69, 37], [69, 37], [69, 37]]);
  assert.equal(75 - 69, 6); assert.equal(43 - 37, 6);
  assert.deepEqual(HOLES.slice(4).map(p => [...p]), [[69, 27], [-45, 37]]);
});

test('the grille and the back vent are holes through the steel: whole Ys, stopping short at the field\'s edge', () => {
  const grille = named('Fan grille'), vent = named('Back vent');
  for (const mesh of [grille, vent]) {
    assert.ok(mesh.material.alphaMap && mesh.material.alphaTest === .5 && mesh.material.alphaToCoverage, `${mesh.name} is cut by its alpha`);
    assert.ok(mesh.material.normalMap, `${mesh.name} has pressed rims`);
  }
  // Read the grille's alpha at a few places on the fan face (u = x, v = z).
  const alphaAt = (mesh, rect, u, v) => {
    const {image: {data, width, height}} = mesh.material.alphaMap, [u0, u1, v0, v1] = rect;
    const i = Math.floor((u - u0) / (u1 - u0) * width), j = Math.floor((v - v0) / (v1 - v0) * height);
    return data[(j * width + i) * 4];
  };
  const g = new T.Box3().setFromObject(grille), rect = [g.min.x, g.max.x, g.min.z, g.max.z];
  assert.ok(alphaAt(grille, rect, .75, 0) < 60, 'a Y\'s middle is a hole (the lattice fitted on the photograph)');
  assert.ok(alphaAt(grille, rect, .75 - 2.875, 9.75) > 200 || alphaAt(grille, rect, .75 + 2.875, 4.875) > 200, 'steel between the Ys');
  assert.ok(alphaAt(grille, rect, -63.25, 62.25) > 250, 'steel round a fan screw');
  assert.ok(alphaAt(grille, rect, -60, .85) > 250, 'steel under CORSAIR');
  assert.ok(alphaAt(grille, rect, rect[0] + .3, 0) > 250 && alphaAt(grille, rect, 0, rect[3] - .3) > 250, 'steel at the field\'s edge');
  // Over the fan the grille is about half open, as the photograph's is.
  let open = 0, n = 0;
  for (let x = -55; x <= 55; x += .7) for (let z = -55; z <= 55; z += .7) {n++; if (alphaAt(grille, rect, x, z) < 128) open++;}
  assert.ok(open / n > .38 && open / n < .62, `${(open / n).toFixed(2)} of the grille open over the fan`);
  // The vent's plane has the inlet's opening cut through it, and Ys only round it.
  const b = new T.Box3().setFromObject(vent), vrect = [b.min.z, b.max.z, b.min.y, b.max.y];
  assert.ok(alphaAt(vent, vrect, 5.75, .75) < 60, 'a Y in the vent');
  assert.ok(alphaAt(vent, vrect, 22, -2) > 250 && alphaAt(vent, vrect, 60, 0) > 250, 'no Ys round the rocker and beside the inlet');
});

test('the fan is a 140 mm rotor behind the grille, 1 mm toward the back, turning about the vertical', () => {
  const {fan, rotor} = built;
  assert.ok(fan.isObject3D && rotor.parent === fan && fan.parent === built.root);
  near(fan.position.x, -1, 1e-9, 'fan across'); near(fan.position.z, 0, 1e-9, 'fan along'); assert.ok(fan.position.y > -43 && fan.position.y < -40);
  const r = new T.Box3().setFromObject(rotor).getSize(new T.Vector3());
  assert.ok(r.x > 130 && r.x < 140 && r.z > 130 && r.z < 140, `rotor ${r.toArray()}`);
  assert.ok(rotor.children.some(c => c.isMesh));
});

test('it has no lights and draws every word the photographs show, none left for a page to print', () => {
  assert.deepEqual([...built.lights], []);
  for (const mesh of meshes) {
    const e = mesh.material.emissive;
    assert.ok(!e || (e.r === 0 && e.g === 0 && e.b === 0), `${mesh.name} glows`);
  }
  assert.deepEqual([...built.markings], []);
  // A line of rays across a word meets its strokes: print of the given colour,
  // standing just off the face, for about the given share of the line.
  const colour = hit => {const c = hit.object.geometry.attributes.color; return c && [c.getX(hit.face.a), c.getY(hit.face.a), c.getZ(hit.face.a)];};
  const share = (from, to, steps, dir, isPrint, off) => {
    let hits = 0;
    for (let k = 0; k <= steps; k++) {
      const p = from.map((a, i) => a + (to[i] - a) * k / steps), hit = first(p, dir);
      if (hit && off(hit.point) && isPrint(colour(hit))) hits++;
    }
    return hits / (steps + 1);
  };
  const grey = c => c && c[0] > .25 && c[0] < .6, white = c => c && c[0] > .7, ink = c => c && c[0] < .02 && c[1] < .02;
  // The SHIFT side: MOTHERBOARD over the boxes (u -32.8 to -9.1) and the warning line (u -57.4 to 57.4), in the boxes' grey.
  for (const [u0, u1, v, what] of [[-32.6, -9.3, 29.95, 'MOTHERBOARD'], [-57, 57, -25.9, 'the warning line'], [5.2, 22.9, -16.32, 'SATA / PATA']]) {
    const k = share([-u0, v, -200], [-u1, v, -200], 300, [0, 0, 1], grey, p => p.z < -75.02 && p.z > -75.1);
    assert.ok(k > .15 && k < .7, `${what}: ${k.toFixed(2)} of the line is print`);
  }
  // The label: the part number's line in black on the white label (u -47.8 to -18.8, v 18.28).
  const label = share([100.5 + 50, 18.28, 47.8], [100.5 + 50, 18.28, 18.8], 300, [-1, 0, 0], ink, p => p.x > 100.1 && p.x < 100.3);
  assert.ok(label > .15 && label < .7, `the part number: ${label.toFixed(2)}`);
  // The back: // HX1200i under the rocker, in white (u 15.6 to 30.4, v -17.8).
  const back = share([-150, -17.8, 15.6], [-150, -17.8, 30.4], 200, [1, 0, 0], white, p => p.x < -100 && p.x > -100.1);
  assert.ok(back > .15 && back < .75, `// HX1200i: ${back.toFixed(2)}`);
  // CORSAIR and HX1200i are traced outlines in white on the +Z side: a line of rays through each meets white print.
  for (const [x0, x1, y, k] of [[-78, -45, -5.24, .2], [0, 78, -5, .25]]) {
    const got = share([x0, y, 200], [x1, y, 200], Math.round((x1 - x0) * 4), [0, 0, -1], white, p => p.z > 75);
    assert.ok(got > k, `${got.toFixed(2)} of the line from ${x0} to ${x1} is print`);
  }
});

test("the vent's Ys at its edge are whole or more than half an arm, as pressed; the top's pattern stops 5 mm short of its long edges", () => {
  const map = mesh => mesh.material.alphaMap ?? mesh.material.normalMap;
  const read = (mesh, rect, u, v, channel = 0) => {
    const {image: {data, width, height}} = map(mesh), [u0, u1, v0, v1] = rect;
    return data[(Math.floor((v - v0) / (v1 - v0) * height) * width + Math.floor((u - u0) / (u1 - u0) * width)) * 4 + channel];
  };
  // Down the vent's left edge, outside its whole Ys' round ends, the steel is unbroken.
  const vent = named('Back vent'), b = new T.Box3().setFromObject(vent), vrect = [b.min.z, b.max.z, b.min.y, b.max.y];
  for (let v = -28; v <= 38; v += .1) assert.ok(read(vent, vrect, -72, v) > 128, `a stub at the vent's left edge, v ${v.toFixed(1)}`);
  // The top: its pattern's dips (the normal map off flat) run out 65.3 mm each side of the middle; flat steel beyond.
  const top = named('Pressed top'), t = new T.Box3().setFromObject(top), trect = [t.min.x, t.max.x, -t.max.z, -t.min.z];
  near(t.max.z, 65.3, .01, 'the field\'s edge'); near(t.min.x, -88.8, .01, 'its back end'); near(t.max.x, 85.6, .01, 'its label end');
  let dips = 0;
  for (let u = -85; u < 82; u += .5) for (const v of [-64, 64]) if (read(top, trect, u, v, 2) < 250) dips++;
  assert.ok(dips > 20, `the pattern reaches its edge: ${dips}`);
});

test('the module is pure geometry', () => {
  const source = readFileSync(new URL('case-psu-hx1200i.js', assets), 'utf8');
  assert.doesNotMatch(source, /\b(document|window|navigator|globalThis|localStorage|sessionStorage|indexedDB)\s*[.[]|\b(fetch|XMLHttpRequest|WebSocket|EventSource)\s*\(/);
  assert.deepEqual([...source.matchAll(/^import .* from '(.*)';$/gm)].map(m => m[1]), ['./case-model.js']);
});
