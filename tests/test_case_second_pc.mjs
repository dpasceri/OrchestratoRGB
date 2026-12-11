// The other PC on the desk (case-second-pc.js), built headless with the bundled three.js.
// These pin that it stands upright on the desk, turned about the vertical only, its glass
// square on to the owner's eyes; and that a mapped PC in a case nobody has drawn stands in
// the plain box in the same spot, the 7000D with its parts put away until a map says the
// 7000D again. No browser, network or household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const assets = new URL('../orchestratorgb/page/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const second = await import(new URL('case-second-pc.js', assets));
const {createSecondPC, secondPcStatus, SECOND_PC_POSE, SECOND_PC_INFO, SECOND_PC_EYES, SECOND_PC_CORNER, SECOND_PC_FRONT_CORNER, SECOND_PC_SIGHT,
  SECOND_PC_GAP, SECOND_PC_GLASS_MIDDLE, SECOND_PC_PARTS, EYE_DISTANCE} = second;
const {createCase7000D, GLASS_7000D, CASE_7000D_DIMENSIONS, CASE_7000D_BODY, ATX_DATUM_7000D, STANDOFFS_7000D} = await import(new URL('case-7000d.js', assets));
const {createB550Tomahawk, b550Point, B550_RETENTION, B550_DIMENSIONS} = await import(new URL('case-board-b550tomahawk.js', assets));
const {createSecondRam, SECOND_RAM} = await import(new URL('case-second-ram.js', assets));
const {createSecondCooler, AM4_LID, SECOND_COOLER_ESTIMATES} = await import(new URL('case-second-cooler.js', assets));
const {TITAN_DIMENSIONS} = await import(new URL('case-titan.js', assets));
const {createCaseMousepad, setPadCable, padToCase, caseToPad, PAD_DIMENSIONS, PAD_POSE} = await import(new URL('case-mousepad.js', assets));
const {createCaseMonitor, setMonitorCable, MONITOR_POSE, MONITOR_SCREEN} = await import(new URL('case-monitor.js', assets));
const {createCaseKeyboard, setKeyboardCable} = await import(new URL('case-keyboard.js', assets));
const {createPalmRest} = await import(new URL('case-palm-rest.js', assets));
const {createCaseMouse, setMouseCable} = await import(new URL('case-mouse.js', assets));
const {createCaseStand, setStandCable} = await import(new URL('case-stand.js', assets));
const {createCaseAntenna, setAntennaCable} = await import(new URL('case-antenna.js', assets));
const {createCaseModel} = await import(new URL('case-model.js', assets));
const {createCaseBoard} = await import(new URL('case-board.js', assets));
const {THINGS} = await import(new URL('case-views.js', assets));

const RAD = Math.PI / 180;
const near = (a, b, tolerance, what) => assert.ok(Math.abs(a - b) <= tolerance, `${what}: ${a} against ${b}`);
const meshes = root => {const found = []; root.traverse(o => {if (o.isMesh) found.push(o);}); return found;};
// The least and the most of many numbers (too many to spread into Math.min).
const least = values => values.reduce((a, b) => Math.min(a, b), Infinity), most = values => values.reduce((a, b) => Math.max(a, b), -Infinity);
// Every vertex the meshes under `roots` draw, on the desk (world millimetres).
function vertices(...roots) {
  const out = [];
  for (const root of roots) {
    root.updateMatrixWorld(true);
    for (const o of meshes(root)) {
      const p = o.geometry.attributes.position;
      for (let i = 0; i < p.count; i++) out.push(new T.Vector3().fromBufferAttribute(p, i).applyMatrix4(o.matrixWorld));
    }
  }
  return out;
}
const pc = createSecondPC(T);
pc.root.updateMatrixWorld(true);
// The pane: the one mesh with the glass's material.
const pane = meshes(pc.root).filter(o => o.material === pc.glass);
const eyes = new T.Vector3(...padToCase(SECOND_PC_EYES));
// Everything the case draws in its own millimetres (+X its front, +Z its
// glass side), its footprint (the box of it all, seen from above), and how
// far a point on the desk is from that footprint.
const ownFrame = pc.tower.root.matrixWorld.clone().invert();
const own = vertices(pc.root).map(v => v.applyMatrix4(ownFrame));
const footprint = own.reduce((box, v) => box.expandByPoint(v), new T.Box3());
const clearance = v => {
  const q = v.clone().applyMatrix4(ownFrame);
  return Math.hypot(Math.max(footprint.min.x - q.x, q.x - footprint.max.x, 0), Math.max(footprint.min.z - q.z, q.z - footprint.max.z, 0));
};
// A point in the case's own millimetres, on the pad.
const onPad = p => caseToPad(new T.Vector3(...p).applyMatrix4(pc.tower.root.matrixWorld).toArray());

