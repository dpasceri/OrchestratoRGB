// The other PC's graphics card standing in its drawn 7000D (case-second-card.js),
// built headless with the bundled three.js, as createSecondPC stands it. These
// pin what two photographs of a real one show: the case's own
// vertical bracket in the pocket below the two level covers that stay, five
// upright openings with the case's covers in three, the card's bracket in the
// two by the case's own vertical slots, on the slot plane, its top on the ledge, its ports open to the
// back; the card upright on its long edge, its fans toward the glass, the
// AORUS logo toward the front; that it cuts through nothing (the shroud, the
// board and its parts, the glass, the front fans, the cooler and its hoses,
// the memory, the pocket); its five lit parts in their order, dark; and
// that a fault in it leaves the case as it comes and the rest standing.
// No browser, network or household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const assets = new URL('../ledlab/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {createSecondCard, SECOND_CARD_SEAT, SECOND_CARD_MOUNT, SECOND_CARD_LIGHTS, SECOND_CARD_SUPPORT} = await import(new URL('case-second-card.js', assets));
const {createSecondPC, SECOND_PC_PARTS} = await import(new URL('case-second-pc.js', assets));
const {createCase7000D, VERTICAL_MOUNT_7000D, VERTICAL_SLOTS_7000D, SLOT_COVERS_7000D, SLOT_PLANE_7000D, ATX_DATUM_7000D: DATUM, GLASS_7000D, CASE_7000D_BODY,
  CASE_7000D_MOUNTS} = await import(new URL('case-7000d.js', assets));
const {createAorus9070XT, AORUS_9070XT_FRAME: FRAME, DISPLAY_SOCKETS} = await import(new URL('case-gpu-aorus9070xt.js', assets));
const {createB550Tomahawk} = await import(new URL('case-board-b550tomahawk.js', assets));
const {TITAN_DIMENSIONS} = await import(new URL('case-titan.js', assets));
const {FAN_DEPTH} = await import(new URL('case-fans.js', assets));

const near = (a, b, tolerance, what) => assert.ok(Math.abs(a - b) <= tolerance, `${what}: ${a} against ${b}`);
const meshes = root => {const found = []; root.traverse(o => {if (o.isMesh) found.push(o);}); return found;};
const least = values => values.reduce((a, b) => Math.min(a, b), Infinity), most = values => values.reduce((a, b) => Math.max(a, b), -Infinity);
const pc = createSecondPC(T);
pc.root.updateMatrixWorld(true);
const card = pc.card;
// From the desk to the case's own millimetres.
const own = new T.Matrix4().copy(pc.root.matrixWorld).invert();
const inCase = o => own.clone().multiply(o.matrixWorld);
// Every triangle (three corners) of the meshes under `root`, in the case's millimetres; a filter on the mesh.
function triangles(root, keep = () => true) {
  const out = [];
  for (const o of meshes(root)) {
    if (!keep(o)) continue;
    const m = inCase(o), p = o.geometry.attributes.position, idx = o.geometry.index, n = idx ? idx.count : p.count;
    const at = i => new T.Vector3().fromBufferAttribute(p, idx ? idx.getX(i) : i).applyMatrix4(m);
    for (let i = 0; i < n; i += 3) out.push(new T.Triangle(at(i), at(i + 1), at(i + 2)));
  }
  return out;
}
const corners = tris => tris.flatMap(t => [t.a, t.b, t.c]);
const boxOf = tris => new T.Box3().setFromPoints(corners(tris));
const support = o => o.name.endsWith('· Support');
const cardTris = triangles(card.card), mountTris = triangles(card.mount), mountNoSupport = triangles(card.mount, o => !support(o)), supportTris = triangles(card.mount, support);
const cardBox = boxOf(cardTris), mountBox = boxOf(mountTris);
// The pocket's outline on the back (case-7000d.js) and the floor's plane.
const POCKET = {z: [-84.85, 26.8], y: [160.6, 326]}, FLOOR = SLOT_PLANE_7000D - .9;

