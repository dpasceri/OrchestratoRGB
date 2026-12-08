// The other PC's cooler standing in its drawn 7000D (case-second-cooler.js),
// built headless with the bundled three.js. These pin: the head on the B550's
// AM4 socket through the board's datum, its copper on the processor's lid and
// its bracket's screws on AM4's four holes; the sample build's arrangement
// (checked against a photograph of a real one): the head's tubes leaving on
// its left, toward the case's back, bending down, round the outside of the
// head's shell and under it, the upper one against its bottom and the lower
// one under that, and rising to the radiator's front end, under the screen
// all the way; the screen facing the glass and its picture upright
// once turned by `screen.turn`, the lit parts where the turned head puts
// them, all left dark here; the radiator in the top halfway between
// the two rows of fans the map has there (the map's own numbers, from
// kinds.py and fan_map.py's drawn_map), its fans' holes on theirs, cutting
// into neither row; the tubes from port to port at Corsair's 450 mm, never
// bending tighter than stated, clear of every fan, the radiator, the head,
// each other, the glass, the memory's four drawn sticks and the drawn board's
// parts; nothing below the board's face; each estimate and each of the
// build's words an argument that lays a whole cooler; and a part that fails
// leaving the rest standing.
// No browser, network or household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import { counted } from './build_work.mjs';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const assets = new URL('../ledlab/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const cooler = await import(new URL('case-second-cooler.js', assets));
const {createSecondCooler, AM4_LID, SECOND_COOLER_STACK, SECOND_COOLER_ROWS, SECOND_COOLER_SAID, SECOND_COOLER_ESTIMATES, SECOND_COOLER_ARRANGEMENT,
  SECOND_COOLER_LAY, SECOND_COOLER_BOARD, SECOND_COOLER_INFO} = cooler;
const {ATX_DATUM_7000D, CASE_7000D_MOUNTS, CASE_7000D_BODY, GLASS_7000D} = await import(new URL('case-7000d.js', assets));
const {createB550Tomahawk, B550_SOCKET, B550_RETENTION, B550_DIMM_SLOTS, B550_DIMM_RUN, b550Point} = await import(new URL('case-board-b550tomahawk.js', assets));
const {TITAN_DIMENSIONS, TITAN_RADIATOR_FANS, TITAN_SCREEN, portInWorld} = await import(new URL('case-titan.js', assets));
const {FAN_DEPTH} = await import(new URL('case-fans.js', assets));
const {RAM_MODELS} = await import(new URL('case-ram.js', assets));
const {createSecondRam} = await import(new URL('case-second-ram.js', assets));

// The map's own numbers: the stack, the case's top places, and where the 3D
// view draws six fans there, as a map's entries place them.
const MAP = JSON.parse(execFileSync('python3', ['-c', `
import json
from ledlab import kinds, fan_map
top = [('AB12-2', 'rx', 8, 'top-3', 'in', 45, 'outer'), ('AB12-3', 'lx', 18, 'top-3', 'out', 240, 'inner'),
       ('AB12-4', 'rx', 8, 'top-1', 'in', 45, 'outer'), ('AB12-5', 'lx', 18, 'top-2', 'in', 240, 'inner'),
       ('AB12-6', 'lx', 18, 'top-1', 'out', 240, 'inner'), ('AB12-7', 'rx', 8, 'top-2', 'in', 45, 'outer')]
told = {'case': '7000d', 'test': '', 'test_device': '', 'age': 0.0,
        'devices': [{'name': n, 'kind': k, 'lights': l, 'place': p, 'facing': f, 'turn': t, 'layer': y, 'air': None} for n, k, l, p, f, t, y in top]}
drawn = fan_map.drawn_map(told)
layers = {n: y for n, _, _, _, _, _, y in top}
print(json.dumps({'stack': kinds.STACK, 'top': [list(kinds.CASES['7000d'][f'top-{i}'].at) for i in (1, 2, 3)], 'out': list(kinds.CASES['7000d']['top-1'].out),
                  'outer': [d['pose']['at'] for n, d in drawn['devices'].items() if layers[n] == 'outer'],
                  'inner': [d['pose']['at'] for n, d in drawn['devices'].items() if layers[n] == 'inner']}))
`], {encoding: 'utf8', cwd: fileURLToPath(new URL('..', import.meta.url))}));

