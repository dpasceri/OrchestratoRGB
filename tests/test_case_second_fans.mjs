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
  assert.deepEqual({...SECOND_FAN_KINDS}, {qx: 'QX', lx: 'LX', rx: 'RX', fan120: 'FAN', fan140: 'FAN', fan200: 'FAN'});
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

test('a fan stands at the size its owner said where its kind is drawn at that size: a QX or an LX at 140 or 200, an RX as a 120', () => {
  for (const [kind, size, drawn] of [['QX', 140, 140], ['QX', 200, 200], ['LX', 140, 140], ['LX', 200, 200], ['RX', 140, 120], ['RX', 200, 120],
    ['QX', 120, 120], ['QX', 130, 120], ['QX', '200', 120], ['QX', 200.5, 120], ['QX', true, 120], ['QX', null, 120], ['QX', undefined, 120]])
    assert.equal(secondFanSize(kind, size), drawn, `${kind} said to be ${size}`);
  // A QX said to be a 200 is built anew as the QX of that size, where the map puts it and turned as it says; said to
  // be a 120 again, it is a 120 again.
  const fans = createSecondFans(T, new T.Group());
  fans.set({devices: [madeUp()]});
  const small = fans.views.get('F00D-1');
  assert.equal(fans.set({devices: [madeUp({size: 200})]}), true);
  const big = fans.views.get('F00D-1'), own = createFan(T, {kind: 'QX', size: 200}, {position: [0, 0, 0], rotation: [0, 0, 0], airflow: -1});
  assert.notEqual(big, small);
  assert.deepEqual([small.size, big.size, big.ledCount], [120, 200, 34]);
  assert.equal(big.frame.geometry, own.frame.geometry);
  near(big.root.position.toArray(), madeUp().at, 'the 200 stands at its place');
  assert.deepEqual(big.rings, madeUp().rings.map(([start, turn]) => ({start, turn})));
  fans.set({devices: [madeUp({size: 120})]});
  assert.equal(fans.views.get('F00D-1').size, 120);
});

test('a plain fan of the map (one on a plug of a board\'s light chip) stands as a plain fan of its size, its one ring lit as told', () => {
  // As fan_map.py sends one: its kind is its size (kinds.PLAIN), and so is its `size`; one ring of as many lights as it has.
  const plain = madeUp({name: '8297-2', kind: 'fan140', lights: 16, size: 140, rings: [[90, 1]]});
  const plan = secondFanPlan(plain);
  assert.deepEqual([plan.kind, plan.size, plan.lights, plan.rings], ['FAN', 140, 16, [{start: 90, turn: 1}]]);
  assert.equal(secondFanSize('FAN', 200), 200);
  const fans = createSecondFans(T, new T.Group());
  assert.equal(fans.set({devices: [plain, madeUp()], key: 'k'}), true);
  const view = fans.views.get('8297-2');
  assert.deepEqual([view.size, view.ledCount, view.segments], [140, 16, [[0, 16, 0]]]);
  near(view.root.position.toArray(), plain.at, 'it stands where the map puts it');
  // lit by a frame of the machine's own, its lights after the QX's in the machine's order
  const rgb = new Uint8Array(3 * (16 + 34));
  for (let i = 0; i < 16; i++) rgb.set([200, 10 * i, 5], 3 * i);
  assert.equal(fans.light('k', rgb), true);
  assert.equal(view.live, true);
  // a plain fan says how many lights it has; without that there is none to draw
  assert.throws(() => createFan(T, {kind: 'FAN', size: 120}, {position: [0, 0, 0], rotation: [0, 0, 0], airflow: -1}), /as many lights as it has/);
  const alone = createFan(T, {kind: 'FAN', size: 200, ledCount: 9}, {position: [0, 0, 0], rotation: [0, 0, 0], airflow: 1});
  assert.deepEqual([alone.size, alone.ledCount, alone.segments], [200, 9, [[0, 9, 0]]]);
});