test('the card is the AORUS model as its module builds it, standing upright in the case: its fans to the glass, its top edge up, its bracket at the back', () => {
  assert.ok(card && card.root.parent === pc.root, 'in the other PC');
  assert.ok(inCase(card.root).elements.every((n, i) => Math.abs(n - new T.Matrix4().elements[i]) < 1e-9), 'in the case\'s own millimetres');
  assert.ok(card.card.parent === card.root && card.mount.parent === card.root);
  // Its shape is the model's, unchanged.
  const alone = createAorus9070XT(T), shape = root => meshes(root).map(o => [o.name, [...o.geometry.attributes.position.array]]);
  assert.deepEqual(shape(card.card), shape(alone.root));
  // Its frame turned upright: along the case, its fans' side (−y) toward the glass, its top edge (+z) up.
  const m = inCase(card.card), axis = v => new T.Vector3(...v).transformDirection(m).toArray().map(n => Math.round(n * 1e6) / 1e6 + 0);
  assert.deepEqual(axis([1, 0, 0]), [1, 0, 0]); assert.deepEqual(axis([0, -1, 0]), [0, 0, 1]); assert.deepEqual(axis([0, 0, 1]), [0, 1, 0]);
  // Where it stands: its bracket's face on the slot plane, its PCB's middle and its fingers' edge where the photograph puts them.
  const origin = new T.Vector3().setFromMatrixPosition(m);
  near(origin.x + FRAME.bracket, SLOT_PLANE_7000D, 1e-9, 'the bracket\'s face');
  near(origin.y, SECOND_CARD_SEAT.edge, 1e-9, 'the fingers\' edge'); near(origin.z, SECOND_CARD_SEAT.pcb, 1e-9, 'the PCB\'s middle');
  // Its top edge 136 mm over its fingers; its fans' rims toward the glass, its backplate toward the board.
  near(cardBox.max.y, SECOND_CARD_SEAT.edge + 136, .05, 'its top edge');
  near(cardBox.max.z, SECOND_CARD_SEAT.pcb - FRAME.bottom, .05, 'its fans\' rims'); assert.ok(cardBox.min.z < SECOND_CARD_SEAT.pcb - FRAME.top + .1, 'its backplate');
  // Each fan turns about an axis out of the glass side, the three in a row along the case, the first by the bracket.
  assert.equal(card.rotors.length, 3);
  const centres = card.rotors.map(r => new T.Vector3().setFromMatrixPosition(inCase(r)));
  for (const r of card.rotors) assert.deepEqual(new T.Vector3(0, 0, 1).transformDirection(inCase(r)).toArray().map(n => Math.round(n * 1e6) / 1e6 + 0), [0, 0, 1]);
  assert.ok(centres[0].x < centres[1].x && centres[1].x < centres[2].x && new Set(centres.map(c => c.y.toFixed(3))).size === 1);
  // The AORUS logo on its top edge toward the front, as the inside photograph shows it.
  const logo = new T.Box3().setFromPoints(corners(triangles(card.lights[3].mesh)));
  assert.ok(logo.min.y > cardBox.max.y - .1 && logo.getCenter(new T.Vector3()).x > (cardBox.min.x + cardBox.max.x) / 2, 'the top logo toward the front');
});