test('it stands upright on the desk, turned about the vertical only, its glass square on to the eyes within 0.1 degree', () => {
  assert.ok(Math.abs(pc.root.quaternion.x) < 1e-12 && Math.abs(pc.root.quaternion.z) < 1e-12, 'no lean');
  assert.deepEqual(pc.root.position.toArray(), [...SECOND_PC_POSE.position]);
  near(pc.root.rotation.y / RAD, SECOND_PC_POSE.rotationY, 1e-9, 'its turn');
  assert.equal(SECOND_PC_POSE.position[1], 0);
  near(new T.Box3().setFromObject(pc.root).min.y, 0, 1e-9, 'on the desk');
  // The pane's outer face and its outward normal, from the drawn pane.
  assert.equal(pane.length, 1);
  const normal = new T.Vector3(0, 0, 1).transformDirection(pane[0].matrixWorld);
  near(normal.y, 0, 1e-12, 'the glass upright');
  const middle = new T.Vector3(...SECOND_PC_GLASS_MIDDLE).applyMatrix4(pc.tower.root.matrixWorld);
  const toEyes = eyes.clone().sub(middle).setY(0).normalize();
  const angle = Math.acos(Math.min(1, normal.dot(toEyes))) / RAD;
  assert.ok(angle < .1, `the glass looks ${angle.toFixed(4)} degrees off the eyes`);
  // In the case's own frame the eyes stand straight out from the middle of the pane, in front of the glass.
  const seen = eyes.clone().applyMatrix4(ownFrame);
  near(seen.x, SECOND_PC_GLASS_MIDDLE[0], 1e-6, 'square out from the pane\'s middle'); assert.ok(seen.z > GLASS_7000D.outer + 500, 'in front of the glass');
  // And the glass looks straight back along the sight line: the outward normal is minus that line, turned with the pad onto the desk.
  const back = new T.Vector3(SECOND_PC_SIGHT[0], 0, SECOND_PC_SIGHT[2]).applyAxisAngle(new T.Vector3(0, 1, 0), PAD_POSE.rotationY * RAD).negate();
  assert.ok(normal.angleTo(back) / RAD < .1);
});

// ---- its own parts in the case ---------------------------------------------------
// Every vertex of the meshes under `root` in the case's own millimetres.
const inCase = root => {
  root.updateMatrixWorld(true);
  const out = [];
  for (const o of meshes(root)) {
    const p = o.geometry.attributes.position, m = ownFrame.clone().multiply(o.matrixWorld);
    for (let i = 0; i < p.count; i++) out.push(new T.Vector3().fromBufferAttribute(p, i).applyMatrix4(m));
  }
  return out;
};
// A root's place in the case: its matrix in the case's own frame; and whether that is the case's own.
const placeInCase = root => ownFrame.clone().multiply(root.matrixWorld);
const atOrigin = root => placeInCase(root).elements.every((n, i) => Math.abs(n - new T.Matrix4().elements[i]) < 1e-9);
const DATUM = ATX_DATUM_7000D;
// The board as the other PC stands it, built alone: on the datum, without AM4's brackets.
const BARE = createB550Tomahawk(T, {datum: DATUM, brackets: false});
BARE.root.updateMatrixWorld(true);
const shapes = root => meshes(root).map(o => [o.name, [...o.geometry.attributes.position.array]]);

