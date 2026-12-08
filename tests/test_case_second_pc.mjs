// The other PC on the desk as it stands there (case-second-pc.js), built headless
// with the bundled three.js. These pin how its spot is worked out:
// corner to corner, the case's front corner on its
// glass side a small gap out from the pad's far-left corner along that
// corner's diagonal, its glass square on to the owner's eyes at the monitor,
// upright on the desk; that nothing it draws stands on the pad, its lit rim,
// its hub box or anything else there; its own parts in the case:
// the board on the standoffs without AM4's own brackets, the four sticks in its
// slots, the cooler on the socket with its tubes clear of the board, the
// cooler's screen and lights left dark, the graphics card on the case's
// vertical bracket (tests/test_case_second_card.mjs has the rest of it), each
// part left out alone when it cannot be built; and what its card says.
// No browser, network or household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const assets = new URL('../ledlab/', import.meta.url);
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

test('the eyes are on the monitor\'s centre line, EYE_DISTANCE in front of the middle of its glass, at two thirds of its picture\'s height', () => {
  const monitor = createCaseMonitor(T);
  monitor.root.updateMatrixWorld(true);
  // The monitor's own frame: x = 0 its centre line, z = 0 the middle of its glass, facing +z.
  const expected = monitor.root.localToWorld(new T.Vector3(0, MONITOR_SCREEN.bottom + MONITOR_SCREEN.height * 2 / 3, EYE_DISTANCE));
  assert.ok(eyes.distanceTo(expected) < 1e-6, `${eyes.toArray()} against ${expected.toArray()}`);
  assert.equal(EYE_DISTANCE, 750);
  // In pad millimetres: on the pad's centre line (the monitor's), in front of the pad's front edge, toward the chair.
  near(SECOND_PC_EYES[0], 0, 1e-9, 'on the centre line');
  assert.ok(SECOND_PC_EYES[2] > PAD_DIMENSIONS.depth / 2, 'in front of the pad');
  assert.ok(SECOND_PC_EYES[1] > MONITOR_SCREEN.bottom && SECOND_PC_EYES[1] < MONITOR_POSE.position[1] + MONITOR_SCREEN.top, 'level with the picture');
});

test('the corner is the pad\'s far-left one from the chair: its back edge, the end away from this PC', () => {
  assert.deepEqual([...SECOND_PC_CORNER], [-PAD_DIMENSIONS.width / 2, 0, -PAD_DIMENSIONS.depth / 2]);
  const corner = padToCase(SECOND_PC_CORNER);
  near(corner[0], -1182, 1, 'x on the desk'); near(corner[2], 1386, 1, 'z on the desk');
  // The end away from this PC's case, which stands at the desk's origin.
  const otherEnd = padToCase([PAD_DIMENSIONS.width / 2, 0, -PAD_DIMENSIONS.depth / 2]);
  assert.ok(Math.hypot(corner[0], corner[2]) > Math.hypot(otherEnd[0], otherEnd[2]) + 500);
  // The sight line is level and runs from the chair's side to the left, away from the owner.
  near(Math.hypot(...SECOND_PC_SIGHT), 1, 1e-12, 'a unit direction'); assert.equal(SECOND_PC_SIGHT[1], 0);
  assert.ok(SECOND_PC_SIGHT[0] < 0 && SECOND_PC_SIGHT[2] < 0, 'to the left and away from the chair');
  // One rule: nothing swings the case round the eyes.
  assert.equal(second.SECOND_PC_LEFT, undefined);
});

test('the case\'s corner is the front corner of its footprint on the glass side, as the model draws it', () => {
  // The box of everything it draws: Corsair's 550 x 248 (the front the bezel's face, the back the hinges' tips).
  near(footprint.max.x - footprint.min.x, CASE_7000D_DIMENSIONS.length, 1e-3, 'length'); near(footprint.max.z - footprint.min.z, CASE_7000D_DIMENSIONS.width, 1e-3, 'width');
  near(footprint.max.x, CASE_7000D_BODY.front, 1e-3, 'its front is the bezel\'s face'); near(footprint.max.z, CASE_7000D_BODY.half, 1e-3, 'its glass side');
  // The corner is that box's at the front on the glass side, on the desk.
  near(SECOND_PC_FRONT_CORNER[0], footprint.max.x, 1e-3, 'front'); near(SECOND_PC_FRONT_CORNER[2], footprint.max.z, 1e-3, 'glass side');
  assert.equal(SECOND_PC_FRONT_CORNER[1], 0);
  // And a drawn point, not only a corner of the box: the caps at the foot and the top of the bezel's glass-side pillar have it.
  const drawn = own.filter(v => Math.abs(v.x - SECOND_PC_FRONT_CORNER[0]) < 1e-3 && Math.abs(v.z - SECOND_PC_FRONT_CORNER[2]) < 1e-3);
  assert.ok(drawn.length > 0, 'drawn');
  near(least(drawn.map(v => v.y)), CASE_7000D_BODY.bottom, 1e-3, 'from the case\'s underside'); near(most(drawn.map(v => v.y)), CASE_7000D_BODY.top, 1e-3, 'to its top');
});

test('corner to corner: the case\'s front corner stands SECOND_PC_GAP out from the pad\'s corner, along the corner\'s diagonal', () => {
  assert.equal(SECOND_PC_GAP, 12);
  // The drawn corner on the pad: as far to the left as to the back of the pad's square corner (the drawn case is single precision).
  const corner = onPad([footprint.max.x, 0, footprint.max.z]);
  near(corner[0] - SECOND_PC_CORNER[0], -SECOND_PC_GAP / Math.SQRT2, 1e-3, 'to the left');
  near(corner[2] - SECOND_PC_CORNER[2], -SECOND_PC_GAP / Math.SQRT2, 1e-3, 'to the back');
  // Measured on everything it draws: no part of it is nearer the pad's corner than the gap, give or take a tenth of a
  // millimetre (its glass side runs off a hair toward that corner, as the line to the eyes is not quite the diagonal).
  const square = new T.Vector3(...padToCase(SECOND_PC_CORNER));
  const nearest = least(vertices(pc.root).map(v => Math.hypot(v.x - square.x, v.z - square.z)));
  assert.ok(Math.abs(nearest - SECOND_PC_GAP) < .1, `the nearest drawn point is ${nearest.toFixed(3)} mm from the pad's corner`);
  // So it stands wholly to the left of the pad's left end, its front by the pad's back edge and its rear nearer the chair.
  assert.ok(most(vertices(pc.root).map(v => caseToPad(v.toArray())[0])) < -PAD_DIMENSIONS.width / 2, 'left of the pad\'s left end');
  const rear = onPad([footprint.min.x, 0, footprint.max.z]);
  assert.ok(rear[2] > corner[2] + 300 && rear[0] < corner[0] - 300, 'its rear to the owner\'s left, nearer the chair');
});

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