test('its bracket stands in the two openings by the case\'s own vertical slots, on the slot plane, its top on the ledge, its ports open to the back', () => {
  const M = SECOND_CARD_MOUNT, edge = k => [M.openings[k] - M.width / 2, M.openings[k] + M.width / 2];
  // The card's two openings are the two nearest the case's three vertical slots, beside them on the glass side.
  assert.deepEqual([...M.card], [3, 4]); assert.deepEqual([...M.covers], [0, 1, 2]);
  assert.ok(Math.max(...M.openings) === M.openings[4] && Math.min(...VERTICAL_SLOTS_7000D.z) > edge(4)[1]);
  // Its plate's outer face is on the slot plane, against the bracket's inner face, and covers both openings whole.
  const face = corners(cardTris).filter(v => Math.abs(v.x - SLOT_PLANE_7000D) < 1e-3);
  const [z0, z1, y0, y1] = [least(face.map(v => v.z)), most(face.map(v => v.z)), least(face.map(v => v.y)), most(face.map(v => v.y))];
  assert.ok(z0 < edge(3)[0] - .5 && z1 > edge(4)[1] + .5, `the plate across ${z0.toFixed(2)} to ${z1.toFixed(2)}`);
  assert.ok(y0 < M.run[0] && y1 > M.run[1], `the plate up ${y0.toFixed(2)} to ${y1.toFixed(2)}`);
  // Its top on the ledge's top, as a bracket's fold sits on its rail (the photograph: within about a millimetre).
  near(y1, M.ledge.top, 2, 'the bracket\'s top on the ledge');
  // Nothing of it reaches back into the bracket's plate but the screws beside its ports, which stand in its first opening.
  const behind = corners(cardTris).filter(v => v.x < SLOT_PLANE_7000D - 1e-3);
  assert.ok(behind.every(v => v.z > edge(3)[0] && v.z < edge(3)[1] && v.y > M.run[0] && v.y < M.run[1]), 'behind the slot plane only in the first opening');
  // Its four ports, DP, DP, HDMI, HDMI from the top, in the first of its openings, and seen from behind: nothing stands in front of them.
  const m = inCase(card.card), ray = new T.Raycaster();
  const ports = DISPLAY_SOCKETS.map(s => new T.Vector3(...s.position).applyMatrix4(m));
  assert.deepEqual(DISPLAY_SOCKETS.map(s => s.kind), ['DP', 'DP', 'HDMI-A', 'HDMI-A']);
  ports.forEach((p, i) => {
    assert.ok(p.z > edge(3)[0] && p.z < edge(3)[1] && p.y > M.run[0] && p.y < M.run[1], `port ${i + 1} in the opening`);
    if (i) assert.ok(p.y < ports[i - 1].y, 'one under another, from the top');
    ray.set(new T.Vector3(CASE_7000D_BODY.rear - 60, p.y, p.z).applyMatrix4(pc.root.matrixWorld), new T.Vector3(1, 0, 0).transformDirection(pc.root.matrixWorld));
    const hit = ray.intersectObject(pc.root, true)[0];
    let up = hit?.object; while (up && up !== card.card) up = up.parent;
    assert.equal(up, card.card, `port ${i + 1} is the first thing seen from behind (${hit?.object.name})`);
  });
});

test('the case keeps its two top level covers and gives the rest of the pocket to the case\'s vertical bracket, five openings 20.32 mm apart', () => {
  // As it comes the case is unchanged unless told: with verticalMount false it is the case its tests build.
  const count = root => meshes(root).reduce((n, o) => n + o.geometry.attributes.position.count, 0);
  assert.equal(count(createCase7000D(T, {verticalMount: false}).root), count(createCase7000D(T).root));
  // Seen from behind at each level cover's place: the top two are the case's covers, the six below are the mount.
  const ray = new T.Raycaster(), owner = object => {let up = object; while (up && up !== card.mount && up !== pc.tower.root) up = up.parent; return up;};
  const look = (y, z) => {
    ray.set(new T.Vector3(CASE_7000D_BODY.rear - 60, y, z).applyMatrix4(pc.root.matrixWorld), new T.Vector3(1, 0, 0).transformDirection(pc.root.matrixWorld));
    const hit = ray.intersectObject(pc.root, true)[0];
    return {owner: owner(hit.object), x: hit.point.clone().applyMatrix4(own).x, name: hit.object.name};
  };
  SLOT_COVERS_7000D.forEach((y, k) => {
    const seen = look(y, -70);
    assert.equal(seen.owner, k < VERTICAL_MOUNT_7000D.covers ? pc.tower.root : card.mount, `cover ${k + 1}: ${seen.name}`);
    if (k < VERTICAL_MOUNT_7000D.covers) near(seen.x, SLOT_PLANE_7000D + .2, .05, `cover ${k + 1} on the slot plane`);
  });
  // The mount's plate fills the floor's one opening below them, in the floor's plane: just inside each corner of the
  // opening it is the mount's plate, just outside the case's floor, both at the floor's face.
  near(VERTICAL_MOUNT_7000D.y[0], SLOT_COVERS_7000D[7] - 6.9, 1e-9, 'from the eighth cover\'s opening'); near(VERTICAL_MOUNT_7000D.y[1], SLOT_COVERS_7000D[2] + 6.9, 1e-9, 'to the third\'s');
  const [z0, z1] = VERTICAL_MOUNT_7000D.z, [y0, y1] = VERTICAL_MOUNT_7000D.y;
  for (const [y, z, dy] of [[y0, z0 + .3, -1], [y0, z1 - .3, -1], [y1, z0 + .3, 1], [y1, z1 - .3, 1]]) {
    const inside = look(y - dy * .3, z), outside = look(y + dy * .3, z);
    assert.equal(inside.owner, card.mount, `inside the opening at ${y}, ${z}: ${inside.name}`); assert.equal(outside.owner, pc.tower.root, `outside it: ${outside.name}`);
    near(inside.x, FLOOR, .01, 'the plate in the floor\'s plane'); near(outside.x, FLOOR, .01, 'the floor');
  }
  // Five openings, ATX's 20.32 mm apart, a rib on each post and one past the last, a thumbscrew on the post on the board's side of
  // each (the first moved clear of the pocket's wall).
  const M = SECOND_CARD_MOUNT;
  assert.equal(M.openings.length, 5);
  for (let k = 1; k < 5; k++) near(M.openings[k] - M.openings[k - 1], 20.32, .011, `openings ${k} and ${k + 1}`);
  M.ribs.forEach((z, k) => near(z, M.openings[k] + 10.16, .011, `rib ${k + 1}`));
  M.screws.forEach((z, k) => {if (k) near(z, M.openings[k] - 10.16, .011, `screw ${k + 1}`);});
  assert.ok(M.screws[0] - 4.75 > POCKET.z[0] && M.screws[0] < M.openings[0], 'the first screw clear of the wall, on its opening\'s board side');
  // Each opening is wider than its cover's field of triangles and narrower than the step, its posts between.
  assert.ok(M.width > 12.6 && M.width + M.rib < 20.32);
});

