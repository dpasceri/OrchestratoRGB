// The other PC's cooler standing in its drawn 7000D (case-second-cooler.js), built headless
// with the bundled three.js: the head on the B550's AM4 socket through the board's datum,
// its copper on the processor's lid and its bracket's screws on AM4's four holes, and a
// board seated elsewhere carrying the head with it, its tubes still reaching.
// No browser, network or household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import { counted } from './build_work.mjs';
import { execFileSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const assets = new URL('../orchestratorgb/page/', import.meta.url);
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
from orchestratorgb.map import kinds
from orchestratorgb.page import fan_map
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