test('GLASS_7000D is the pane as the model draws it, and the sight line runs from the eyes to its middle', () => {
  // Read off the model: the pane's box in the case's own frame.
  const box = new T.Box3();
  for (const v of vertices(pane[0])) box.expandByPoint(v.applyMatrix4(ownFrame));
  near(box.min.x, GLASS_7000D.x[0], 1e-3, 'pane back'); near(box.max.x, GLASS_7000D.x[1], 1e-3, 'pane front');
  near(box.min.y, GLASS_7000D.y[0], 1e-3, 'pane bottom'); near(box.max.y, GLASS_7000D.y[1], 1e-3, 'pane top');
  near(box.max.z, GLASS_7000D.outer, 1e-3, 'outer face'); near(box.min.z, GLASS_7000D.outer - GLASS_7000D.thickness, 1e-3, 'inner face');
  near(SECOND_PC_GLASS_MIDDLE[0], (box.min.x + box.max.x) / 2, 1e-3, 'halfway along');
  // On the pad, the line from the eyes to the middle of the outer face is the sight line.
  const middle = onPad([(box.min.x + box.max.x) / 2, 0, box.max.z]);
  const to = [middle[0] - SECOND_PC_EYES[0], middle[2] - SECOND_PC_EYES[2]], length = Math.hypot(...to);
  near(to[0] / length, SECOND_PC_SIGHT[0], 1e-6, 'along the sight line (x)'); near(to[1] / length, SECOND_PC_SIGHT[2], 1e-6, 'along the sight line (z)');
});

test('nothing it draws stands on the pad, its lit rim or its hub box; the rim\'s light on the desk reaches under it only below a twentieth', () => {
  const pad = createCaseMousepad(T);
  pad.root.updateMatrixWorld(true);
  const glow = meshes(pad.root).filter(o => /Light on the desk/.test(o.name));
  assert.equal(glow.length, 1);
  // The pad itself (its cloth, its lit rim and the stitch over it, the print) and its hub box with the plug in it.
  const solid = least(vertices(...meshes(pad.root).filter(o => !glow.includes(o))).map(clearance));
  assert.ok(solid > 10, `the pad comes within ${solid.toFixed(1)} mm of the case`);
  // The light the rim throws on the desk: a band 40 mm wide round the pad, its rows fading 1, .72, .4, .17, .05 and 0 outward.
  // The case's corner stands in its last band: every row down to the twentieth is clear of the case.
  const {position, color} = glow[0].geometry.attributes;
  let reached = Infinity;
  for (let i = 0; i < position.count; i++) {
    if (color.getX(i) < .05 - 1e-6) continue;
    reached = Math.min(reached, clearance(new T.Vector3().fromBufferAttribute(position, i).applyMatrix4(glow[0].matrixWorld)));
  }
  assert.ok(reached > 0, `the rim's light on the desk is under the case where it is a twentieth or more (${reached.toFixed(2)} mm)`);
});

test('its footprint is clear of everything else on the desk: the monitor and its foot, the keyboard, the mouse, this PC and every cable', () => {
  const gapTo = (...roots) => least(vertices(...roots).map(clearance));
  const pad = createCaseMousepad(T), monitor = createCaseMonitor(T), keyboard = createCaseKeyboard(T), mouse = createCaseMouse(T);
  keyboard.root.add(createPalmRest(T).root);
  const stand = createCaseStand(T), antenna = createCaseAntenna(T), board = createCaseBoard(T);
  setPadCable(T, pad, null); setMonitorCable(T, monitor, null); setStandCable(T, stand, null); setAntennaCable(T, antenna, null);
  // The keyboard's and the mouse's cables both ways: under the case, and in a rear socket and the pad's hub.
  const seen = {};
  for (const [name, sockets] of [['under the case', [null, null]], ['in their sockets', [board.sockets['lan1-usb-c'], pad.sockets.side]]]) {
    setKeyboardCable(T, keyboard, sockets[0]); setMouseCable(T, mouse, sockets[1]);
    seen[`keyboard cable ${name}`] = gapTo(keyboard.cable); seen[`mouse cable ${name}`] = gapTo(mouse.cable);
  }
  Object.assign(seen, {'pad cable': gapTo(pad.cable), 'monitor and its foot': gapTo(monitor.root), 'monitor cable': gapTo(monitor.cable), keyboard: gapTo(keyboard.root),
    mouse: gapTo(mouse.root), stand: gapTo(stand.root, stand.cable), antenna: gapTo(antenna.root, antenna.cable), 'this PC': gapTo(createCaseModel(T).root)});
  for (const [name, gap] of Object.entries(seen)) assert.ok(gap > 10, `${name} is ${gap.toFixed(1)} mm from the other PC's footprint`);
});