const datum = ATX_DATUM_7000D, R = TITAN_DIMENSIONS.tube.outer / 2, GLASS = GLASS_7000D.outer - GLASS_7000D.thickness;
const near = (a, b, tolerance, what) => assert.ok(Math.abs(a - b) <= tolerance, `${what}: ${a} against ${b} ± ${tolerance}`);
const close = (a, b, tolerance, what) => a.forEach((v, i) => near(v, b[i], tolerance, `${what}[${i}]`));
const named = (root, name) => {let found = null; root.traverse(o => {if (o.name === name) found = o;}); return found;};
const box = object => {object.updateMatrixWorld(true); return new T.Box3().setFromObject(object);};
const middle = object => box(object).getCenter(new T.Vector3()).toArray();
const boxDistance = (p, b) => Math.hypot(...['x', 'y', 'z'].map(k => Math.max(b.min[k] - p[k], 0, p[k] - b.max[k])));
// How far a point is outside the head's shell: seen through the glass the
// cap's rounded square, its corners a third of its width (case-titan.js),
// from the copper's face up to the cap's top (`b`, the cap's box so stretched).
const CORNER = TITAN_DIMENSIONS.pump.width / 3;
function shellDistance(p, b) {
  const qx = Math.abs(p.x - (b.min.x + b.max.x) / 2) - (b.max.x - b.min.x) / 2 + CORNER, qy = Math.abs(p.y - (b.min.y + b.max.y) / 2) - (b.max.y - b.min.y) / 2 + CORNER;
  const side = Math.hypot(Math.max(qx, 0), Math.max(qy, 0)) + Math.min(Math.max(qx, qy), 0) - CORNER, across = Math.max(b.min.z - p.z, p.z - b.max.z);
  return side > 0 && across > 0 ? Math.hypot(side, across) : Math.max(side, across);
}
const quietly = make => {const warn = console.warn; console.warn = () => {}; try {return make();} finally {console.warn = warn;}};
// A fan's frame where the map draws it: 120 across, FAN_DEPTH along the way it faces.
const fanBox = (at, facing, size = 120) => new T.Box3(new T.Vector3(...at.map((v, k) => v - (facing[k] ? FAN_DEPTH : size) / 2)), new T.Vector3(...at.map((v, k) => v + (facing[k] ? FAN_DEPTH : size) / 2)));
const TOP_FANS = [...MAP.outer, ...MAP.inner].map(at => fanBox(at, MAP.out));
const ALL_FANS = [...TOP_FANS, ...CASE_7000D_MOUNTS.front.fans[120].map(at => fanBox(at, CASE_7000D_MOUNTS.front.facing)),
  ...CASE_7000D_MOUNTS.rear.fans[140].map(at => fanBox(at, CASE_7000D_MOUNTS.rear.facing, 140))];
// The tightest bend of a tube drawn as cubic pieces, from each piece's own derivatives.
function tightest(curve) {
  let least = Infinity;
  for (const {v0, v1, v2, v3} of curve.curves) for (let k = 0; k <= 16; k++) {
    const u = k / 16, a = 1 - u;
    const d1 = v1.clone().sub(v0).multiplyScalar(3 * a * a).add(v2.clone().sub(v1).multiplyScalar(6 * a * u)).add(v3.clone().sub(v2).multiplyScalar(3 * u * u));
    const d2 = v2.clone().sub(v1.clone().multiplyScalar(2)).add(v0).multiplyScalar(6 * a).add(v3.clone().sub(v2.clone().multiplyScalar(2)).add(v1).multiplyScalar(6 * u));
    least = Math.min(least, d1.length() ** 3 / d1.clone().cross(d2).length());
  }
  return least;
}
// The drawn board's parts as the highest point over each 2 mm square of the
// case's x and y, and the highest under a tube's width at a point.
const BOARD = createB550Tomahawk(T, {datum});
const HEIGHT = (() => {
  BOARD.root.updateMatrixWorld(true);
  const STEP = 2, b = box(BOARD.root), x0 = b.min.x, y0 = b.min.y, nx = Math.ceil((b.max.x - x0) / STEP) + 1, ny = Math.ceil((b.max.y - y0) / STEP) + 1;
  const top = new Float32Array(nx * ny).fill(-Infinity), v = new T.Vector3();
  BOARD.root.traverse(o => {
    if (!o.isMesh) return;
    const p = o.geometry.attributes.position, index = o.geometry.index, n = index ? index.count : p.count;
    for (let i = 0; i < n; i += 3) {
      const t = [0, 1, 2].map(k => v.fromBufferAttribute(p, index ? index.getX(i + k) : i + k).applyMatrix4(o.matrixWorld).toArray());
      const h = Math.max(...t.map(q => q[2]));
      for (let a = Math.floor((Math.min(...t.map(q => q[0])) - x0) / STEP); a <= Math.floor((Math.max(...t.map(q => q[0])) - x0) / STEP); a++)
        for (let c = Math.floor((Math.min(...t.map(q => q[1])) - y0) / STEP); c <= Math.floor((Math.max(...t.map(q => q[1])) - y0) / STEP); c++) top[c * nx + a] = Math.max(top[c * nx + a], h);
    }
  });
  return (x, y) => {
    let h = -Infinity;
    for (let a = Math.floor((x - R - x0) / STEP); a <= Math.floor((x + R - x0) / STEP); a++)
      for (let c = Math.floor((y - R - y0) / STEP); c <= Math.floor((y + R - y0) / STEP); c++) if (a >= 0 && a < nx && c >= 0 && c < ny) h = Math.max(h, top[c * nx + a]);
    return h;
  };
})();
// The memory's sticks over their four slots, as tall as a Ripjaws V standing
// in its slot; and the four sticks as case-second-ram.js stands them.
const slots = Object.values(B550_DIMM_SLOTS);
const MEMORY = new T.Box3(new T.Vector3(...b550Point(datum, Math.min(...slots) - RAM_MODELS['Ripjaws V'].thickness / 2, B550_DIMM_RUN[1], 0)),
  new T.Vector3(...b550Point(datum, Math.max(...slots) + RAM_MODELS['Ripjaws V'].thickness / 2, B550_DIMM_RUN[0], SECOND_COOLER_BOARD.memory)));