test('it cuts through nothing: the shroud, the board and its parts, the glass, the front fans, the cooler and its hoses, the memory, the pocket', () => {
  const SHROUD = 149.1;
  // The shroud's top: the card and the mount stand over it; the support stands on it, its top under the card.
  const low = least(corners([...cardTris, ...mountNoSupport]).map(v => v.y));
  assert.ok(low >= SHROUD + .1, `the lowest point, ${low.toFixed(2)}, over the shroud's top`);
  const sup = boxOf(supportTris);
  near(sup.min.y, SHROUD, 1e-3, 'the support on the shroud');
  const over = corners(cardTris).filter(v => v.x > sup.min.x && v.x < sup.max.x && v.z > sup.min.z && v.z < sup.max.z);
  assert.ok(over.length && least(over.map(v => v.y)) > sup.max.y, 'the support\'s top under the card');
  assert.ok(sup.max.y > least(over.map(v => v.y)) - 1, 'and close under it, holding it up');
  // The board as it stands there (no AM4 brackets): under the card its tallest part is far behind the backplate; under the
  // cable and its plug, behind them.
  const board = createB550Tomahawk(T, {datum: DATUM, brackets: false});
  board.root.updateMatrixWorld(true);
  const boardTris = meshes(board.root).flatMap(o => {
    const p = o.geometry.attributes.position, idx = o.geometry.index, n = idx ? idx.count : p.count, out = [];
    const at = i => new T.Vector3().fromBufferAttribute(p, idx ? idx.getX(i) : i).applyMatrix4(o.matrixWorld);
    for (let i = 0; i < n; i += 3) out.push([at(i), at(i + 1), at(i + 2)]);
    return out;
  });
  const tallestUnder = box => most(boardTris.filter(t => most(t.map(v => v.x)) > box.min.x && least(t.map(v => v.x)) < box.max.x
    && most(t.map(v => v.y)) > box.min.y && least(t.map(v => v.y)) < box.max.y).map(t => most(t.map(v => v.z))));
  assert.ok(tallestUnder(cardBox) < cardBox.min.z - 30, 'the board\'s parts far behind the card');
  const cable = boxOf(triangles(card.mount, o => o.name.endsWith('· Extension cable')).filter(t => t.a.z < DATUM.face + 30 && t.b.z < DATUM.face + 30 && t.c.z < DATUM.face + 30));
  for (const part of meshes(card.mount).filter(o => o.name.endsWith('· Extension cable'))) {
    // Each of the cable's boxes against the board's parts under it.
    const g = part.geometry, p = g.attributes.position;
    for (let i = 0; i < p.count; i += 36) {
      const b = new T.Box3().setFromPoints(Array.from({length: Math.min(36, p.count - i)}, (_, k) => new T.Vector3().fromBufferAttribute(p, i + k).applyMatrix4(inCase(part))));
      if (b.min.z > DATUM.face + 40 || b.max.y < DATUM.top - 304.8) continue;
      const tallest = tallestUnder(b);
      assert.ok(tallest <= b.min.z + .01, `the cable's part at ${b.min.toArray().map(n => n.toFixed(1))} stands ${(tallest - b.min.z).toFixed(2)} mm in the board`);
    }
  }
  assert.ok(cable.max.z < cardBox.min.z - 20, 'the cable behind the card');
  // The glass, the front fans' places, the memory.
  assert.ok(Math.max(cardBox.max.z, mountBox.max.z) < GLASS_7000D.outer - GLASS_7000D.thickness - 40, 'well in from the glass');
  const front = CASE_7000D_MOUNTS.front.fans[120][0][0];
  assert.ok(Math.max(cardBox.max.x, mountBox.max.x) < front - FAN_DEPTH - 50, 'well short of the front fans');
  const memory = new T.Box3().setFromObject(pc.ram.root).applyMatrix4(own);
  assert.ok(!memory.intersectsBox(cardBox) && !memory.intersectsBox(mountBox) && memory.min.y > cardBox.max.y + 15, 'under the memory');
  // The cooler: its head and radiator nowhere near; its hoses, as they lie, at least 20 mm from anything of the card or the mount.
  for (const part of [pc.cooler.pump.root, pc.cooler.radiator.root]) assert.ok(!new T.Box3().setFromObject(part).applyMatrix4(own).intersectsBox(cardBox));
  const R = TITAN_DIMENSIONS.tube.outer / 2, closest = new T.Vector3();
  let clear = Infinity;
  for (const tube of pc.cooler.tubes) for (const p of tube.curve.getSpacedPoints(300)) for (const t of [...cardTris, ...mountTris]) clear = Math.min(clear, t.closestPointToPoint(p, closest).distanceTo(p) - R);
  assert.ok(clear >= 20, `the hoses ${clear.toFixed(1)} mm from the card`);
  // The pocket: what of the mount stands behind the slot plane stays inside the pocket's walls and in front of the back face.
  const back = corners(mountTris).filter(v => v.x < SLOT_PLANE_7000D - 1e-3);
  assert.ok(back.every(v => v.z > POCKET.z[0] && v.z < POCKET.z[1] && v.y > POCKET.y[0] && v.y < POCKET.y[1] && v.x > CASE_7000D_BODY.rear), 'inside the pocket');
});