test('its card says what it is and only what is drawn of it', () => {
  assert.equal(SECOND_PC_INFO.model, 'Corsair 7000D AIRFLOW');
  assert.ok(SECOND_PC_INFO.kind && /other PC/.test(SECOND_PC_INFO.about) && /7000D/.test(SECOND_PC_INFO.about));
  // What stands of its own parts: all four, as built here.
  assert.deepEqual([...SECOND_PC_PARTS], ['board', 'memory', 'cooler', 'graphics card']);
  assert.deepEqual([...pc.parts], ['board', 'memory', 'cooler', 'graphics card']);
  const own = 'Its board, memory, cooler and graphics card stand in it.';
  // The page has no word from that PC: never "connected" or "missing"; its fans are not here, and it says what is.
  const status = secondPcStatus(null, 0, pc.parts);
  assert.deepEqual(status, {state: 'unknown', text: 'Its case and parts are drawn', where: `Its fans are not on this page yet. ${own}`});
  assert.deepEqual(secondPcStatus(), status, 'its four parts unless told otherwise');
  // With that PC on the stream (the `machines` event): whether its line is up, and how many of its
  // fans stand drawn from its own map, lit as that PC lights them while it follows.
  assert.deepEqual(secondPcStatus({live: true}, 15, pc.parts), {state: 'ok', text: 'Follows this PC',
    where: `15 fans stand where its map puts them, lit as that PC lights them. ${own}`});
  assert.match(secondPcStatus({live: true}, 1).where, /^1 fan stands /);
  assert.equal(secondPcStatus({live: false}, 15).where, `15 fans stand where its map puts them. ${own}`);
  assert.deepEqual(secondPcStatus({live: false}, 0), {state: 'unknown', text: 'Not on the line right now', where: `Its fans are not on this page yet. ${own}`});
  // A part that could not be drawn is said so; only a cooler or a card that stands has lights to speak of.
  assert.equal(secondPcStatus(null, 0, ['memory', 'cooler']).where, 'Its fans are not on this page yet. Its memory and cooler stand in it; its board and graphics card '
    + 'could not be drawn.');
  assert.equal(secondPcStatus(null, 0, ['board', 'memory', 'graphics card']).where, 'Its fans are not on this page yet. Its board, memory and graphics card stand in it; '
    + 'its cooler could not be drawn.');
  assert.equal(secondPcStatus({live: true}, 2, ['board']).where, '2 fans stand where its map puts them, lit as that PC lights them. '
    + 'Its board stands in it; its memory, cooler and graphics card could not be drawn.');
  assert.deepEqual(secondPcStatus(null, 0, []), {state: 'unknown', text: 'Its case is drawn',
    where: 'Its fans are not on this page yet. Its board, memory, cooler and graphics card could not be drawn.'});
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

test("its board stands on the case's standoffs at ATX_DATUM_7000D, without AM4's own brackets: nothing of it stands where the pump's screws go", () => {
  const {board} = pc;
  assert.ok(board && board.root.parent === pc.root, 'in the other PC');
  assert.ok(atOrigin(board.root), 'in the case\'s own millimetres');
  // Its nine holes over the case's standoffs, its back on their tops.
  for (const [name, [x, y, z]] of Object.entries(board.holes)) {
    assert.ok(Math.hypot(x - STANDOFFS_7000D[name][0], y - STANDOFFS_7000D[name][1]) < .01, `hole ${name} on its standoff`);
    near(z, DATUM.tray + B550_DIMENSIONS.standoff, 1e-9, `the board's back at hole ${name}`);
  }
  // The board createB550Tomahawk builds with brackets: false, and that is the board alone with its brackets taken away.
  assert.deepEqual(shapes(board.root), shapes(BARE.root));
  const whole = createB550Tomahawk(T, {datum: DATUM}), key = t => t.map(v => v.map(n => n.toFixed(3)).join(',')).join(';');
  const tally = root => {
    const counts = new Map();
    for (const o of meshes(root)) {
      const p = o.geometry.attributes.position;
      for (let i = 0; i < p.count; i += 3) {
        const t = [0, 1, 2].map(k => [p.getX(i + k), p.getY(i + k), p.getZ(i + k)]), name = `${o.name}|${key(t)}`;
        counts.set(name, (counts.get(name) ?? 0) + 1);
      }
    }
    return counts;
  };
  const withThem = tally(whole.root), without = tally(BARE.root);
  // Inside the brackets' footprint (54 x 90 mm about AM4's middle, a bracket's width across each end) and no higher than their screws' heads.
  const {u, v, du, dv, head} = B550_RETENTION;
  const inFootprint = t => t.every(([x, y, z]) => Math.abs(x - DATUM.rear - u) <= 33.5 && z - DATUM.face <= head + .05
    && [-1, 1].some(side => {const out = (DATUM.top - y - (v + side * dv)) * side; return out >= -10.5 && out <= 7;}));
  let taken = 0;
  for (const [name, n] of withThem) {
    const left = without.get(name) ?? 0;
    assert.ok(left <= n, `${name} is new`);
    if (left === n) continue;
    taken += n - left;
    assert.ok(inFootprint(name.split('|')[1].split(';').map(p => p.split(',').map(Number))), `a triangle of ${name.split('|')[0]} outside the brackets went too`);
  }
  for (const name of without.keys()) assert.ok(withThem.has(name), `${name} is not the whole board's`);
  assert.ok(taken > 2000, `${taken} triangles taken away`);
  // The pump's four bracket screws stand on AM4's holes. Under each, across its head's width, the bare
  // board's parts stay below the screw's lowest point; the whole board's brackets would stand in it.
  whole.root.updateMatrixWorld(true);
  const ray = new T.Raycaster(), down = new T.Vector3(0, 0, -1), pumpPoints = inCase(pc.cooler.pump.root);
  const topAt = (root, x, y) => {ray.set(new T.Vector3(x, y, DATUM.face + 60), down); return ray.intersectObject(root, true)[0]?.point.z ?? -Infinity;};
  const around = [[0, 0], ...Array.from({length: 8}, (_, k) => [3 * Math.cos(k * Math.PI / 4), 3 * Math.sin(k * Math.PI / 4)])];
  for (const [a, b] of [[-1, -1], [-1, 1], [1, -1], [1, 1]]) {
    const [x, y] = b550Point(DATUM, u + a * du, v + b * dv), where = `${x.toFixed(1)}, ${y.toFixed(1)}`;
    const lowest = least(pumpPoints.filter(p => Math.hypot(p.x - x, p.y - y) < 3.6).map(p => p.z));
    const tallest = most(around.map(([dx, dy]) => topAt(BARE.root, x + dx, y + dy))), bracketed = most(around.map(([dx, dy]) => topAt(whole.root, x + dx, y + dy)));
    assert.ok(lowest < DATUM.face + AM4_LID, `the pump's screw at ${where} reaches below the copper`);
    assert.ok(tallest >= DATUM.face - 1e-3 && tallest < lowest, `the board stands ${(tallest - lowest).toFixed(2)} mm into the pump's screw at ${where}`);
    assert.ok(bracketed > lowest, `with its brackets the screw at ${where} would stand in them`);
  }
});

test("its four Ripjaws V stand in the board's four slots as createSecondRam stands them, and every logo is printed with the case's and the board's", () => {
  const {ram} = pc;
  assert.ok(ram && ram.root.parent === pc.root, 'in the other PC');
  assert.deepEqual(ram.failed, []);
  assert.deepEqual(ram.sticks.map(s => s.slot), [...SECOND_RAM.slots]);
  const alone = createSecondRam(T, {datum: DATUM});
  alone.root.updateMatrixWorld(true);
  ram.sticks.forEach((stick, i) => {
    const there = placeInCase(stick.root).elements, own = alone.sticks[i].root.matrixWorld.elements;
    there.forEach((n, k) => near(n, own[k], 1e-9, `${stick.slot}'s place in the case`));
  });
  // The page prints `markings`: the case's (and its supply's), the board's and the sticks' 28 logos, each on its own part.
  assert.equal(ram.markings.length, 28);
  assert.deepEqual(pc.markings, [...pc.tower.markings, ...pc.board.markings, ...ram.markings, ...pc.card.markings]);
  for (const mark of pc.markings) {
    let up = mark.parent;
    while (up && up !== pc.root) up = up.parent;
    assert.equal(up, pc.root, `${mark.label} prints inside the other PC`);
  }
  for (const stick of ram.sticks) for (const mark of stick.markings) assert.equal(mark.parent, stick.root, `${mark.label} prints on its stick`);
});

test('its cooler stands on the socket with its arrangement as the module has it, its tubes laid clear of the board as it stands there; its screen and lights are left dark', () => {
  const {cooler} = pc;
  assert.ok(cooler && cooler.root.parent === pc.root, 'in the other PC');
  assert.ok(atOrigin(cooler.root), 'in the case\'s own millimetres');
  assert.deepEqual(cooler.faults, []);
  assert.deepEqual(cooler.root.userData.estimates, {...SECOND_COOLER_ESTIMATES});
  assert.deepEqual([...cooler.seat.at], b550Point(DATUM, B550_RETENTION.u, B550_RETENTION.v, AM4_LID));
  assert.equal(cooler.tubes.length, 2); assert.ok(cooler.fit.short < .5, `its tubes fall short by ${cooler.fit.short} mm`);
  // Laid against the board as it stands in the case, its brackets off: as createSecondCooler lays them handed that board.
  const handed = createSecondCooler(T, {datum: DATUM, board: BARE.root});
  cooler.tubes.forEach((tube, i) => tube.curve.getSpacedPoints(48).forEach((p, k) => assert.ok(p.distanceTo(handed.tubes[i].curve.getSpacedPoints(48)[k]) < 1e-9, 'the same lie')));
  // And clear of its parts: under every point of a tube, across its width, the board's highest part is
  // below the tube (the board as it stands there, in the case's millimetres: each triangle's top over
  // every 2 mm square its plan covers).
  const R = TITAN_DIMENSIONS.tube.outer / 2, STEP = 2, cells = new Map(), x0 = DATUM.rear - 10, y0 = DATUM.top - B550_DIMENSIONS.height - 10;
  for (const o of meshes(BARE.root)) {
    const p = o.geometry.attributes.position;
    for (let i = 0; i < p.count; i += 3) {
      const t = [0, 1, 2].map(k => [p.getX(i + k), p.getY(i + k), p.getZ(i + k)]), top = Math.max(...t.map(q => q[2]));
      for (let a = Math.floor((Math.min(...t.map(q => q[0])) - x0) / STEP); a <= Math.floor((Math.max(...t.map(q => q[0])) - x0) / STEP); a++)
        for (let b = Math.floor((Math.min(...t.map(q => q[1])) - y0) / STEP); b <= Math.floor((Math.max(...t.map(q => q[1])) - y0) / STEP); b++)
          cells.set(`${a},${b}`, Math.max(cells.get(`${a},${b}`) ?? -Infinity, top));
    }
  }
  const under = p => {
    let h = -Infinity;
    for (let a = Math.floor((p.x - R - x0) / STEP) - 1; a <= Math.floor((p.x + R - x0) / STEP) + 1; a++)
      for (let b = Math.floor((p.y - R - y0) / STEP) - 1; b <= Math.floor((p.y + R - y0) / STEP) + 1; b++) h = Math.max(h, cells.get(`${a},${b}`) ?? -Infinity);
    return h;
  };
  for (const tube of cooler.tubes) for (const p of tube.curve.getSpacedPoints(300)) assert.ok(p.z - R >= under(p), `the tube from the ${tube.from} runs into the board at ${p.toArray()}`);
  // Built dark: the screen a dark glass with nothing on it, the lit parts dark, reachable for what lights them.
  assert.equal(cooler.screen.mesh, cooler.pump.screen);
  assert.deepEqual(cooler.screen.mesh.material.emissive.toArray(), [0, 0, 0]);
  assert.ok(!cooler.screen.mesh.material.map && !cooler.screen.mesh.material.emissiveMap, 'nothing on its screen');
  assert.deepEqual(cooler.pump.lights.map(l => l.name), ['ring', 'skirt', 'top']);
  for (const light of cooler.pump.lights) assert.deepEqual(light.mesh.material.emissive.toArray(), [0, 0, 0], `${light.name} is dark`);
  // Nothing lights it: no light, no picture.
  cooler.root.traverse(o => assert.ok(!o.isLight, `${o.name} is a light`));
});

test('a part that cannot be built is left out and said once; the case and the other parts stand', () => {
  // A three.js whose `nth` group made from `file` cannot be made (which file makes a group is in its stack).
  const failing = (file, nth = 1) => {
    let made = 0;
    const Group = class extends T.Group {constructor() {if (new Error().stack.includes(`/${file}:`) && ++made === nth) throw new Error(`no group in ${file}`); super();}};
    return new Proxy(T, {get: (target, key) => key === 'Group' ? Group : target[key]});
  };
  const build = (file, nth) => {
    const said = [], warn = console.warn;
    console.warn = (...words) => said.push(words.map(String).join(' '));
    try {return {pc: createSecondPC(failing(file, nth)), said};} finally {console.warn = warn;}
  };
  const stands = built => ['board', 'ram', 'cooler', 'card'].filter(name => built[name]);
  // The case as it comes (eight level covers) and with the vertical bracket's opening, by how many corners each draws;
  // both without the cable cover, which the other PC's case leaves off for the fans on its tray (the sample build).
  const corners = root => meshes(root).reduce((n, o) => n + o.geometry.attributes.position.count, 0);
  const [asItComes, withMount] = [false, true].map(verticalMount => corners(createCase7000D(T, {verticalMount, cableCover: false}).root));
  assert.notEqual(asItComes, withMount);
  assert.notEqual(corners(createCase7000D(T, {verticalMount: true}).root), withMount, 'the cover is a part of its own');
  assert.equal(corners(pc.tower.root), withMount, 'with its card standing, the case has the bracket\'s opening');
  // The markings each leaves: the case's two (its cable cover's print is off with it), the board's 17, the sticks' 28, the card's 7.
  for (const [file, part, name, marks] of [['case-board-b550tomahawk.js', 'board', 'board', 2 + 28 + 7], ['case-second-ram.js', 'ram', 'memory', 2 + 17 + 7],
    ['case-second-cooler.js', 'cooler', 'cooler', 2 + 17 + 28 + 7], ['case-second-card.js', 'card', 'graphics card', 2 + 17 + 28],
    ['case-gpu-aorus9070xt.js', 'card', 'graphics card', 2 + 17 + 28]]) {
    const {pc: built, said} = build(file);
    assert.equal(built[part], null, `${file}: its ${name} is left out`);
    assert.equal(said.length, 1, `${file}: said once (${said.join(' / ')})`); assert.match(said[0], new RegExp(`its ${name} could not be drawn`));
    assert.deepEqual(stands(built), ['board', 'ram', 'cooler', 'card'].filter(other => other !== part), `${file}: the others stand`);
    assert.deepEqual([...built.parts], SECOND_PC_PARTS.filter(other => other !== name));
    assert.ok(built.tower.root.parent === built.root && built.glass, `${file}: the case stands`);
    assert.equal(built.markings.length, marks, `${file}: the standing parts' markings`);
    // Without its card the case is as it comes, with eight level covers and no opening left empty.
    assert.equal(corners(built.tower.root), part === 'card' ? asItComes : withMount, `${file}: the case's slots`);
    if (part === 'board') assert.ok(built.cooler.fit.short < .5 && built.cooler.tubes.length === 2, 'without the board the tubes are laid by its estimate');
  }
  // One stick that cannot be built: createSecondRam leaves it out and names it, and it is said once; the memory stands.
  const {pc: built, said} = build('case-ram.js', 2);
  assert.deepEqual(built.ram.failed.map(f => f.slot), ['DIMMA2']);
  assert.equal(said.length, 1); assert.match(said[0], /the stick in DIMMA2 \(no group in case-ram\.js\) could not be drawn/);
  assert.deepEqual([...built.parts], ['board', 'memory', 'cooler', 'graphics card']); assert.equal(built.markings.length, 2 + 17 + 21 + 7);
});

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

test('a plain box that cannot be built is left out, said once, and the page stands', () => {
  // A three.js whose Group fails in case-plain.js, as a part of the other PC is failed above.
  const Group = class extends T.Group {constructor() {if (new Error().stack.includes('/case-plain.js:')) throw new Error('no group in case-plain.js'); super();}};
  const other = createSecondPC(new Proxy(T, {get: (target, key) => key === 'Group' ? Group : target[key]}));
  const said = [], warn = console.warn;
  console.warn = (...words) => said.push(words.map(String).join(' '));
  try {
    assert.equal(other.dress('plain'), true);
    assert.equal(other.dress('a-case-of-2031'), false);
    assert.equal(other.dress('7000d'), true);
    assert.equal(other.dress('plain'), true);
  } finally {console.warn = warn;}
  assert.equal(said.length, 1, said.join(' / '));
  assert.match(said[0], /its plain case could not be drawn/);
  // A PC that is not in a 7000D is not shown in one: the 7000D is put away, and the fans stand without a case round them.
  assert.deepEqual([other.drawing, other.plain, other.tower.root.visible, other.info.model], ['plain', null, false, 'A plain case']);
});

test('the 3D page stands the case the map names: its own code for it, taken out of case-view.js and run on the other PC', async () => {
  const page = readFileSync(new URL('case-view.js', assets), 'utf8');
  // The stream's `machines` event hands it that PC as its own map has it, its case among it, and the picture is drawn again when
  // it changed. (A yes or no into the assertion, never the page's text: a failure would print all of it.)
  assert.ok(/onMachines\(value\) \{[^}]*?secondMachine = Array\.isArray\(value\?\.machines\) \? value\.machines\[0\] \?\? null : null;\s*if \(dressMapped\(second, secondMachine, '\[data-view="second"\]', 'second-pc'\)\) moved\(\);/.test(page),
    'the page dresses the other PC from the first machine of the event');
  // The card reads whichever case stands.
  assert.ok(page.includes("['second-pc', {get info() {return second.info;}, status: () => second.status(secondMachine, secondFans.views.size)}]"));
  // The tab it names is in the page, with a word that names no case; the page puts the word of the case that stands on it when it
  // builds that PC, and again whenever its map names another (dressMapped).
  assert.ok(/<button type="button" data-view="second" aria-pressed="false">Case<\/button>/.test(readFileSync(new URL('case-view.html', assets), 'utf8')), 'the tab is in the page');
  assert.ok(page.includes("  const tab = document.querySelector('[data-view=\"second\"]');\n  if (tab) tab.textContent = second.tab;\n}"), 'named as it is built');
  const from = page.indexOf('function dressMapped(pc, machine, tab, card) {'), to = page.indexOf('\n}\n', from) + 2;
  assert.ok(from >= 0 && to > from, 'case-view.js has dressMapped');
  const look = await import(new URL('case-look.js', assets));
  // The page round it: the other PC as built, the passes the page runs over every material at its start, its print and its
  // place in the floor's mirror (each counted here), a tab and a card.
  const other = createSecondPC(T), tab = {textContent: '7000D'}, card = {hidden: true}, shown = [], asked = [], printed = [], trimmed = [];
  const made = shownDevice => {
    const dressMapped = new Function('latePassed', 'msaa', 'meshCoverage', 'applyOcclusion', 'splitTwoSided', 'T', 'occlusion', 'document', '$',
      'showDevice', 'shownDevice', 'printMarkings', 'trimHigh', `${page.slice(from, to)}\nreturn dressMapped;`)(passed, 4, look.meshCoverage, look.applyOcclusion,
      look.splitTwoSided, T, occlusion, {querySelector: selector => {asked.push(selector); return tab;}}, id => {assert.equal(id, 'device-card'); return card;},
      id => shown.push(id), shownDevice, marks => printed.push(marks.length), root => trimmed.push(root.name));
    return name => dressMapped(other, {case: name}, '[data-view="second"]', 'second-pc');
  };
  const passed = new WeakSet(), occlusion = look.occlusionState(T);
  // No case named, or the 7000D: nothing changes, the tab is left alone.
  for (const name of [undefined, '', '7000d']) assert.equal(made(null)(name), false);
  assert.deepEqual([tab.textContent, asked, shown, other.plain], ['7000D', [], [], null]);
  // The plain case: the box stands, the tab says so, and the box has had the page's passes, as every part built at the start has.
  assert.equal(made(null)('plain'), true);
  assert.deepEqual([tab.textContent, asked, shown, other.drawing], ['Case', ['[data-view="second"]'], [], 'plain']);
  const byName = name => meshes(other.plain.root).find(mesh => mesh.name === `Plain case · ${name}`);
  assert.match(byName('Holed steel').material.customProgramCacheKey(), /\|mesh\|ao$/, 'the holes keep their share of steel when they are smaller than a pixel, and the steel reads the occlusion');
  for (const name of ['Frame', 'Far side and tray', 'Feet']) assert.ok(byName(name).material.defines?.USE_VOLUME_AO !== undefined, `${name} reads the occlusion`);
  const pane = byName('Clear glass');
  assert.ok(Array.isArray(pane.material) && pane.material.length === 2 && pane.material[0] === other.plain.glass, 'the pane is drawn as its two sides, without a shader rebuild a frame');
  assert.deepEqual([pane.material[0].side, pane.material[1].side], [T.BackSide, T.FrontSide]);
  // Back to the 7000D and to the box again: the box is the same one, and is not passed over twice.
  const key = byName('Holed steel').material.customProgramCacheKey();
  assert.equal(made(null)('7000d'), true);
  assert.equal(tab.textContent, '7000D');
  assert.equal(made(null)('a-case-of-2031'), true);
  assert.deepEqual([tab.textContent, byName('Holed steel').material.customProgramCacheKey(), pane.material.length], ['Case', key, 2]);
  assert.deepEqual([printed, trimmed], [[0], ['A plain case']], 'the box was given its print (it has none) and its place in the mirror once, when it was built');
  // Its card follows only while it is the one open: a card that was closed, or another device's, is left as it is.
  assert.deepEqual(shown, []);
  assert.equal(made('second-pc')('7000d'), true);
  assert.deepEqual(shown, [], 'its card was opened once and is closed: it stays closed');
  card.hidden = false;
  assert.equal(made('keyboard')('plain'), true);
  assert.deepEqual(shown, [], 'another device\'s card is open: it stays');
  assert.equal(made('second-pc')('7000d'), true);
  assert.deepEqual(shown, ['second-pc'], 'its own card is open: it is written again for the case that stands');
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

test('this PC stands in the main place by its own map alone: nothing until a case is said, then that case as a case alone', () => {
  const {createOwnPC, createMappedPC, MAIN_PLACE, MAPPED_PC_BOX, OWN_PC_INFO} = second;
  const own = createOwnPC(T);
  assert.deepEqual([own.root.name, own.root.userData.device, own.root.position.toArray(), own.root.rotation.y], ['This PC', 'own-pc', [0, 0, 0], 0]);
  assert.deepEqual([MAIN_PLACE.position, MAIN_PLACE.rotationY], [[0, 0, 0], 0]);
  // Before any map: nothing is built, and nothing of the other PC's parts ever is.
  assert.deepEqual([own.drawing, own.root.children.length, own.tower === null, own.plain === null, own.head === null, own.late.length, [...own.parts], own.markings.length], [null, 0, true, true, true, 0, [], 0]);
  assert.equal(own.info, OWN_PC_INFO.none);
  for (const name of [undefined, null, '']) assert.equal(own.dress(name), false);
  assert.equal(own.root.children.length, 0);
  // Its map names a case nobody has drawn: the plain box, in the main place, reflecting the room it was told of before it had a pane.
  const room = {isTexture: true, name: 'the room the glass reflects'};
  own.reflect(room);
  assert.equal(own.dress('plain'), true);
  assert.deepEqual([own.drawing, own.plain.root.parent === own.root, own.plain.glass.envMap === room, own.late.length, own.late[0].root === own.plain.root], ['plain', true, true, 1, true]);
  assert.ok(seenIn(own.root).every(mesh => mesh.name.startsWith('Plain case · ')));
  assert.deepEqual([own.info, own.tab], [OWN_PC_INFO.plain, 'PC']);
  assert.doesNotMatch(Object.values(OWN_PC_INFO.plain).join(' ') + Object.values(OWN_PC_INFO.none).join(' '), /Corsair|7000D|other PC|Windows/);
  // Its map names the 7000D: that case as a case alone, built once, with none of the other PC's parts and no power supply.
  assert.equal(own.dress('7000d'), true);
  assert.deepEqual([own.drawing, own.tower.root.parent === own.root, [own.supply, own.board, own.ram, own.cooler, own.card].every(part => part === null), [...own.parts], own.late.length],
    ['7000d', true, true, [], 2]);
  assert.deepEqual([own.tower.glass.envMap === room, own.plain.root.visible, own.tower.root.visible, own.info, own.markings.length], [true, false, true, OWN_PC_INFO['7000d'], 2]);
  const corners = root => meshes(root).reduce((n, o) => n + o.geometry.attributes.position.count, 0);
  assert.equal(corners(own.tower.root), corners(createCase7000D(T, {supply: false, cableCover: false}).root), 'eight level covers, no supply, no cable cover');
  assert.doesNotMatch(OWN_PC_INFO['7000d'].about, /other PC|Windows|HX1200i|power supply/);
  const tower = own.tower;
  assert.equal(own.dress('plain'), true); assert.equal(own.dress('7000d'), true);
  assert.deepEqual([own.tower === tower, own.late.length], [true, 2], 'neither is built anew');
  // Every case it can stand in fits the box the page's tabs frame it by.
  for (const root of [own.tower.root, own.plain.root]) {
    const box = new T.Box3().setFromObject(root);
    for (const k of [0, 1, 2]) assert.ok(box.min.getComponent(k) >= MAPPED_PC_BOX.min[k] - .5 && box.max.getComponent(k) <= MAPPED_PC_BOX.max[k] + .5, `${root.name}, axis ${k}`);       // to half a millimetre, as the tabs' own test has it
  }
  // One way of drawing a mapped PC: createSecondPC and createOwnPC are each createMappedPC and nothing else, by the module's own text.
  const text = readFileSync(new URL('case-second-pc.js', assets), 'utf8');
  for (const builder of ['createSecondPC', 'createOwnPC'])
    assert.ok(new RegExp(`export function ${builder}\\(T, \\{anisotropy = 4\\} = \\{\\}\\) \\{\\s*return createMappedPC\\(T, \\{[^}]*\\}\\);\\s*\\}`).test(text), builder);
  assert.equal(typeof createMappedPC, 'function');
});

test('a case with no cooler of its own is given the cooler\'s head where its map places one, and the other PC\'s 7000D keeps its own', async () => {
  const {createOwnPC} = second, {CASE_PLAIN_COOLER} = await import(new URL('case-plain.js', assets));
  const own = createOwnPC(T), at7000 = [-109.95, 390.5, -10.77], cap7000 = [-109.95, 390.5, 3.98];       // ledlab/kinds.py, the 7000D's `cpu` and `cpu-cap`
  // No cooler in the map: no head is built.
  assert.equal(own.dress('7000d', [{name: 'C0DE-1', kind: 'qx', lights: 34, at: [204.5, 480, 0], up: [0, 1, 0], out: [1, 0, 0]}]), true);
  assert.deepEqual([own.head === null, own.late.length], [true, 1]);
  // The map places the cooler: the head stands, the middle of its lit side at that place, turned out of the case toward the glass, its screen upright.
  assert.equal(own.dress('7000d', [cooled('titan', at7000)]), true);
  assert.deepEqual([own.head !== null, own.head?.root.parent === own.root, own.late.at(-1).root === own.head?.root], [true, true, true]);
  assert.deepEqual(middleOf(own, 'TITAN · Cap side light'), at7000);
  assert.deepEqual(middleOf(own, 'TITAN · Screen ring light'), cap7000, 'and its screen ring at the place the map has for the cap');
  const way = v => new T.Vector3(...v).applyQuaternion(own.head.root.quaternion).toArray().map(n => Math.round(n * 1e6) / 1e6 || 0);
  assert.deepEqual([way([0, 1, 0]), way([0, 0, -1]), way([1, 0, 0])], [[0, 0, 1], [0, 1, 0], [1, 0, 0]], 'up through its cap is out of the case; its picture\'s up is up');
  assert.deepEqual(own.head.lights.map(light => [light.group, light.count, light.mesh.isMesh]), [['cap', 24, true], ['cooler', 20, true], [null, null, true]]);
  assert.equal(meshes(own.head.root).some(mesh => /bracket/i.test(mesh.name)), false);
  // The same map again changes nothing; only the cap placed, the head stands by the cap's place.
  const head = own.head;
  assert.equal(own.dress('7000d', [cooled('titan', at7000)]), false);
  assert.equal(own.dress('7000d', [cooled('cap', cap7000)]), true);
  assert.deepEqual([own.head === head, middleOf(own, 'TITAN · Screen ring light')], [true, cap7000]);
  // In the plain box it stands at the box's own place for one.
  assert.equal(own.dress('plain', [cooled('titan', [...CASE_PLAIN_COOLER.cpu]), cooled('cap', [...CASE_PLAIN_COOLER['cpu-cap']], {name: 'C0DE-14'})]), true);
  assert.deepEqual([own.head === head, middleOf(own, 'TITAN · Cap side light')], [true, [...CASE_PLAIN_COOLER.cpu]]);
  // Taken out of the map, or placed nowhere, or its pose not whole: the head is put away, never built anew.
  assert.equal(own.dress('plain', [cooled('titan', null)]), true);
  assert.deepEqual([own.head === null, head.root.visible], [true, false]);
  assert.equal(own.dress('plain', [cooled('titan', [1, 2])]), false);
  assert.equal(own.dress('plain', [cooled('titan', [...CASE_PLAIN_COOLER.cpu])]), true);
  assert.equal(own.head === head, true, 'the same head again');
  // The other PC's own 7000D has its own cooler: no head is ever added to it. In a plain box it gets one, as this PC does.
  const other = createSecondPC(T), children = other.root.children.length;
  assert.equal(other.dress('7000d', [cooled('titan', at7000)]), false);
  assert.deepEqual([other.head === null, other.root.children.length, other.late.length], [true, children, 0]);
  assert.equal(other.dress('plain', [cooled('titan', [...CASE_PLAIN_COOLER.cpu])]), true);
  assert.deepEqual([other.head !== null, other.late.length], [true, 2]);
  assert.equal(other.dress('7000d', [cooled('titan', at7000)]), true);
  assert.deepEqual([other.head === null, other.cooler.root.visible], [true, true]);
});

test('a case or a head that cannot be built is left out, said once, and what its map names still stands', () => {
  const {createOwnPC} = second;
  const failing = file => {
    const Group = class extends T.Group {constructor() {if (new Error().stack.includes(`/${file}:`)) throw new Error(`no group in ${file}`); super();}};
    return new Proxy(T, {get: (target, key) => key === 'Group' ? Group : target[key]});
  };
  for (const [file, name, what] of [['case-7000d.js', '7000d', 'case'], ['case-plain.js', 'plain', 'plain case'], ['case-titan.js', 'plain', 'cooler']]) {
    const own = createOwnPC(failing(file)), said = [], warn = console.warn;
    console.warn = (...words) => said.push(words.map(String).join(' '));
    try {
      for (let n = 0; n < 3; n++) own.dress(name, [cooled('titan', [-110, 390, -11])]);
      own.dress(name === 'plain' ? '7000d' : 'plain', []); own.dress(name, [cooled('titan', [-110, 390, -11])]);
    } finally {console.warn = warn;}
    assert.equal(said.length, 1, `${file}: said once (${said.join(' / ')})`);
    assert.match(said[0], new RegExp(`^This PC: its ${what} could not be drawn`));
    assert.equal(own.drawing, name, `${file}: the page goes by the case its map names all the same`);
    if (what === 'cooler') assert.deepEqual([own.head === null, own.plain !== null], [true, true]);
    else assert.deepEqual([(name === '7000d' ? own.tower : own.plain) === null, own.head !== null], [true, true], `${file}: the head stands without its case`);
  }
});

test('what stands of this PC and why, in plain words, from what the app says of its own hubs', () => {
  const {ownPcStatus} = second;
  const fan = (name, place = null) => ({name, kind: 'qx', lights: 34, place}), fans = (placed, loose = 0) =>
    [...Array.from({length: placed}, (_, n) => fan(`C0DE-${n + 1}`, `front-${n + 1}`)), ...Array.from({length: loose}, (_, n) => fan(`C0DE-${n + 7}`))];
  const own = (more = {}) => ({machine: 'own', live: true, follows: 'own', mapped: true, case: 'plain', test: '', devices: fans(3), key: 'k', ...more});
  const brief = said => [said.state, said.text, said.bare, said.lit, said.devices, said.placed];
  // Not told yet; told nothing; no hub looked at; no case said: nothing can stand, and each says what to do.
  assert.deepEqual(brief(ownPcStatus(undefined)), ['unknown', 'Asking the lighting app', true, false, 0, 0]);
  assert.match(ownPcStatus(null).line, /^The lighting app does not say what is on this PC's fan hubs\. Is it running/);
  assert.match(ownPcStatus(own({mapped: false, live: false, case: '', devices: []})).line, /^The lighting app holds no fan hub of this PC: none is plugged in, or another program has it\./);
  const caseless = ownPcStatus(own({case: '', devices: fans(0, 3)}));
  assert.deepEqual([brief(caseless), /python3 -m ledlab\.machine case NAME/.test(caseless.line)], [['unknown', 'Its case is not said yet', true, false, 3, 0], true]);
  // Lit and whole: nothing to say.
  const posed = (devices = fans(3)) => devices.map(d => d.place ? {...d, at: [1, 2, 3]} : d);         // as the viewer tells a device it has a drawing for
  assert.deepEqual([brief(ownPcStatus(own({devices: posed()}))), ownPcStatus(own({devices: posed()})).line, ownPcStatus(own({devices: posed()})).where],
    [['ok', 'Lit as its hubs are', false, true, 3, 3], '', '3 of the 3 lit devices on its fan hubs have a place in its map.']);
  assert.equal(ownPcStatus(own({follows: 'master'})).text, 'Lit as its master plays');
  // Some or none placed: lit all the same, and the line says how many are left and how a place is given.
  assert.equal(ownPcStatus(own({devices: posed(fans(2, 1))})).line, '1 of the 3 lit devices on its fan hubs has no place in its map yet and is not drawn. A place is given on the mapper\'s page: /map, in a browser on this PC.');
  assert.match(ownPcStatus(own({devices: posed(fans(1, 4))})).line, /^4 of the 5 lit devices on its fan hubs have no place in its map yet and are not drawn\./);
  assert.equal(ownPcStatus(own({devices: fans(0, 4)})).line, 'Its map gives none of the 4 lit devices on its fan hubs a place yet, so none is drawn. A place is given on the mapper\'s page: /map, in a browser on this PC.');
  assert.match(ownPcStatus(own({devices: fans(0, 1)})).line, /^Its map gives the one lit device on its fan hubs no place yet, so it is not drawn\./);
  // A device that has a place and no drawing (the viewer tells no pose of a kind the map does not know) is not called unplaced, and nobody is told to place it.
  const strange = ownPcStatus(own({devices: [...posed(fans(2)), {name: 'C0DE-9', kind: 'other', lights: 9, place: 'top-1'}]}));
  assert.deepEqual([brief(strange), strange.line], [['ok', 'Lit as its hubs are', false, true, 3, 3], '1 of the 3 lit devices has a place and no drawing here: lit all the same, and listed at the top right.']);
  assert.equal(ownPcStatus(own({devices: []})).line, 'Nothing with lights is on this PC\'s fan hubs.');
  assert.deepEqual(brief(ownPcStatus(own({devices: [{name: 'C0DE-25', kind: 'other', lights: 0, place: null}]}))).slice(4), [0, 0], 'a device with no lights is not one of them');
  // Not held; a test picture; the still colour: what is drawn stands unlit, and the line says why.
  const lost = ownPcStatus(own({live: false, follows: null, devices: posed()}));
  assert.deepEqual([brief(lost), /^The lighting app does not hold this PC's fan hub right now, so what is drawn is unlit/.test(lost.line), /keeper\.log/.test(lost.line)],
    [['unknown', 'Not held right now', false, false, 3, 3], true, true]);
  assert.deepEqual(brief(ownPcStatus(own({test: 'split'}))).slice(0, 4), ['ok', 'Shows a test picture', false, false]);
  const still = ownPcStatus(own({follows: null, devices: posed(fans(2, 1))}));
  assert.deepEqual([brief(still).slice(0, 4), /still colour, not a theme.*1 of the 3 lit devices/.test(still.line)], [['unknown', 'Shows its still colour', false, false], true]);
  // Nothing it says names a maker or calls the plain box that PC's case.
  // ("which case it is in" is that PC's real case; no line may say that a case stands, or stands empty: what stands may be the plain box)
  for (const said of [ownPcStatus(undefined), ownPcStatus(null), caseless, lost, still, strange, ownPcStatus(own()), ownPcStatus(own({devices: fans(0, 4)}))])
    assert.doesNotMatch(`${said.text} ${said.where} ${said.line}`, /Corsair|7000D|iCUE|your case|its plain|its case|[Ii]ts own case|the case stands|Windows|other PC/);
});

test('the module is pure numbers and geometry: no page, network, storage or hardware', () => {
  const code = readFileSync(new URL('case-second-pc.js', assets), 'utf8').replace(/\/\/[^\n]*|\/\*[\s\S]*?\*\//g, '');
  for (const word of ['document', 'window', 'fetch', 'XMLHttpRequest', 'WebSocket', 'EventSource', 'localStorage', 'sessionStorage', 'indexedDB', 'navigator'])
    assert.ok(!code.includes(word), word);
});
