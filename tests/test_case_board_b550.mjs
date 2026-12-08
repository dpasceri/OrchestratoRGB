// The MSI MAG B550 TOMAHAWK MAX WIFI's model, built headless with the bundled
// three.js: its size and holes against ATX and MSI's figures, its frame and
// datum, the rear I/O, the slots, the retention brackets and the I/O cover as
// MSI's renders put them, the board without its brackets, its lettering and
// small parts, the dark lit parts, its cost. No browser, network or household
// data.
import test from 'node:test';
import assert from 'node:assert/strict';
import {counted} from './build_work.mjs';
import {readFileSync} from 'node:fs';

const assets = new URL('../ledlab/', import.meta.url);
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

test('it builds quickly and is no more than 16 draws and 45,000 triangles', () => {
  // Nine batched materials and five lit parts; most triangles are the small parts and the lettering.
  const count = meshes.reduce((n, m) => n + (m.geometry.index ? m.geometry.index.count : m.geometry.attributes.position.count) / 3, 0);
  assert.ok(meshes.length <= 16, `${meshes.length} draws`);
  assert.ok(count <= 45000, `${count} triangles`);
  // What it makes, counted (build_work.mjs): about 2.7 million numbers. And how
  // long its first build takes, as this thread's processor time: within its 1.5 s.
  assert.ok(work <= 20_000_000, `${work} numbers made`);
  assert.ok(ms < 1500, `built in ${Math.round(ms)} ms of processor time`);
});

test('no geometry holds a NaN or an infinity', () => {
  for (const mesh of meshes) for (const name of ['position', 'normal']) {
    const a = mesh.geometry.attributes[name];
    assert.ok(a, `${mesh.name} has ${name}s`);
    assert.ok(a.array.every(Number.isFinite), `${mesh.name}: ${name}`);
  }
});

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

test("its nine holes are ATX's A, C, F, G, H, J, K, L and M, cut through the PCB", () => {
  // ATX 2.2 Figure 3, from the datum hole A: 0.4 in from the rear edge, 0.65 in from the bottom edge.
  const datum = [0.4 * inch, SIZE.height - .65 * inch];
  const fromDatum = {A: [0, 0], C: [0, 4.9], F: [.9, 11.1], G: [6.1, 0], H: [6.1, 4.9], J: [6.1, 11.1], K: [8.95, 0], L: [8.95, 4.9], M: [8.95, 11.1]};
  assert.deepEqual(Object.keys(HOLES).sort(), Object.keys(fromDatum).sort());
  for (const [name, [du, up]] of Object.entries(fromDatum)) {
    const [u, v] = HOLES[name];
    assert.ok(Math.abs(u - (datum[0] + du * inch)) < .01 && Math.abs(v - (datum[1] - up * inch)) < .01, `${name} at ${u}, ${v}`);
  }
  assert.ok(Math.abs(B550_HOLE_DIAMETER - .156 * inch) < .01);
  // Each one is a hole in the PCB: no PCB vertex lies inside its circle.
  for (const [name, [u, v]] of Object.entries(HOLES)) {
    let inside = 0;
    for (const p of vertices([pcb])) if (p.z < -.01 && Math.hypot(p.x - u, -p.y - v) < B550_HOLE_DIAMETER / 2 - .05) inside++;
    assert.equal(inside, 0, `${name} is open`);
  }
  // The returned holes are their centres on the PCB's back, in the frame given.
  for (const [name, [u, v]] of Object.entries(HOLES)) assert.deepEqual(built.holes[name], [u, -v, -SIZE.pcb]);
  // Each is open from above for its screw: no part covers it (a small part
  // read on a hole's plating would cap five of them), and none stands on
  // its plated ring and vias, out to 4.4 mm.
  const ray = new T.Raycaster();
  for (const [name, [u, v]] of Object.entries(HOLES)) {
    for (let du = -1.8; du <= 1.8; du += .3) for (let dv = -1.8; dv <= 1.8; dv += .3) {
      if (Math.hypot(du, dv) > 1.85) continue;
      ray.set(new T.Vector3(u + du, -(v + dv), 5), new T.Vector3(0, 0, -1));
      assert.equal(ray.intersectObjects(meshes, false).length, 0, `hole ${name} is covered at ${du.toFixed(1)}, ${dv.toFixed(1)}`);
    }
    const near = triangles(['Plastic']).filter(t => t.some(([pu, pv, h]) => h > .3 && h < .9 && Math.hypot(pu - u, pv - v) < 4.4));
    assert.equal(near.length, 0, `${near.length} small-part faces on hole ${name}'s ring`);
  }
});