const STICKS = createSecondRam(T, {datum}).sticks.map(stick => box(stick.root));

// Every tube laid where it does not fall short: ends on the ports and along
// them, Corsair's length, no bend tighter than stated, and clear of all.
function assertTubes(built, what, {sticks = STICKS} = {}) {
  assert.deepEqual(built.faults, [], `${what}: nothing failed`);
  assert.equal(built.tubes.length, 2, what);
  assert.ok(built.fit.short < .5, `${what}: falls short by ${built.fit.short} mm`);
  const heads = new Map(built.pump.ports.map(port => [port.name, portInWorld(T, built.pump.root, port)]));
  const ends = new Map(built.radiator.ports.map(port => [port.name, portInWorld(T, built.radiator.root, port)]));
  assert.deepEqual(built.tubes.map(t => t.from).sort(), [...heads.keys()].sort(), `${what}: one tube from each of the head's ports`);
  assert.deepEqual(built.tubes.map(t => t.to).sort(), [...ends.keys()].sort(), `${what}: one tube to each of the radiator's`);
  const cap = box(named(built.pump.root, 'TITAN · Cap side light')).expandByPoint(new T.Vector3(...built.seat.at))
    .expandByPoint(new T.Vector3(...built.seat.at).addScaledVector(new T.Vector3(0, 0, 1), TITAN_DIMENSIONS.pump.height));
  const body = box(named(built.radiator.root, 'TITAN radiator · Body'));
  const samples = built.tubes.map(tube => {
    const from = heads.get(tube.from), to = ends.get(tube.to);
    close(tube.curve.getPoint(0).toArray(), from.position, 1e-6, `${what}: its start on the head's port`);
    close(tube.curve.getPoint(1).toArray(), to.position, 1e-6, `${what}: its end on the radiator's port`);
    assert.ok(tube.curve.getTangent(0).dot(new T.Vector3(...from.direction)) > .999, `${what}: it leaves the head's port along it`);
    assert.ok(tube.curve.getTangent(1).dot(new T.Vector3(...to.direction)) < -.999, `${what}: it reaches the radiator's port along it`);
    near(tube.length, TITAN_DIMENSIONS.tube.length, 1, `${what}: Corsair's tube length`);
    assert.ok(tightest(tube.curve) >= SECOND_COOLER_LAY.bend, `${what}: bends to ${tightest(tube.curve).toFixed(1)} mm`);
    assert.ok(tube.mesh.geometry.attributes.position.array.every(Number.isFinite), what);
    return tube.curve.getSpacedPoints(400);
  });
  for (const points of samples) for (const p of points) {
    for (const fan of ALL_FANS) assert.ok(boxDistance(p, fan) >= R, `${what}: through a fan at ${p.toArray()}`);
    assert.ok(boxDistance(p, body) >= R, `${what}: through the radiator at ${p.toArray()}`);
    assert.ok(shellDistance(p, cap) >= R, `${what}: through the head at ${p.toArray()}`);
    assert.ok(boxDistance(p, MEMORY) >= R, `${what}: through the memory at ${p.toArray()}`);
    for (const stick of sticks) assert.ok(boxDistance(p, stick) >= R, `${what}: through a memory stick at ${p.toArray()}`);
    assert.ok(p.z + R <= GLASS, `${what}: into the glass at ${p.toArray()}`);
    assert.ok(p.z - R >= HEIGHT(p.x, p.y), `${what}: into the board's parts at ${p.toArray()}`);
  }
  let apart = Infinity;
  for (const p of samples[0]) for (const q of samples[1]) apart = Math.min(apart, p.distanceTo(q));
  assert.ok(apart >= 2 * R, `${what}: the tubes through each other (${apart.toFixed(2)} mm between their middles)`);
}

