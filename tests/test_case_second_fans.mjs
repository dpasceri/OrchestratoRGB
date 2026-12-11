// A slave's fans as the 3D view stands them in its case (case-second-fans.js), built
// headless with the bundled three.js from what the stream's `machines` event carries: a fan
// of the map is one of the traced 120 mm fans, its rings as its entry gives them, and nothing
// but a fan is drawn. No browser, network or household data.
import test from 'node:test';
import assert from 'node:assert/strict';

const assets = new URL('../orchestratorgb/page/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {createSecondFans, secondFanPlan, secondFanSize, SECOND_FAN_KINDS, SECOND_FAN_SIZE} = await import(new URL('case-second-fans.js', assets));
const {createFan} = await import(new URL('case-fans.js', assets));

// As fan_map.py's stream_machines sends them (a real map's entries).
const device = more => ({name: '34CD-1', kind: 'qx', lights: 34, place: 'tray-1', layer: 'outer', air: 'intake',
  at: [153.2, 490.5, -98.5], up: [0, 1, 0], lit: [0, 0, -1], out: [0, 0, -1], rings: [[135, 1], [225, -1], [135, 1], [225, -1]], colours: null, ...more});
const rear = device({name: 'AB12-1', place: 'rear-1', air: 'exhaust', at: [-251, 420.3, 40.8], lit: [1, 0, 0], out: [-1, 0, 0], rings: [[165, 1], [255, -1], [165, 1], [255, -1]]});
const topRx = device({name: 'AB12-2', kind: 'rx', lights: 8, place: 'top-3', air: 'exhaust', at: [-135, 556, 0], up: [1, 0, 0], lit: [0, -1, 0], out: [0, 1, 0], rings: [[45, 1]]});
const topLx = device({name: 'AB12-5', kind: 'lx', lights: 18, place: 'top-2', layer: 'inner', air: 'intake', at: [-15, 504, 0], up: [1, 0, 0], lit: [0, -1, 0], out: [0, 1, 0], rings: [[240, 1], [240, 1]]});
const cooler = device({name: '34CD-13', kind: 'titan', lights: 20, place: 'cpu', air: null, at: [-120, 400, -40], lit: [0, 0, 1], out: [0, 0, 1], rings: [[342, 1]]});
const near = (a, b, what) => a.forEach((n, i) => assert.ok(Math.abs(n - b[i]) < 1e-6, `${what}: ${a} against ${b}`));

// A made-up map's entry, arranged like no PC's: a QX on the glass side, its rings started a quarter and a half turn round.
const madeUp = more => device({name: 'F00D-1', place: 'glass-2', at: [20, 300, 110], lit: [0, 0, 1], out: [0, 0, 1], rings: [[90, 1], [180, -1], [90, 1], [180, -1]], ...more});

test('a fan of the map is one of the traced 120 mm fans, and nothing else is drawn', () => {
  assert.deepEqual({...SECOND_FAN_KINDS}, {qx: 'QX', lx: 'LX', rx: 'RX'});
  assert.equal(SECOND_FAN_SIZE, 120);
  const plan = secondFanPlan(madeUp());
  assert.deepEqual([plan.id, plan.name, plan.kind, plan.size, plan.lights], ['second:F00D-1', 'F00D-1', 'QX', 120, 34]);
  assert.deepEqual(plan.rings, [{start: 90, turn: 1}, {start: 180, turn: -1}, {start: 90, turn: 1}, {start: 180, turn: -1}]);
  assert.equal(secondFanPlan(madeUp({name: 'F00D-13', kind: 'titan', lights: 20, place: 'cpu', air: null, rings: [[10, 1]]})), null);   // a cooler and its cap: not drawn here
  for (const not of [null, {}, madeUp({kind: 'toString'}), madeUp({kind: 'cap'}), madeUp({at: [1, 2]}), madeUp({lit: [0, 0, NaN]}),
    madeUp({up: [0, 0, 1]}),                                           // up along the lit face's way: no frame
    madeUp({name: 7})]) assert.equal(secondFanPlan(not), null);
  assert.equal(secondFanPlan(madeUp({rings: [[90, 2]]})).rings, undefined);      // rings that are not rings: createFan's plain order
});
