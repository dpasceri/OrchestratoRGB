// The AORUS Radeon RX 9070 XT ELITE's model, built headless with the bundled
// three.js: its size against Gigabyte's, its frame, fans, sockets and dark lit
// parts, its cost. No browser, network or household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import {counted} from './build_work.mjs';
import {readFileSync} from 'node:fs';

const assets = new URL('../ledlab/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const card = await import(new URL('case-gpu-aorus9070xt.js', assets));
const {CARD_FRAME} = await import(new URL('case-gpus.js', assets));
const {createAorus9070XT, AORUS_9070XT_DIMENSIONS: SIZE, AORUS_9070XT_FRAME: FRAME, DISPLAY_SOCKETS} = card;

const {value: built, work, ms} = counted(T, () => createAorus9070XT(T));
built.root.updateMatrixWorld(true);
const meshes = [];
built.root.traverse(o => {if (o.isMesh) meshes.push(o);});
// Every vertex in the card's frame.
const vertices = function* () {
  const v = new T.Vector3();
  for (const mesh of meshes) {
    const p = mesh.geometry.attributes.position;
    for (let i = 0; i < p.count; i++) yield v.fromBufferAttribute(p, i).applyMatrix4(mesh.matrixWorld);
  }
};

test('it builds quickly and is no more than 14 draws and 45,000 triangles', () => {
  const triangles = meshes.reduce((n, m) => n + (m.geometry.index ? m.geometry.index.count : m.geometry.attributes.position.count) / 3, 0);
  assert.ok(meshes.length <= 14, `${meshes.length} draws`);
  assert.ok(triangles <= 45000, `${triangles} triangles`);
  // What it makes, counted (build_work.mjs): about 2.4 million numbers. And how
  // long its first build takes, as this thread's processor time: within its 1.5 s.
  assert.ok(work <= 28_000_000, `${work} numbers made`);
  assert.ok(ms < 1500, `built in ${Math.round(ms)} ms of processor time`);
});

test('no geometry holds a NaN or an infinity', () => {
  for (const mesh of meshes) for (const name of ['position', 'normal']) {
    const a = mesh.geometry.attributes[name];
    assert.ok(a, `${mesh.name} has ${name}s`);
    assert.ok(a.array.every(Number.isFinite), `${mesh.name}: ${name}`);
  }
});

test("its box is Gigabyte's L 339 × W 136 × H 59 mm", () => {
  const box = new T.Box3().setFromObject(built.root);
  // Length: from the bracket's outer face to the lit fin's tip, within 2 mm
  // (the shroud alone is 335.2; with the bracket and the fin 340.5).
  assert.ok(Math.abs(box.max.x - FRAME.bracket - SIZE.length) <= 2, `length ${box.max.x - FRAME.bracket}`);
  // Height: the fingers' edge (z 0) to the top edge, within 0.5 mm; only the
  // bracket's tongues reach below the fingers.
  assert.ok(Math.abs(box.max.z - SIZE.height) <= .5, `top ${box.max.z}`);
  let low = Infinity;
  for (const v of vertices()) if (v.x > 0) low = Math.min(low, v.z);
  assert.ok(Math.abs(low) < 1e-6, `lowest point off the bracket ${low}`);
  // Thickness: the fans' rims to the backplate's face, within 0.5 mm (screw heads stand 0.5 proud).
  assert.ok(Math.abs(FRAME.top - FRAME.bottom - SIZE.thickness) <= .5, `thickness ${FRAME.top - FRAME.bottom}`);
  assert.ok(Math.abs(box.min.y - FRAME.bottom) < 1e-6 && box.max.y - FRAME.top <= .6, `y ${box.min.y} to ${box.max.y}`);
});

test('the fingers and the bracket sit where its frame says, and seat as the R9700s do', () => {
  // The PCB's lowest half millimeter is the fingers' tab, its corners cut 0.4 × 0.5:
  // off the bracket, nothing else reaches that low.
  let first = Infinity, last = -Infinity;
  for (const v of vertices()) if (v.x > 0 && v.z < .5 + 1e-4) {first = Math.min(first, v.x); last = Math.max(last, v.x);}
  assert.ok(Math.abs(first - FRAME.fingers[0]) < .05 && Math.abs(last - FRAME.fingers[1]) < .05, `fingers ${first} to ${last}`);
  // The bracket's outer face: a plate at x = bracket, 38.8 mm across, from its tongues to its top.
  let y0 = Infinity, y1 = -Infinity, z0 = Infinity, z1 = -Infinity;
  for (const v of vertices()) if (Math.abs(v.x - FRAME.bracket) < 1e-4) {y0 = Math.min(y0, v.y); y1 = Math.max(y1, v.y); z0 = Math.min(z0, v.z); z1 = Math.max(z1, v.z);}
  assert.ok(Math.abs(y0 + 35.3) < .01 && Math.abs(y1 - 3.5) < .01, `bracket across ${y0} to ${y1}`);
  assert.ok(Math.abs(z0 + 16.7) < .01 && Math.abs(z1 - 105.8) < .01, `bracket from ${z0} to ${z1}`);
  // From the bracket's face to the fingers it measures as the R9700s' frame does, within 0.5 mm.
  assert.ok(Math.abs((FRAME.fingers[0] - FRAME.bracket) - (CARD_FRAME.fingers[0] - CARD_FRAME.bracket)) <= .5);
  // Two slot covers for the bracket; the fans reach into a third slot.
  assert.equal(FRAME.covers, 2);
  assert.ok(-FRAME.bottom > 2 * 20.32 && -FRAME.bottom < 3 * 20.32, `fans ${-FRAME.bottom} mm below the PCB`);
});

test('three fans, each its own rotor, turning as Gigabyte draws them', () => {
  const {rotors} = built;
  assert.equal(rotors.length, 3);
  assert.deepEqual(rotors.map(r => r.userData.spin), [1, -1, 1]);
  rotors.forEach((r, k) => {
    assert.ok(r.isObject3D && r.parent === built.root, `rotor ${k} is in the card`);
    assert.ok(r.children.some(c => c.isMesh), `rotor ${k} has its blades`);
    // On one line, about 107 mm apart; each turns about its own z, out of the face (−y).
    assert.ok(Math.abs(r.position.z - rotors[0].position.z) < 1e-9);
    const out = new T.Vector3(0, 0, 1).applyQuaternion(r.quaternion);
    assert.ok(out.distanceTo(new T.Vector3(0, -1, 0)) < 1e-9, `rotor ${k} axis ${out.toArray()}`);
  });
  assert.ok(Math.abs(rotors[1].position.x - rotors[0].position.x - 106.9) < .5 && Math.abs(rotors[2].position.x - rotors[1].position.x - 106.7) < .5);
});

test('two DisplayPorts and two HDMI ports on the bracket, nearest the glass first', () => {
  assert.equal(built.sockets, DISPLAY_SOCKETS);
  assert.deepEqual(DISPLAY_SOCKETS.map(s => s.kind), ['DP', 'DP', 'HDMI-A', 'HDMI-A']);
  for (const s of DISPLAY_SOCKETS) {
    assert.equal(s.position[0], FRAME.bracket);
    assert.ok(s.position[1] < 0 && s.position[1] > -8, `beside the PCB: ${s.position[1]}`);
  }
  const z = DISPLAY_SOCKETS.map(s => s.position[2]);
  assert.ok(z.every((v, i) => !i || v < z[i - 1]), `glass side first: ${z}`);
});

test('its lit parts are meshes of their own and stay dark', () => {
  const {lights} = built;
  assert.deepEqual(lights.map(l => l.name), ['Fan 1 ring', 'Fan 2 ring', 'Fan 3 ring', 'Side logo', 'Backplate logo', 'End fin']);
  for (const {name, what, mesh} of lights) {
    assert.ok(typeof what === 'string' && what.length > 10, `${name} says what it is`);
    assert.ok(meshes.includes(mesh), `${name} is in the card`);
    assert.equal(mesh.material.emissiveIntensity, 0, name);
    assert.deepEqual(mesh.material.emissive.toArray(), [0, 0, 0], name);
    assert.ok(mesh.geometry.attributes.position.count > 0, `${name} has a shape`);
    assert.equal(meshes.filter(m => m.material === mesh.material).length, 1, `${name}'s material is its own`);
  }
});

test('the module is pure geometry', () => {
  const source = readFileSync(new URL('case-gpu-aorus9070xt.js', assets), 'utf8');
  // (It speaks of the backplate's window and the vent windows: words, not the page's object.)
  assert.doesNotMatch(source, /\b(document|window|navigator|globalThis|localStorage|sessionStorage|indexedDB)\s*[.[]|\b(fetch|XMLHttpRequest|WebSocket|EventSource)\s*\(/);
  assert.deepEqual([...source.matchAll(/^import .* from '(.*)';$/gm)].map(m => m[1]), ['./case-model.js']);
});