const { value: BUILT, work: BUILD_WORK, ms: BUILD_MS } = counted(T, () => createSecondCooler(T));
// The head's shell as the glass sees it (the cap's 78 mm outline), and the screen's round.
const SHELL = box(named(BUILT.pump.root, 'TITAN · Cap side light'));
const SCREEN_R = TITAN_SCREEN.visibleDiameter / 2;
const lowest = tube => tube.curve.getSpacedPoints(400).reduce((low, p) => p.y < low.y ? p : low);
const byPort = (built, word) => built.tubes.find(tube => tube.from.includes(word));

test('the head stands on the socket: its copper on the processor\'s lid, its bracket\'s screws on AM4\'s four holes, through the board\'s datum', () => {
  const {seat, pump} = BUILT;
  assert.equal(AM4_LID, 7.98);
  close(seat.at, b550Point(datum, B550_RETENTION.u, B550_RETENTION.v, AM4_LID), 1e-9, 'the copper\'s middle');
  // The holes' middle is the socket's to half a millimetre in the board's plane.
  const socket = b550Point(datum, B550_SOCKET.u, B550_SOCKET.v);
  near(seat.at[0], socket[0], .5, 'over the socket along the board'); near(seat.at[1], socket[1], .5, 'over the socket up the board');
  near(box(named(pump.root, 'TITAN · Copper')).min.z, datum.face + AM4_LID, .01, 'the copper\'s face on the lid');
  // The head's screws, 54 apart across its tube side and 90 along it (case-titan.js), land on the board's four holes.
  const {u, v, du, dv} = B550_RETENTION;
  const holes = [[-1, -1], [-1, 1], [1, -1], [1, 1]].map(([a, b]) => b550Point(datum, u + a * du, v + b * dv, AM4_LID));
  for (const [a, b] of [[-1, -1], [-1, 1], [1, -1], [1, 1]]) {
    const screw = pump.root.localToWorld(new T.Vector3(a * du, 0, b * dv)).toArray();
    assert.ok(holes.some(hole => Math.hypot(...hole.map((h, k) => h - screw[k])) < 1e-6), `a screw at ${screw} on no hole`);
  }
  // A board seated elsewhere carries the head with it, and the tubes still reach.
  const moved = {rear: datum.rear + 17.6, top: datum.top - 4.5, face: datum.face + 1};
  const other = createSecondCooler(T, {datum: moved});
  close(other.seat.at, BUILT.seat.at.map((n, k) => n + [17.6, -4.5, 1][k]), 1e-9, 'moved with the datum');
  assert.ok(other.fit.short < .5 && other.tubes.length === 2, `the tubes reach a head moved with its board (${other.fit.short} mm short)`);
});

test('the sample build\'s arrangement: the head\'s tubes leave on its left, toward the case\'s back, and bend down', () => {
  assert.deepEqual({...SECOND_COOLER_SAID}, {head: 'rear', tubesAt: 'front'});
  const {seat, pump} = BUILT;
  for (const port of pump.ports) {
    const {position, direction} = portInWorld(T, pump.root, port);
    // Out of the head's back face, left of its shell seen through the glass (the case's front is to the right).
    assert.ok(position[0] < SHELL.min.x && position[0] < seat.at[0] - 35, `the port ${port.name} at ${position} is on the head's left`);
    near(direction[0], 0, 1e-6, 'an elbow turns about the way out of the head: nothing toward the front');
    assert.ok(direction[1] < -.5 && direction[2] > .5, `the ${port.name} leaves down and toward the glass: ${direction}`);
  }
  // The sockets face down, the head turned half round from `head: 'front'`.
  assert.ok(box(named(pump.root, 'TITAN · Steel and gold')).min.y < seat.at[1] - 25, 'the USB-C\'s steel rim below the head\'s middle');
  for (const tube of BUILT.tubes) {
    const from = tube.curve.getPoint(0), low = lowest(tube);
    assert.ok(tube.curve.getTangent(0).y < -.5, `the tube from the ${tube.from} sets off downward`);
    assert.ok(low.y < from.y - 10, `the tube from the ${tube.from} dips below its port: ${low.y} against ${from.y}`);
  }
});

