// The other PC's four memory sticks (case-second-ram.js), built headless with
// the bundled three.js: a Ripjaws V over each of the MSI board's four DIMM
// slots, wherever the datum stands the board; each the right way round (its
// notch on the slot's key, which the board's own drawing breaks its openings
// at), seated in its slot, none lit; the stick case-ram.js draws, not
// a second one; and a stick that cannot be built leaving the rest standing.
// No browser, network or household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const assets = new URL('../ledlab/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {createSecondRam, SECOND_RAM, B550_DIMM_KEY, RIPJAWS_NOTCH, DDR4_SEAT} = await import(new URL('case-second-ram.js', assets));
const {createB550Tomahawk, b550Point, B550_DIMM_SLOTS, B550_DIMM_RUN, B550_SOCKET} = await import(new URL('case-board-b550tomahawk.js', assets));
const {ATX_DATUM_7000D} = await import(new URL('case-7000d.js', assets));
const {createRamStick, createCaseRam, setRamModules, RAM_MODELS, DIMM_LENGTH} = await import(new URL('case-ram.js', assets));

const near = (a, b, tolerance, what) => assert.ok(Math.abs(a - b) <= tolerance, `${what}: ${a} against ${b}`);
// Another place for the board, beside the 7000D's: the sticks follow whichever datum they are given.
const ELSEWHERE = Object.freeze({rear: -120.5, top: 410.25, face: -33});
const boxOf = object => {object.updateMatrixWorld(true); return new T.Box3().setFromObject(object);};
// A point of a stick's own frame (along it, up from its contacts, across it) in the case, and an axis of it.
const point = (root, x, y = 0, z = 0) => new T.Vector3(x, y, z).applyMatrix4(root.matrixWorld);
const axis = (root, v) => new T.Vector3(...v).transformDirection(root.matrixWorld);
// The board's frame in the case: a point (u, v, h) and a direction.
const at = (datum, u, v, h = 0) => new T.Vector3(...b550Point(datum, u, v, h));
const toward = (datum, du, dv, dh) => at(datum, du, dv, dh).sub(at(datum, 0, 0, 0)).normalize();

test("four Ripjaws V F4-3200C14-8GVK, one over each of the board's four slots, wherever the datum stands the board", () => {
  assert.deepEqual(SECOND_RAM.slots, Object.keys(B550_DIMM_SLOTS), 'every slot the board has, and no other');
  assert.ok(Object.hasOwn(RAM_MODELS, SECOND_RAM.model) && RAM_MODELS[SECOND_RAM.model].lit === false, 'the unlit Ripjaws V this PC\'s rack draws (case-ram.js)');
  for (const datum of [ATX_DATUM_7000D, ELSEWHERE]) {
    const ram = createSecondRam(T, {datum});
    assert.deepEqual(ram.failed, []);
    assert.deepEqual(ram.sticks.map(s => s.slot), ['DIMMA1', 'DIMMA2', 'DIMMB1', 'DIMMB2']);
    assert.equal(ram.root.children.length, 4);
    const boxes = [];
    for (const stick of ram.sticks) {
      assert.equal(stick.model, 'Ripjaws V'); assert.equal(stick.part, 'F4-3200C14-8GVK'); assert.equal(stick.root.parent, ram.root);
      const box = boxOf(stick.root), size = box.getSize(new T.Vector3()), u = B550_DIMM_SLOTS[stick.slot];
      // Across: centred on the slot's centre line, as thick as the stick.
      near((box.min.x + box.max.x) / 2, at(datum, u, 0).x, 1e-3, `${stick.slot} on its slot's centre line`);
      near(size.x, RAM_MODELS['Ripjaws V'].thickness, .2, `${stick.slot}'s thickness`);
      // Along: a whole DIMM, inside the slot's run from its latch to its fixed end.
      near(size.y, DIMM_LENGTH, 1e-3, `${stick.slot}'s length`);
      assert.ok(box.max.y < at(datum, u, B550_DIMM_RUN[0]).y && box.min.y > at(datum, u, B550_DIMM_RUN[1]).y, `${stick.slot}: ${box.min.y}…${box.max.y} in its slot`);
      // Up: the Ripjaws V's 42 mm out of the board, toward the glass.
      near(size.z, RAM_MODELS['Ripjaws V'].height, .05, `${stick.slot}'s height`);
      boxes.push(box);
    }
    // Neighbours stand apart (9.15 mm between slots, 7 mm sticks).
    for (let i = 1; i < boxes.length; i++) assert.ok(boxes[i].min.x - boxes[i - 1].max.x > 1.5, `slots ${i - 1} and ${i} touch`);
  }
});