test('a datum stands it in a case without guesswork', () => {
  const datum = {rear: -261.4, top: 481.9, face: -77.05};
  const placed = createB550Tomahawk(T, {datum});
  placed.root.updateMatrixWorld(true);
  b550Point(datum, 10, 20, 3).forEach((c, i) => assert.ok(Math.abs(c - [-251.4, 461.9, -74.05][i]) < 1e-9));
  for (const [name, [u, v]] of Object.entries(HOLES)) assert.deepEqual(placed.holes[name], b550Point(datum, u, v, -SIZE.pcb));
  const a = new T.Box3().setFromObject(built.root), b = new T.Box3().setFromObject(placed.root);
  const shift = [datum.rear, datum.top, datum.face];
  for (const [i, k] of ['x', 'y', 'z'].entries()) {
    assert.ok(Math.abs(b.min[k] - a.min[k] - shift[i]) < 1e-3 && Math.abs(b.max[k] - a.max[k] - shift[i]) < 1e-3, `${k} moves by the datum`);
  }
  for (const [id, s] of Object.entries(placed.sockets)) {
    const alone = built.sockets[id].position;
    s.position.forEach((c, i) => assert.ok(Math.abs(c - alone[i] - shift[i]) < 1e-9, `${id} moves with it`));
  }
});

test("the I/O shield fills ATX's aperture, the connectors' faces where ATX puts them", () => {
  // Figure 3: the aperture is 6.25 in long from 5.196 in above the datum hole;
  // Figure 4: 1.75 in high, its foot 0.15 in below the board's top (its component face).
  const datumV = SIZE.height - .65 * inch;
  assert.ok(Math.abs(SHIELD.v[1] - (datumV - 5.196 * inch)) < .01 && Math.abs(SHIELD.v[1] - SHIELD.v[0] - 6.25 * inch) < .01, `v ${SHIELD.v}`);
  assert.ok(Math.abs(SHIELD.h[0] + .15 * inch) < .01 && Math.abs(SHIELD.h[1] - SHIELD.h[0] - 1.75 * inch) < .01, `h ${SHIELD.h}`);
  const plate = meshes.find(m => m.material.name === 'I/O shield'), box = new T.Box3();
  for (const v of vertices([plate])) box.expandByPoint(v);
  assert.ok(Math.abs(box.min.x - SHIELD.face) < .15, `plate face ${box.min.x}`);
  assert.ok(-box.max.y >= SHIELD.v[0] - .01 && -box.min.y <= SHIELD.v[1] + .01 && box.min.z >= SHIELD.h[0] - .01 && box.max.z <= SHIELD.h[1] + .01, 'within the aperture');
  // Every socket sits on the shield's face, inside the aperture, facing out of the case.
  const ids = Object.keys(built.sockets);
  assert.equal(new Set(ids).size, ids.length);
  for (const [id, s] of Object.entries(built.sockets)) {
    const [x, y, z] = s.position;
    assert.ok(Math.abs(x - SHIELD.face) < 1, `${id} on the face: ${x}`);
    assert.ok(-y > SHIELD.v[0] && -y < SHIELD.v[1] && z > SHIELD.h[0] && z < SHIELD.h[1], `${id} in the aperture`);
    assert.deepEqual(s.outward, [-1, 0, 0]);
    assert.ok(typeof s.name === 'string' && s.name.startsWith('the '), `${id} is named`);
  }
  // Its bright flange reaches about 2 mm round the aperture, as MSI's rear picture shows it.
  let flange = 0;
  for (const v of vertices(meshes.filter(m => m.material.name === 'Metal'))) if (v.x > SHIELD.face && v.x < SHIELD.face + 2 && -v.y < SHIELD.v[0] - 1.5) flange++;
  assert.ok(flange > 0, 'a flange beyond the aperture');
});