test('its five lit parts in their order, each the model\'s own lit mesh and dark; the clear fin catches part 4\'s light; nothing turns', () => {
  assert.deepEqual(card.lights.map(l => l.part), [1, 2, 3, 4, 5]);
  assert.deepEqual(card.lights.map(l => l.name), ['the fan nearest the HDMI port', 'the middle fan', 'the far fan', 'the AORUS logo on its top edge', 'the AORUS logo on its backside']);
  assert.deepEqual(card.lights.map(l => l.mesh.name), ['Fan 1 ring', 'Fan 2 ring', 'Fan 3 ring', 'Side logo', 'Backplate logo'].map(n => `AORUS 9070 XT · ${n}`));
  assert.deepEqual(card.lights.map(l => l.model), SECOND_CARD_LIGHTS.map(l => l.model));
  assert.deepEqual(card.lights[3].catches.map(c => [c.name, c.mesh.name]), [['the clear fin by the far fan', 'AORUS 9070 XT · End fin']]);
  assert.ok(card.lights.every((l, i) => i === 3 || !l.catches));
  // Every lit mesh of the model is named once, in the card; each is dark.
  const lit = [...card.lights.map(l => l.mesh), card.lights[3].catches[0].mesh];
  assert.equal(new Set(lit).size, 6);
  for (const mesh of lit) {
    let up = mesh; while (up && up !== card.card) up = up.parent;
    assert.equal(up, card.card, `${mesh.name} in the card`);
    assert.deepEqual(mesh.material.emissive.toArray(), [0, 0, 0]); assert.equal(mesh.material.emissiveIntensity, 0);
  }
  // Part 1 is the fan by the bracket (by the HDMI ports), part 3 the one at the far end.
  const x = mesh => new T.Box3().setFromPoints(corners(triangles(mesh))).getCenter(new T.Vector3()).x;
  assert.ok(x(card.lights[0].mesh) < x(card.lights[1].mesh) && x(card.lights[1].mesh) < x(card.lights[2].mesh));
  // Nothing lights it and nothing turns: the rotors stand as the model builds them.
  card.root.traverse(o => assert.ok(!o.isLight, `${o.name} is a light`));
  const alone = createAorus9070XT(T);
  card.rotors.forEach((r, i) => assert.deepEqual(r.quaternion.toArray(), alone.rotors[i].quaternion.toArray()));
});