test('the tubes go round the outside of the head\'s shell and under it, and angle up to the radiator\'s front end, under the screen', () => {
  assert.equal(BUILT.fit.way, 'round');
  const {screen} = BUILT, flat = [SHELL.min.x + CORNER, SHELL.max.x - CORNER];
  for (const tube of BUILT.tubes) {
    const points = tube.curve.getSpacedPoints(400);
    // From the head's left to the radiator's end on its right, across the
    // shell's span under it: below its bottom, so nowhere over the cap seen
    // through the glass, as the photograph has them.
    assert.ok(points[0].x < SHELL.min.x && points.at(-1).x > SHELL.max.x, `the tube from the ${tube.from} crosses the shell's span`);
    const under = points.filter(q => q.x > flat[0] && q.x < flat[1]);
    assert.ok(under.length > 10, `the tube from the ${tube.from} passes under the shell's flat bottom`);
    for (const p of under) assert.ok(p.y < SHELL.min.y - R, `under the shell, not in front of it, at ${p.toArray()}`);
    for (const p of points.filter(q => q.x > SHELL.min.x - R && q.x < SHELL.max.x + R)) {
      assert.ok(p.y < screen.centre[1] - R, `round the shell's foot, below the screen's middle, at ${p.toArray()}`);
      // Under the screen seen straight through the glass.
      const off = Math.abs(p.x - screen.centre[0]);
      if (off < SCREEN_R) assert.ok(p.y + R <= screen.centre[1] - Math.sqrt(SCREEN_R ** 2 - off ** 2), `across the screen at ${p.toArray()}`);
    }
    // Down to the dip, then up all the way to the radiator's port.
    const k = points.reduce((low, p, i) => p.y < points[low].y ? i : low, 0);
    for (let i = 1; i <= k; i++) assert.ok(points[i].y <= points[i - 1].y + .5, `the tube from the ${tube.from} goes down to its dip, at ${points[i].toArray()}`);
    for (let i = k + 1; i < points.length; i++) assert.ok(points[i].y >= points[i - 1].y - .5, `the tube from the ${tube.from} angles up from its dip, at ${points[i].toArray()}`);
    const end = BUILT.radiator.ports.map(port => portInWorld(T, BUILT.radiator.root, port)).find(port => points.at(-1).distanceTo(new T.Vector3(...port.position)) < 1e-6);
    assert.ok(end.position[0] > Math.max(...MAP.outer.map(at => at[0])), 'at the radiator\'s front end');
  }
});

test('under the head the upper tube lies against the shell\'s bottom and the lower one under it, as deep as the dip and no deeper', () => {
  assert.equal(SECOND_COOLER_ESTIMATES.dip, 18);
  const floor = SHELL.min.y - SECOND_COOLER_ESTIMATES.dip, lower = byPort(BUILT, 'nearer'), upper = byPort(BUILT, 'away');
  // The lower port's tube: its middle down to the dip and no further (half the clearance a tube keeps, as `fit` allows).
  const low = lowest(lower).y;
  assert.ok(low >= floor - SECOND_COOLER_LAY.clear / 2 && low <= floor + 2, `the lower tube's lowest middle at ${low}, the dip at ${floor}`);
  // The upper one rides above it, against the shell's bottom where it passes under its flat part.
  assert.ok(lowest(upper).y > low + 5, `the upper tube above the lower through the dip: ${lowest(upper).y} over ${low}`);
  const flat = upper.curve.getSpacedPoints(400).filter(q => q.x > SHELL.min.x + CORNER && q.x < SHELL.max.x - CORNER);
  for (const p of flat) assert.ok(SHELL.min.y - (p.y + R) <= 6, `the upper tube against the shell's bottom: its top ${(SHELL.min.y - p.y - R).toFixed(1)} mm under it at ${p.toArray()}`);
  // A deeper dip is an argument too: the lower tube follows it.
  const deeper = createSecondCooler(T, {dip: 24});
  assertTubes(deeper, 'a 24 mm dip');
  near(lowest(byPort(deeper, 'nearer')).y, SHELL.min.y - 24, 1.5, 'the lower tube 24 mm under the shell');
  // With no limit the tubes rest a little deeper.
  const free = createSecondCooler(T, {dip: null});
  assertTubes(free, 'no limit on the dip');
  assert.ok(lowest(byPort(free, 'nearer')).y <= floor + 1, 'with no limit, at least as deep');
});