test("the rear panel is MSI's list, in MSI's order along the board", () => {
  const count = kind => Object.values(built.sockets).filter(s => s.kind === kind).length;
  // Manual, Back Panel Connectors: Flash BIOS button, PS/2, 2 USB 2.0, DisplayPort, HDMI, LAN,
  // 2 USB 3.2 Gen 1, USB 3.2 Gen 2 A and C, 2 Wi-Fi antennas, 5 audio jacks, optical S/PDIF.
  assert.deepEqual([count('button'), count('ps2'), count('usb-a'), count('dp'), count('hdmi'), count('rj45'), count('usb-c'), count('sma'), count('audio'), count('spdif')],
    [1, 1, 5, 1, 1, 1, 1, 2, 5, 1]);
  const along = id => -built.sockets[id].position[1];
  const order = ['flash-bios', 'ps2', 'dp', 'lan', 'usb10g-a', 'wifi-1', 'audio-cs', 'audio-in'];
  for (let i = 1; i < order.length; i++) assert.ok(along(order[i]) > along(order[i - 1]), `${order[i]} after ${order[i - 1]}`);
  // The two Wi-Fi sockets stand out through the shield, as SMA sockets do.
  let out = Infinity;
  for (const m of meshes) if (m.material.name === 'Metal') for (const v of vertices([m])) if (-v.y > 110 && -v.y < 124) out = Math.min(out, v.x);
  assert.ok(out < SHIELD.face - 8, `antenna sockets reach ${out}`);
});

test("the slots and the socket are where MSI's layout and renders put them", () => {
  // Four DIMM slots, A1 nearest the processor, 9.15 mm apart (the layout page).
  const dimms = Object.values(B550_DIMM_SLOTS);
  assert.deepEqual(Object.keys(B550_DIMM_SLOTS), ['DIMMA1', 'DIMMA2', 'DIMMB1', 'DIMMB2']);
  dimms.forEach((u, i) => {if (i) assert.ok(Math.abs(u - dimms[i - 1] - 9.15) < .1, `pitch ${u - dimms[i - 1]}`);});
  assert.ok(B550_DIMM_RUN[1] - B550_DIMM_RUN[0] > 135, 'a DIMM slot is about 142 mm long');
  // MSI: 53.8 mm from the processor's centre to the nearest DIMM slot (its edge, 3.5 mm from its centre line).
  assert.ok(Math.abs(B550_DIMM_SLOTS.DIMMA1 - 3.5 - B550_SOCKET.u - 53.8) < .25, `${B550_DIMM_SLOTS.DIMMA1 - 3.5 - B550_SOCKET.u}`);
  // PCIe at ATX slot positions 2, 4, 5 and 7: 0.8 in apart, PCI_E1 where both straight-down views put its armour.
  const [e1, e2, e3, e4] = Object.values(B550_PCIE_SLOTS);
  assert.deepEqual(Object.keys(B550_PCIE_SLOTS), ['PCI_E1', 'PCI_E2', 'PCI_E3', 'PCI_E4']);
  assert.ok(Math.abs(e1 - 183) < .2, `PCI_E1 at ${e1}`);
  for (const [a, b, n] of [[e1, e2, 2], [e2, e3, 1], [e3, e4, 2], [e1, e4, 5]]) assert.ok(Math.abs(b - a - n * .8 * inch) < .05, `${b - a} for ${n} slots`);
  // The armoured slot is the first: steel on PCI_E1's sides only.
  const steel = meshes.find(m => m.material.name === 'Metal');
  let near1 = 0, near3 = 0;
  for (const v of vertices([steel])) if (v.x > 40 && v.x < 135 && v.z > 10.5 && v.z < 12) {if (Math.abs(-v.y - e1) < 4.5) near1++; if (Math.abs(-v.y - e3) < 4.5) near3++;}
  assert.ok(near1 > 0 && near3 === 0, `steel on PCI_E1 ${near1}, on PCI_E3 ${near3}`);
});

test("the AM4 retention brackets stand on AM4's 54 × 90 mm screws, where MSI's renders put them", () => {
  const {u, v, du, dv, head} = B550_RETENTION;
  assert.deepEqual([du * 2, dv * 2], [54, 90]);
  // The screws' centre: within a millimetre of the socket's.
  assert.ok(Math.hypot(u - B550_SOCKET.u, v - B550_SOCKET.v) < 1, `${u}, ${v}`);
  // A chrome head over each screw, its top at the triangulated height; the gloss black bracket under it.
  for (const [su, sv] of [[u - du, v - dv], [u + du, v - dv], [u - du, v + dv], [u + du, v + dv]]) {
    assert.ok(Math.abs(topAt(['Metal'], su + 1.2, sv + 1.2) - head) < .3, `head at ${su}, ${sv}`);
    assert.ok(topAt(['Gloss plastic'], su + 4.2, sv) > 8, `boss at ${su}, ${sv}`);
  }
  // Each bracket's body dips between its screws (the saddle) and its base plate reaches toward the socket.
  for (const s of [-1, 1]) {
    const mid = heightAt(['Gloss plastic'], u + 12, v + s * dv), end = heightAt(['Gloss plastic'], u + 23, v + s * dv);
    assert.ok(mid > 4.5 && mid < end - 1.5, `saddle ${mid} below ${end}`);
    assert.ok(Math.abs(topAt(['Gloss plastic'], u + 15, v + s * (dv - 9)) - 2.4) < .01, 'the base plate');
  }
});

