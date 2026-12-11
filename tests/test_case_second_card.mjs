// The other PC's graphics card standing in its drawn 7000D (case-second-card.js), built
// headless with the bundled three.js, as createSecondPC stands it: the AORUS model as its
// own module builds it, upright on its long edge on the slot plane, its fans toward the
// glass, its top edge up, its bracket at the back and its logo toward the front.
// No browser, network or household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const assets = new URL('../orchestratorgb/page/', import.meta.url);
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