test('the screen faces the glass, its picture upright to someone looking through it once turned by screen.turn; it and the lit parts stay dark for the lead', () => {
  const {screen, pump, seat} = BUILT;
  assert.deepEqual(Object.keys(pump).sort(), ['lights', 'ports', 'root', 'screen'], 'createTitanPump\'s own result');
  assert.equal(screen.mesh, pump.screen);
  close(screen.normal, [0, 0, 1], 1e-9, 'facing the glass');
  // The picture as case-titan.js lays it stands on its head with the sockets down; turned half round it stands upright.
  close(screen.up, [0, -1, 0], 1e-9, 'its picture\'s up as laid'); assert.equal(screen.turn, 180);
  const upright = new T.Vector3(...screen.up).applyAxisAngle(new T.Vector3(...screen.normal), -screen.turn * Math.PI / 180);
  close(upright.toArray(), [0, 1, 0], 1e-9, 'turned clockwise by screen.turn, seen facing the screen, its up is up');
  assert.ok(screen.centre[2] > datum.face && screen.centre[2] < GLASS, `between the board and the glass: ${screen.centre}`);
  close(box(pump.screen).getCenter(new T.Vector3()).toArray(), screen.centre, 1e-3, 'where the glass is');
  assert.deepEqual(pump.screen.material.emissive.toArray(), [0, 0, 0]);
  assert.ok(!pump.screen.material.map && !pump.screen.material.emissiveMap, 'nothing drawn on it');
  assert.deepEqual(pump.lights.map(l => l.name), ['ring', 'skirt', 'top']);
  for (const light of pump.lights) assert.deepEqual(light.mesh.material.emissive.toArray(), [0, 0, 0], `${light.name} is dark`);
  // The lit parts where the turned head puts them: the cap's middle 7.6 mm
  // toward the case's front of the copper's, the skirt's u starting on the
  // tube side, the head's left.
  const capAxis = [seat.at[0] + 7.6, seat.at[1]];
  for (const name of ['TITAN · Cap side light', 'TITAN · Screen ring light', 'TITAN · Cap top light', 'TITAN · Screen']) close(middle(named(pump.root, name)).slice(0, 2), capAxis, 1e-3, `${name} on the cap's axis`);
  close(middle(named(pump.root, 'TITAN · Cap side light')), [-109.95, 390.5, -10.77], .01, 'the cap side light\'s middle');
  close(middle(named(pump.root, 'TITAN · Screen ring light')), [-109.95, 390.5, 3.98], .01, 'the screen ring light\'s middle');
  const skirt = named(pump.root, 'TITAN · Cap side light'), uv = skirt.geometry.attributes.uv, at = new T.Vector3();
  for (let i = 0; i < uv.count; i++) if (uv.getX(i) === 0) {
    at.fromBufferAttribute(skirt.geometry.attributes.position, i).applyMatrix4(skirt.matrixWorld);
    assert.ok(at.x < capAxis[0] - 30 && Math.abs(at.y - capAxis[1]) < 1, `the skirt's u starts on the head's left: ${at.toArray()}`);
  }
  // Turned to the front, the picture stands as laid.
  const first = createSecondCooler(T, {head: 'front'});
  assert.equal(first.screen.turn, 0); close(first.screen.up, [0, 1, 0], 1e-9, 'as laid');
  close(middle(named(first.pump.root, 'TITAN · Cap side light')).slice(0, 2), [seat.at[0] - 7.6, seat.at[1]], 1e-3, 'the cap behind the copper\'s middle');
  assert.equal(SECOND_COOLER_INFO.model, 'Corsair iCUE LINK TITAN 360 RX LCD');
});