test("brackets: false leaves the two retention brackets and their screws out and nothing else, as a cooler with its own bracket has them off; alone the board keeps them", () => {
  const triangleCount = root => {
    const counts = {};
    root.traverse(o => {if (o.isMesh) counts[o.material.name] = (o.geometry.index ? o.geometry.index.count : o.geometry.attributes.position.count) / 3;});
    return counts;
  };
  const shapes = root => {const out = []; root.traverse(o => {if (o.isMesh) out.push([o.name, [...o.geometry.attributes.position.array]]);}); return out;};
  assert.deepEqual(shapes(createB550Tomahawk(T, {brackets: true}).root), shapes(built.root), 'the board alone has them');
  const bare = createB550Tomahawk(T, {brackets: false}), alone = triangleCount(built.root), without = triangleCount(bare.root);
  // Only the brackets' finishes lose triangles: the gloss black plastic, the chrome screws and their crosses.
  assert.deepEqual(Object.keys(without), Object.keys(alone));
  for (const [name, count] of Object.entries(alone)) {
    if (['Gloss plastic', 'Metal', 'Openings'].includes(name)) assert.ok(without[name] < count, `${name}: ${without[name]} of ${count}`);
    else assert.equal(without[name], count, name);
  }
  // Its holes, sockets, lit parts and printed marks are the same.
  assert.deepEqual(bare.holes, built.holes); assert.deepEqual(bare.sockets, built.sockets);
  assert.deepEqual(bare.lights.map(l => l.name), built.lights.map(l => l.name));
  assert.deepEqual(bare.markings.map(({parent, ...mark}) => mark), built.markings.map(({parent, ...mark}) => mark));
  // Looking straight down on each of AM4's four screws: the board alone shows the chrome head; without
  // the brackets, nothing stands there higher than a small part on the board.
  bare.root.updateMatrixWorld(true);
  const ray = new T.Raycaster(), {u, v, du, dv, head} = B550_RETENTION;
  const topOf = (root, x, y) => {ray.set(new T.Vector3(x, y, 30), new T.Vector3(0, 0, -1)); return ray.intersectObject(root, true)[0]?.point.z;};
  for (const [su, sv] of [[u - du, v - dv], [u + du, v - dv], [u - du, v + dv], [u + du, v + dv]]) {
    assert.ok(Math.abs(topOf(built.root, su, -sv) - head) < .05, `the head at ${su}, ${sv}`);
    assert.ok(topOf(bare.root, su, -sv) < 1, `bare board at ${su}, ${sv}: ${topOf(bare.root, su, -sv)}`);
  }
});

test('the I/O cover is a hood: its brushed top flat at 42 mm, the msi plate falling away below the fold', () => {
  const {top, outline} = B550_IO_COVER;
  assert.equal(top, 42);
  const inside = ([u, v]) => {let c = false; for (let i = 0, j = outline.length - 1; i < outline.length; j = i++) {const [ui, vi] = outline[i], [uj, vj] = outline[j]; if ((vi > v) !== (vj > v) && u < (uj - ui) * (v - vi) / (vj - vi) + ui) c = !c;} return c;};
  for (const p of [[5, 10], [30, 60], [45, 100], [10, 120], [8, 150], [25, 140]]) assert.ok(inside(p), `${p} under the outline`);
  for (const p of [[5, 10], [30, 60], [45, 100], [35, 130]]) assert.ok(Math.abs(topAt(['Heatsinks'], ...p) - top) < .05, `brushed top at ${p}: ${topAt(['Heatsinks'], ...p)}`);
  // The matte plate below the fold: about 39.9 where the msi mark's foot is, 39.5 at its lower corner (triangulated).
  assert.ok(Math.abs(heightAt(['Matte covers'], 5.5, 150.1) - 39.95) < .4, `plate at the mark ${heightAt(['Matte covers'], 5.5, 150.1)}`);
  assert.ok(Math.abs(heightAt(['Matte covers'], .5, 157.2) - 39.5) < .4, `plate at its corner ${heightAt(['Matte covers'], .5, 157.2)}`);
  assert.ok(topAt(['Matte covers'], 5, 10) < 0, 'no matte above the fold');
  // Its six plates beside it step down toward the socket.
  let last = top + 1;
  for (const u of [55, 59, 61.5, 63.5, 65.5, 67.5]) {
    const h = topAt(['Heatsinks'], u, 90);
    assert.ok(h < last && h > 20, `plate at u ${u}: ${h}`);
    last = h;
  }
});