test('each the right way round: its notch on the key, its G.SKILL end at the foot, its printed face toward the front edge', () => {
  for (const datum of [ATX_DATUM_7000D, ELSEWHERE]) {
    const ram = createSecondRam(T, {datum});
    for (const stick of ram.sticks) {
      const r = stick.root;
      r.updateMatrixWorld(true);
      // The notch is off the middle, nearer the drawn stick's first end (the G.SKILL end), and sits on the key.
      assert.ok(RIPJAWS_NOTCH < DIMM_LENGTH / 2 - 4);
      near(point(r, RIPJAWS_NOTCH).distanceTo(at(datum, B550_DIMM_SLOTS[stick.slot], B550_DIMM_KEY, DDR4_SEAT)), 0, 1e-6, `${stick.slot}'s notch on the key`);
      // The first end at the foot: the stick runs up the board from it.
      near(axis(r, [1, 0, 0]).dot(toward(datum, 0, -1, 0)), 1, 1e-9, `${stick.slot} runs up the board from its G.SKILL end`);
      // It stands out of the parts' face, toward the glass.
      near(axis(r, [0, 1, 0]).dot(toward(datum, 0, 0, 1)), 1, 1e-9, `${stick.slot} stands out of the board`);
      // Its printed face looks toward the board's front edge, away from the processor.
      near(axis(r, [0, 0, 1]).dot(toward(datum, 1, 0, 0)), 1, 1e-9, `${stick.slot}'s printed face toward the front edge`);
      assert.ok(B550_DIMM_SLOTS[stick.slot] > B550_SOCKET.u, 'the processor is on the rear side of the slots');
      // On that face G.SKILL reads left of RIPJAWS V, in the notch's half (G.Skill's photograph):
      // here at the foot's half of the stick, facing the case's front.
      const face = stick.markings.filter(m => m.position[2] > 0 && m.rotation.every(a => a === 0));
      const gskill = face.find(m => m.label === 'G.SKILL'), name = face.find(m => m.label === 'RIPJAWS V');
      assert.ok(gskill && name && gskill.position[0] < name.position[0] && gskill.position[0] < DIMM_LENGTH / 2, 'the face as G.Skill photographs it');
      assert.ok(point(r, ...gskill.position).y < point(r, DIMM_LENGTH / 2).y, `${stick.slot}: G.SKILL toward the foot`);
      for (const mark of stick.markings) assert.equal(mark.parent, r, 'its logos print on the stick itself');
    }
  }
});

test("seated: each stick's lower edge on the DDR4 socket's seating plane, its contacts in the slot, its heatspreader clear of it", () => {
  const datum = ATX_DATUM_7000D, board = createB550Tomahawk(T, {datum}), ram = createSecondRam(T, {datum});
  board.root.updateMatrixWorld(true);
  const ray = new T.Raycaster();
  for (const stick of ram.sticks) {
    const box = boxOf(stick.root), u = B550_DIMM_SLOTS[stick.slot];
    near(box.min.z, at(datum, u, 0, DDR4_SEAT).z, 1e-3, `${stick.slot}'s lower edge`);
    assert.ok(box.min.z > datum.face, 'above the board itself');
    // The slot's top beside its opening, down the middle of the stick's run.
    const from = at(datum, u + 2, B550_DIMM_KEY + RIPJAWS_NOTCH - DIMM_LENGTH / 2, 80);
    ray.set(from, toward(datum, 0, 0, -1));
    const hit = ray.intersectObject(board.root, true)[0];
    assert.ok(hit, `${stick.slot}: the board draws its slot`);
    const top = hit.point.z;
    near(top - datum.face, 6.6, .6, `${stick.slot}: the slot's height as the board draws it`);
    assert.ok(box.min.z < top - 3, `${stick.slot}: its contacts reach into the slot`);
    const spreader = stick.root.children.find(mesh => mesh.name === 'Ripjaws V heatspreader');
    assert.ok(spreader && boxOf(spreader).min.z > top + 1, `${stick.slot}: its heatspreader stands clear of the slot`);
  }
});

test("the key is where the board's own drawing breaks each slot's opening", () => {
  // The board alone (u = x, v = -y, h = z): the openings' top faces along each slot's centre line.
  const board = createB550Tomahawk(T);
  board.root.updateMatrixWorld(true);
  const openings = [];
  board.root.traverse(o => {if (o.isMesh && o.material.name === 'Openings') openings.push(o);});
  assert.equal(openings.length, 1);
  const p = openings[0].geometry.attributes.position;
  for (const [slot, u] of Object.entries(B550_DIMM_SLOTS)) {
    const runs = [];
    for (let i = 0; i < p.count; i += 3) {
      const tri = [0, 1, 2].map(k => [p.getX(i + k), -p.getY(i + k), p.getZ(i + k)]);
      if (!tri.every(([x, , h]) => Math.abs(x - u) < 1 && Math.abs(h - 6.65) < 1e-3)) continue;
      runs.push([Math.min(...tri.map(t => t[1])), Math.max(...tri.map(t => t[1]))]);
    }
    // Join the triangles into the runs of the opening.
    runs.sort((a, b) => a[0] - b[0]);
    const joined = [];
    for (const [a, b] of runs) {const last = joined.at(-1); if (last && a <= last[1] + 1e-6) last[1] = Math.max(last[1], b); else joined.push([a, b]);}
    assert.equal(joined.length, 2, `${slot}: its opening in two runs ${JSON.stringify(joined)}`);
    const [gapStart, gapEnd] = [joined[0][1], joined[1][0]];
    assert.ok(B550_DIMM_KEY > gapStart && B550_DIMM_KEY < gapEnd, `${slot}: the key ${B550_DIMM_KEY} in the break ${gapStart}…${gapEnd}`);
    near(B550_DIMM_KEY, (gapStart + gapEnd) / 2, .3, `${slot}: the key at the break's middle`);
    // Below the opening's middle, toward the board's foot: so a stick's notch end goes down.
    assert.ok(B550_DIMM_KEY > (joined[0][0] + joined[1][1]) / 2 + 4, `${slot}: the key below the opening's middle`);
  }
});