test('the support stands on the shroud under the third fan and the card\'s end, reaching toward the glass', () => {
  const sup = boxOf(supportTris), fan3 = new T.Vector3().setFromMatrixPosition(inCase(card.rotors[2]));
  assert.ok(sup.min.x < fan3.x && sup.max.x > fan3.x, 'under the third fan');
  assert.ok(sup.max.x > cardBox.max.x - 5, 'to the card\'s end');
  near(sup.min.x, SECOND_CARD_SUPPORT.x[0], 1e-3, 'its back end'); near(sup.max.z, SECOND_CARD_SUPPORT.z[1], 1e-3, 'its front');
  assert.ok(sup.max.z > cardBox.max.z && sup.min.z < cardBox.max.z - 20, 'under the card and out past its fans');
});

test('a fault in it leaves the page standing: the case as it comes, with its eight level covers, and the other parts', () => {
  const failing = file => {
    let made = 0;
    const Group = class extends T.Group {constructor() {if (new Error().stack.includes(`/${file}:`) && ++made === 1) throw new Error(`no group in ${file}`); super();}};
    return new Proxy(T, {get: (target, key) => key === 'Group' ? Group : target[key]});
  };
  // As it comes but for the cable cover, which the other PC's case leaves off for the fans on its tray (the sample build).
  const count = root => meshes(root).reduce((n, o) => n + o.geometry.attributes.position.count, 0), asItComes = count(createCase7000D(T, {cableCover: false}).root);
  for (const file of ['case-second-card.js', 'case-gpu-aorus9070xt.js']) {
    const said = [], warn = console.warn;
    console.warn = (...words) => said.push(words.map(String).join(' '));
    let built;
    try {built = createSecondPC(failing(file));} finally {console.warn = warn;}
    assert.equal(built.card, null, `${file}: the card is left out`);
    assert.equal(said.length, 1); assert.match(said[0], /its graphics card could not be drawn/);
    assert.deepEqual([...built.parts], SECOND_PC_PARTS.filter(p => p !== 'graphics card'));
    assert.ok(built.board && built.ram && built.cooler && built.tower.root.parent === built.root, `${file}: the rest stands`);
    assert.equal(count(built.tower.root), asItComes, `${file}: the case as it comes`);
  }
  // Alone, with the case's datum by default, it builds the same.
  const alone = createSecondCard(T);
  assert.deepEqual(meshes(alone.root).map(o => o.geometry.attributes.position.count), meshes(card.root).map(o => o.geometry.attributes.position.count));
});

test('the module is pure geometry: no page, network, storage or hardware', () => {
  const code = readFileSync(new URL('case-second-card.js', assets), 'utf8').replace(/\/\/[^\n]*|\/\*[\s\S]*?\*\//g, '');
  for (const word of ['document', 'window', 'fetch', 'XMLHttpRequest', 'WebSocket', 'EventSource', 'localStorage', 'sessionStorage', 'indexedDB', 'navigator'])
    assert.ok(!code.includes(word), word);
});