test('its lettering is drawn as outlines where the straight-down views put it', () => {
  // The board's name, CORE BOOST and DDR4 BOOST on the PCB; TOMAHAWK on the chipset cover; LIGHTNING GEN4 M.2 on the first M.2 cover.
  const print = triangles(['Print']);
  const within = ([u0, u1], [v0, v1], [h0, h1]) => print.filter(t => t.every(([u, v, h]) => u >= u0 && u <= u1 && v >= v0 && v <= v1 && h >= h0 && h <= h1)).length;
  assert.ok(within([60.5, 136.5], [202.5, 206.5], [0, .1]) > 200, 'MAG B550 TOMAHAWK MAX WIFI');
  assert.ok(within([165, 177], [29.5, 64], [0, .1]) > 150, 'CORE BOOST and DDR4 BOOST');
  assert.ok(within([174, 218], [237, 243], [15.7, 15.8]) > 60, 'TOMAHAWK');
  assert.ok(within([94, 140], [153, 157], [13.4, 13.5]) > 100, 'LIGHTNING GEN4 M.2');
  assert.ok(within([4, 23], [144, 153], [39.8, 41.2]) > 20, 'msi on the cover\'s plate');
  // The page prints only a few small marks; the rest is geometry.
  for (const m of built.markings) {
    assert.equal(m.parent, built.root);
    assert.ok(m.label && m.width > 0 && m.height > 0 && m.position.length === 3 && m.rotation.length === 3, m.label);
    assert.ok(m.position.every(Number.isFinite) && m.rotation.every(Number.isFinite), m.label);
  }
  assert.equal(B550_INFO.model, 'MSI MAG B550 TOMAHAWK MAX WIFI');
});

test('its small parts and brushed covers are fixed data, the same every time', () => {
  const again = createB550Tomahawk(T);
  const map = meshes.find(m => m.material.name === 'Heatsinks').material.map;
  assert.ok(map && map.isDataTexture, 'the covers are brushed');
  const map2 = [];
  again.root.traverse(o => {if (o.isMesh && o.material.name === 'Heatsinks') map2.push(o.material.map);});
  assert.deepEqual([...map.image.data], [...map2[0].image.data]);
  // The small parts lie on the board, inside its outline.
  const smd = triangles(['Plastic']).filter(t => t.every(([, , h]) => Math.abs(h - .35) < 1e-3));
  assert.ok(smd.length > 1500, `${smd.length} small-part faces`);
  for (const t of smd) for (const [u, v] of t) assert.ok(u > 0 && u < SIZE.depth && v > 0 && v < SIZE.height, `${u}, ${v}`);
});

test('its lit parts are meshes of their own and stay dark', () => {
  const {lights} = built;
  assert.deepEqual(lights.map(l => l.name), ['Chipset light', 'EZ Debug LED CPU', 'EZ Debug LED DRAM', 'EZ Debug LED VGA', 'EZ Debug LED BOOT']);
  for (const {name, what, mesh} of lights) {
    assert.ok(typeof what === 'string' && what.length > 10, `${name} says what it is`);
    assert.ok(meshes.includes(mesh), `${name} is in the board`);
    assert.equal(mesh.material.emissiveIntensity, 0, name);
    assert.deepEqual(mesh.material.emissive.toArray(), [0, 0, 0], name);
    assert.ok(mesh.geometry.attributes.position.count > 0, `${name} has a shape`);
    assert.equal(meshes.filter(m => m.material === mesh.material).length, 1, `${name}'s material is its own`);
  }
});

test('the module is pure geometry and speaks in its own words', () => {
  const source = readFileSync(new URL('case-board-b550tomahawk.js', assets), 'utf8');
  assert.doesNotMatch(source, /\b(document|window|navigator|globalThis|localStorage|sessionStorage|indexedDB)\s*[.[]|\b(fetch|XMLHttpRequest|WebSocket|EventSource)\s*\(|Math\.random/);
  assert.deepEqual([...source.matchAll(/^import .* from '(.*)';$/gm)].map(m => m[1]), ['./case-model.js']);
  assert.doesNotMatch(source, /\b(upstream|stock|official)\b|as \w+ does/i);
  assert.doesNotMatch(source, /confirmed/i);
});