test('none is lit: no light, nothing glowing', () => {
  const ram = createSecondRam(T);
  ram.root.traverse(o => {
    assert.ok(!o.isLight, `${o.name} is a light`);
    if (!o.isMesh) return;
    const m = o.material;
    assert.ok(!m.emissiveMap && (m.emissiveIntensity === 0 || m.emissive.getHex() === 0), `${o.name} glows`);
  });
});

test("the stick is the Ripjaws V of this PC's rack, unplaced, not a second drawing of it", () => {
  const rack = createCaseRam(T);
  setRamModules(T, rack, {modules: [{slot: 'DDR4_A1', model: 'Ripjaws V'}]});
  const first = rack.slots.get('DDR4_A1'), loose = createRamStick(T, 'Ripjaws V'), ram = createSecondRam(T);
  const parts = view => view.root.children.filter(o => o.isMesh).map(o => [o.geometry, o.material]);
  for (const view of [loose, ...ram.sticks]) {
    assert.deepEqual(parts(view).map(([g, m]) => [g.uuid, m.uuid]), parts(first).map(([g, m]) => [g.uuid, m.uuid]), 'the same shapes and finishes, shared');
    assert.deepEqual(view.markings.map(({parent, ...mark}) => mark), first.markings.map(({parent, ...mark}) => mark), 'the same logos');
  }
  // Unplaced it stands in its own frame: along x from its first end, up y from its contacts.
  const box = boxOf(loose.root);
  near(box.min.x, 0, 1e-3, 'its first end'); near(box.max.x, DIMM_LENGTH, 1e-3, 'its other end'); near(box.min.y, 0, 1e-3, 'its contacts');
  assert.equal(loose.material, null, 'unlit');
  assert.equal(createRamStick(T, 'F4-9999C99-16XYZ').key, 'plain', 'a series not drawn here stands plain');
  assert.ok(createRamStick(T, null, {lit: true}).material, 'a plain lit stick has its bar');
});

test('a stick that cannot be built leaves the others standing; a bad datum builds none; nothing throws', () => {
  // A three.js whose third group, the second stick's, cannot be made.
  let groups = 0;
  const Group = class extends T.Group {constructor() {super(); if (++groups === 3) throw new Error('no group');}};
  const faulty = new Proxy(T, {get: (target, key) => key === 'Group' ? Group : target[key]});
  const one = createSecondRam(faulty);
  assert.deepEqual(one.sticks.map(s => s.slot), ['DIMMA1', 'DIMMB1', 'DIMMB2']);
  assert.deepEqual(one.failed, [{slot: 'DIMMA2', reason: 'no group'}]);
  assert.equal(one.root.children.length, 3);
  assert.equal(one.markings.length, 3 * 7, 'the standing sticks still hand back their logos');
  // One that cannot shape the stick at all: none stands, and the page still gets a root.
  const shapeless = new Proxy(T, {get: (target, key) => key === 'ExtrudeGeometry' ? class {constructor() {throw new Error('no shapes');}} : target[key]});
  const none = createSecondRam(shapeless);
  assert.equal(none.sticks.length, 0); assert.equal(none.root.children.length, 0); assert.ok(none.root.isGroup);
  assert.deepEqual(none.failed.map(f => f.slot), SECOND_RAM.slots);
  // A datum without three finite numbers builds none.
  for (const datum of [null, {}, {rear: 0, top: Number.NaN, face: 0}, {rear: '1', top: 2, face: 3}]) {
    const ram = createSecondRam(T, {datum});
    assert.equal(ram.sticks.length, 0, JSON.stringify(datum)); assert.equal(ram.failed.length, 4);
  }
});

test('the module is pure geometry: no page, network, storage or hardware', () => {
  const code = readFileSync(new URL('case-second-ram.js', assets), 'utf8').replace(/\/\/[^\n]*|\/\*[\s\S]*?\*\//g, '');
  for (const word of ['document', 'window', 'fetch', 'XMLHttpRequest', 'WebSocket', 'EventSource', 'localStorage', 'sessionStorage', 'indexedDB', 'navigator'])
    assert.ok(!code.includes(word), word);
});