test('the radiator lies in the top halfway between the map\'s two rows of fans, its fans\' holes on theirs, cutting into neither', () => {
  const {radiator} = BUILT;
  const byX = rows => [...rows].sort((a, b) => a[0] - b[0]);
  assert.equal(SECOND_COOLER_STACK, MAP.stack, 'kinds.STACK: a fan and the radiator');
  assert.deepEqual(byX(SECOND_COOLER_ROWS.outer), byX(MAP.top), 'the case\'s top places, kinds.py\'s top-1 to top-3');
  assert.deepEqual(byX(SECOND_COOLER_ROWS.outer), byX(MAP.outer), 'where the map draws the outer row');
  assert.deepEqual(byX(SECOND_COOLER_ROWS.inner), byX(MAP.inner), 'where the map draws the inner row');
  const body = box(named(radiator.root, 'TITAN radiator · Body')), ferrules = box(named(radiator.root, 'TITAN radiator · Ferrules'));
  // Touching both rows: its end tanks' rounded edges stand 0.03 mm proud of
  // its 27 mm as case-titan.js draws them, which this allows.
  const outerFace = Math.min(...MAP.outer.map(at => at[1])) - FAN_DEPTH / 2, innerFace = Math.max(...MAP.inner.map(at => at[1])) + FAN_DEPTH / 2, touch = .05;
  assert.ok(body.min.y >= innerFace - touch && body.max.y <= outerFace + touch, `between the rows: ${body.min.y} to ${body.max.y}, the rows' faces ${innerFace} and ${outerFace}`);
  near((body.min.y + body.max.y) / 2, (innerFace + outerFace) / 2, 1e-6, 'halfway between them');
  near(body.max.y - body.min.y, TITAN_DIMENSIONS.radiator.thickness, .1, 'its thickness');
  for (const fan of TOP_FANS) {
    for (const part of [body, ferrules]) {
      const overlap = part.clone().intersect(fan), size = overlap.isEmpty() ? new T.Vector3() : overlap.getSize(new T.Vector3());
      assert.ok(Math.min(size.x, size.y, size.z) <= touch, `${part === body ? 'the body' : 'a ferrule'} cuts into a fan at ${fan.getCenter(new T.Vector3()).toArray()}`);
    }
  }
  // Each of its fans' middles halfway between an outer fan and the inner one under it.
  for (const along of TITAN_RADIATOR_FANS) {
    const middle = radiator.root.localToWorld(new T.Vector3(along, 0, 0)).toArray();
    assert.ok(MAP.outer.some(o => MAP.inner.some(i => Math.hypot(...middle.map((m, k) => m - (o[k] + i[k]) / 2)) < .01)), `its fan at ${middle} on no pair of the map's fans`);
  }
  // In the case's top, its ports facing down into the case at its front end.
  const whole = box(radiator.root);
  assert.ok(whole.min.x > CASE_7000D_BODY.rear && whole.max.x < CASE_7000D_BODY.front && whole.max.y < CASE_7000D_BODY.top
    && Math.max(-whole.min.z, whole.max.z) < CASE_7000D_BODY.half, 'inside the case');
  for (const port of radiator.ports) {
    const {position, direction} = portInWorld(T, radiator.root, port);
    close(direction, [0, -1, 0], 1e-9, 'its port faces down');
    assert.ok(position[0] > Math.max(...MAP.outer.map(at => at[0])) + 60, `its port beyond the front fan: ${position}`);
  }
});

test('the tubes run from port to port at Corsair\'s length, bend no tighter than stated, and keep clear of the fans, the radiator, the head, each other, the glass, the memory and the board', () => {
  assertTubes(BUILT, 'the sample build\'s arrangement');
  // Handed the drawn board, they keep clear of its own parts just the same.
  assertTubes(createSecondCooler(T, {board: BOARD.root}), 'with the drawn board');
  // The pairing of the ports is the one whose tubes do not cross, the same as with the head turned to the front.
  const pairs = built => Object.fromEntries(built.tubes.map(tube => [tube.from, tube.to]));
  assert.deepEqual(pairs(BUILT), pairs(createSecondCooler(T, {head: 'front'})));
});

test('nothing of the cooler stands below the board\'s face, outside the case or in the glass', () => {
  const whole = box(BUILT.root);
  assert.ok(whole.min.z >= datum.face, `its lowest at ${whole.min.z}, the board's face at ${datum.face}`);
  assert.ok(whole.max.z <= GLASS, `its highest toward the glass at ${whole.max.z}`);
  assert.ok(whole.min.x > CASE_7000D_BODY.rear && whole.max.x < CASE_7000D_BODY.front && whole.min.y > CASE_7000D_BODY.bottom && whole.max.y < CASE_7000D_BODY.top);
  assert.equal(BUILT.root.position.lengthSq() + BUILT.root.rotation.x ** 2 + BUILT.root.rotation.y ** 2 + BUILT.root.rotation.z ** 2, 0, 'at the case\'s origin');
});

test('what the build says and each estimate are arguments, and each other arrangement lays a whole cooler', () => {
  assert.deepEqual({...SECOND_COOLER_ESTIMATES}, {swivel: -45, dip: 18});
  assert.deepEqual({...SECOND_COOLER_ARRANGEMENT}, {head: 'rear', tubesAt: 'front', swivel: -45, dip: 18});
  assert.deepEqual(BUILT.root.userData.arrangement, {tubesAt: 'front', head: 'rear', swivel: -45, dip: 18});
  // The head turned to the front (its elbows up the
  // board), the radiator's tubes at its back end, the elbows as shipped or
  // turned apart or up, and the head turned to the front with the radiator's
  // end at the back.
  const ways = {};
  for (const options of [{head: 'front'}, {tubesAt: 'rear', swivel: 45}, {swivel: 0}, {swivel: [-45, 0]}, {swivel: 45}, {head: 'front', tubesAt: 'rear'}]) {
    const built = createSecondCooler(T, options);
    assertTubes(built, JSON.stringify(options));
    ways[JSON.stringify(options)] = built.fit.way;
    if (options.tubesAt === 'rear') for (const port of built.radiator.ports)
      assert.ok(portInWorld(T, built.radiator.root, port).position[0] < Math.min(...MAP.outer.map(at => at[0])) - 60, 'its ports at the back end');
  }
  // Round the shell first only where the tubes leave away from the radiator's
  // end and bend down; where that does not lay, the other ways do.
  assert.deepEqual(ways, {'{"head":"front"}': 'curve', '{"tubesAt":"rear","swivel":45}': 'curve', '{"swivel":0}': 'curve', '{"swivel":[-45,0]}': 'round',
    '{"swivel":45}': 'curve', '{"head":"front","tubesAt":"rear"}': 'curve'});
  // The rows as the map draws them, in its own order, lay it in the same place.
  const fromMap = createSecondCooler(T, {rows: {outer: MAP.outer, inner: [...MAP.inner].reverse()}});
  close(fromMap.radiator.root.position.toArray(), BUILT.radiator.root.position.toArray(), 1e-9, 'from the map\'s rows');
  // An arrangement no cooler can take is laid as best it goes, and says so.
  const impossible = createSecondCooler(T, {swivel: [-90, -90]});
  assert.ok(impossible.fit.short > .5, `both elbows down, one tube runs into the other elbow: ${impossible.fit.short} mm`);
});