// ---- a mapped PC in another case ------------------------------------------------------
test('a mapped PC in another case stands in the plain box, in the same spot, and the 7000D with its parts is put away', () => {
  const {secondCaseDrawing, secondPlainStatus, SECOND_PC_PLAIN_INFO, SECOND_PC_TABS} = second;
  // Which drawing a map's kind of case gets: the 7000D's for its own name, the plain box for every other name, and
  // none for no name at all: what stands then stays.
  assert.equal(secondCaseDrawing('7000d'), '7000d');
  assert.deepEqual(['plain', 'a-case-of-2031', '5000d', 'PLAIN', '7000D'].map(secondCaseDrawing), Array(5).fill('plain'));
  assert.deepEqual(['', undefined, null, 7, {}].map(secondCaseDrawing), Array(5).fill(null));
  const other = createSecondPC(T), room = {isTexture: true, name: 'the room the glass reflects'};
  other.glass.envMap = room;                                  // as the page sets it, once, when it builds the other PC
  const seen = object => {for (let o = object; o; o = o.parent) if (!o.visible) return false; return true;};
  const drawn = () => meshes(other.root).filter(seen).map(o => o.name);
  // As built, and with no map or a map that says a 7000D or no case: the 7000D, nothing new built, nothing changed.
  const before = drawn();
  assert.equal(other.drawing, '7000d');
  for (const name of [undefined, null, '', '7000d']) assert.equal(other.dress(name), false);
  assert.deepEqual([other.drawing, other.plain, other.info, other.tab, drawn().length, other.root.children.length],
    ['7000d', null, SECOND_PC_INFO, '7000D', before.length, pc.root.children.length]);
  assert.deepEqual(other.status({live: true}, 3), secondPcStatus({live: true}, 3, other.parts));
  // Its map says the plain case: the box stands in the other PC's own root, so in its spot and turned as it is.
  assert.equal(other.dress('plain'), true);
  assert.equal(other.drawing, 'plain');
  assert.ok(other.plain && other.plain.root.parent === other.root && other.plain.root.position.lengthSq() === 0 && other.plain.root.quaternion.equals(new T.Quaternion()));
  assert.ok(drawn().length > 0 && drawn().every(name => name.startsWith('Plain case · ')), `only the plain box is drawn: ${drawn()}`);
  for (const part of [other.tower, other.board, other.ram, other.cooler, other.card]) assert.equal(part.root.visible, false);
  assert.equal(other.plain.glass.envMap, room, 'its pane reflects the room the 7000D\'s does');
  // It fits the box the page's tabs frame the other PC by.
  const box = new T.Box3().setFromObject(other.plain.root);
  for (const k of [0, 1, 2]) assert.ok(box.min.getComponent(k) >= THINGS.secondPc.min[k] && box.max.getComponent(k) <= THINGS.secondPc.max[k], `axis ${k}`);
  // Its card and its tab say what it is: no maker's case, and no real millimetres.
  assert.equal(other.info, SECOND_PC_PLAIN_INFO);
  assert.equal(other.info.model, 'A plain case');
  assert.match(other.info.about, /Nobody has drawn its case.*plain box.*not at the real millimetres/);
  assert.doesNotMatch(`${other.info.model} ${other.info.kind} ${other.info.about}`, /Corsair|7000D|Windows/);
  assert.deepEqual([other.tab, {...SECOND_PC_TABS}], ['Case', {'7000d': '7000D', plain: 'Case'}]);
  assert.deepEqual(other.status({live: true}, 12), {state: 'ok', text: 'Follows this PC',
    where: '12 fans stand where its map puts them, lit as that PC lights them. Its case is a plain box; nothing else of it is drawn but its cooler\'s head, where its map places one.'});
  assert.deepEqual(other.status({live: false}, 1), {state: 'unknown', text: 'Not on the line right now',
    where: '1 fan stands where its map puts them. Its case is a plain box; nothing else of it is drawn but its cooler\'s head, where its map places one.'});
  assert.deepEqual(secondPlainStatus(), {state: 'unknown', text: 'Not on the line right now',
    where: 'Its fans are not on this page yet. Its case is a plain box; nothing else of it is drawn but its cooler\'s head, where its map places one.'});
  // Another name nothing knows: the box stays, built once. And no word of a case (the viewer tells no map while the
  // lighting app restarts): the box stays too, it does not turn into a 7000D for those seconds.
  const box1 = other.plain;
  assert.equal(other.dress('a-case-of-2031'), false);
  assert.equal(other.plain, box1);
  for (const name of [undefined, null, '']) assert.equal(other.dress(name), false);
  assert.deepEqual([other.drawing, other.plain.root.visible, other.tower.root.visible], ['plain', true, false]);
  // Said to be a 7000D after all: the 7000D and its parts are back as they were, the box put away.
  assert.equal(other.dress('7000d'), true);
  assert.deepEqual(drawn(), before);
  assert.equal(other.info, SECOND_PC_INFO);
  assert.equal(other.dress('plain'), true);
  assert.equal(other.plain, box1, 'the same box again, not built anew');
});

// ---- this PC itself, drawn the same way ------------------------------------------------
// A device of a map as the stream's `machines` event has it, at one of a case's places for a cooler.
const cooled = (kind, at, more = {}) => ({name: 'C0DE-13', kind, lights: kind === 'cap' ? 24 : 20, place: kind === 'cap' ? 'cpu-cap' : 'cpu', at, up: [0, 1, 0],
  lit: [0, 0, 1], out: [0, 0, 1], rings: [[0, 1]], ...more});
const seenIn = root => {const seen = o => {for (; o; o = o.parent) if (!o.visible) return false; return true;}; return meshes(root).filter(seen);};
const middleOf = (pc, name) => {
  pc.root.updateMatrixWorld(true);
  const lit = meshes(pc.root).find(mesh => mesh.name === name);
  lit.geometry.computeBoundingBox();
  return lit.geometry.boundingBox.getCenter(new T.Vector3()).applyMatrix4(lit.matrixWorld).toArray().map(n => Math.round(n * 100) / 100);
};