test('a part that cannot be built is left out and named; the rest stand', () => {
  const parts = built => built.root.children.map(o => o.name);
  const radiatorOnly = quietly(() => createSecondCooler(T, {head: 'up'}));
  assert.deepEqual(radiatorOnly.faults, ['pump']);
  assert.ok(radiatorOnly.radiator && !radiatorOnly.pump && radiatorOnly.tubes.length === 0 && radiatorOnly.fit === null);
  assert.deepEqual(parts(radiatorOnly), ['iCUE LINK TITAN 360 radiator']);
  const pumpOnly = quietly(() => createSecondCooler(T, {tubesAt: 'side'}));
  assert.deepEqual(pumpOnly.faults, ['radiator']);
  assert.deepEqual(parts(pumpOnly), ['iCUE LINK TITAN 360 pump']);
  assert.equal(pumpOnly.screen.turn, 180, 'its screen still stands');
  assert.deepEqual(quietly(() => createSecondCooler(T, {datum: {rear: 0, top: 0}})).faults, ['pump']);
  assert.deepEqual(quietly(() => createSecondCooler(T, {swivel: NaN})).faults, ['pump']);
  assert.deepEqual(quietly(() => createSecondCooler(T, {rows: {outer: MAP.outer, inner: MAP.inner.slice(1)}})).faults, ['radiator']);
  // A dip that is not a number: the head and the radiator stand without their tubes.
  const noDip = quietly(() => createSecondCooler(T, {dip: 'deep'}));
  assert.deepEqual(noDip.faults, ['tubes']);
  assert.deepEqual(parts(noDip), ['iCUE LINK TITAN 360 pump', 'iCUE LINK TITAN 360 radiator']);
  // Nothing to draw the tubes with: the head and the radiator stand without them.
  const noTubes = quietly(() => createSecondCooler({...T, TubeGeometry: class {constructor() {throw new Error('no tubes here');}}}));
  assert.deepEqual(noTubes.faults, ['tubes']);
  assert.deepEqual(parts(noTubes), ['iCUE LINK TITAN 360 pump', 'iCUE LINK TITAN 360 radiator']);
});

test('it builds headless in a blink, every number finite, in a few draws; pure geometry', () => {
  // What it makes, counted (build_work.mjs): about 1.0 million numbers. And how
  // long its first build takes, as this thread's processor time: within its 1.5 s.
  assert.ok(BUILD_WORK <= 7_000_000, `${BUILD_WORK} numbers made`);
  assert.ok(BUILD_MS < 1500, `built in ${Math.round(BUILD_MS)} ms of processor time`);
  let draws = 0, triangles = 0;
  BUILT.root.traverse(o => {
    if (!o.isMesh) return;
    draws++; triangles += (o.geometry.index ? o.geometry.index.count : o.geometry.attributes.position.count) / 3;
    for (const [name, attribute] of Object.entries(o.geometry.attributes)) assert.ok(attribute.array.every(Number.isFinite), `${o.name}: ${name}`);
  });
  assert.ok(draws <= 16, `${draws} draws`); assert.ok(triangles <= 50000, `${triangles} triangles`);
  const source = readFileSync(new URL('case-second-cooler.js', assets), 'utf8').replace(/\/\*[\s\S]*?\*\/|\/\/.*$/gm, '');
  for (const word of ['document', 'window', 'fetch(', 'localStorage', 'sessionStorage', 'indexedDB', 'WebSocket', 'XMLHttpRequest', 'CanvasTexture', 'VideoTexture', 'Math.random'])
    assert.ok(!source.includes(word), `uses ${word}`);
});
