// A slave's fans as the 3D view stands them in its case (case-second-fans.js),
// built headless with the bundled three.js from what the stream's `machines` event
// carries. These pin that a fan stands where its map says, its lit face and its up
// the map's, its blades the way the owner's word on intake or exhaust has them; that
// nothing but a fan is drawn; that a map which did not change builds nothing anew;
// and that one device which cannot be drawn does not take the others with it.
// No browser, network or household data.
import test from 'node:test';
import assert from 'node:assert/strict';

const assets = new URL('../ledlab/', import.meta.url);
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

test('a fan of the map is one of the traced 120 mm fans, and nothing else is drawn', () => {
  assert.deepEqual({...SECOND_FAN_KINDS}, {qx: 'QX', lx: 'LX', rx: 'RX'});
  assert.equal(SECOND_FAN_SIZE, 120);
  const plan = secondFanPlan(device());
  assert.deepEqual([plan.id, plan.name, plan.kind, plan.size, plan.lights], ['second:34CD-1', '34CD-1', 'QX', 120, 34]);
  assert.deepEqual(plan.rings, [{start: 135, turn: 1}, {start: 225, turn: -1}, {start: 135, turn: 1}, {start: 225, turn: -1}]);
  assert.equal(secondFanPlan(cooler), null);                          // the cooler and its cap: not drawn here
  for (const not of [null, {}, device({kind: 'toString'}), device({kind: 'cap'}), device({at: [1, 2]}), device({lit: [0, 0, NaN]}),
    device({up: [0, 0, 1]}),                                           // up along the lit face's way: no frame
    device({name: 7})]) assert.equal(secondFanPlan(not), null);
  assert.equal(secondFanPlan(device({rings: [[135, 2]]})).rings, undefined);      // rings that are not rings: createFan's plain order
});

test('its own +Z is the lit face, its +Y the place\'s up, its +X to the right of someone looking at the lit face', () => {
  for (const one of [device(), rear, topRx, topLx]) {
    const [x, y, z] = secondFanPlan(one).basis;
    near(y, one.up, 'up'); near(z, one.lit, 'lit');
    near(x, [y[1] * z[2] - y[2] * z[1], y[2] * z[0] - y[0] * z[2], y[0] * z[1] - y[1] * z[0]], 'right-handed');
  }
});

test('the blades follow the owner\'s word: the air leaves through the lit face or the other way', () => {
  // An intake blows into the case, against the way out. A fan whose lit face looks out of the case and
  // that is an intake pushes its air away from the lit face: a standard fan (-1).
  assert.equal(secondFanPlan(device()).airflow, -1);                              // beside the board: lit face out, intake
  assert.equal(secondFanPlan(rear).airflow, -1);                                  // the rear one: lit face in, exhaust
  assert.equal(secondFanPlan(topRx).airflow, -1);                                 // above the radiator: lit face down, exhaust
  assert.equal(secondFanPlan(topLx).airflow, 1);                                  // under it: lit face down and an intake: through the lit face
  assert.equal(secondFanPlan(device({air: 'exhaust'})).airflow, 1);
  assert.equal(secondFanPlan(device({air: null})).airflow, -1);                   // nothing said: drawn as a standard fan
  assert.equal(secondFanPlan(device({air: 'sideways'})).airflow, -1);
});

test('the fans stand in the case where the map says, turned as it says, and a map that did not change builds nothing', () => {
  const parent = new T.Group(), fans = createSecondFans(T, parent);
  assert.equal(fans.group.parent, parent);
  assert.equal(fans.set(null), false);                                            // no machine: nothing to do
  assert.equal(fans.set({devices: [device(), rear, topRx, topLx, cooler]}), true);
  assert.deepEqual([...fans.views.keys()], ['34CD-1', 'AB12-1', 'AB12-2', 'AB12-5']);
  for (const one of [device(), rear, topRx, topLx]) {
    const view = fans.views.get(one.name);
    near(view.root.position.toArray(), one.at, `${one.name} stands at its place`);
    near(new T.Vector3(0, 0, 1).applyQuaternion(view.root.quaternion).toArray(), one.lit, `${one.name}'s lit face`);
    near(new T.Vector3(0, 1, 0).applyQuaternion(view.root.quaternion).toArray(), one.up, `${one.name}'s up`);
    assert.equal(view.ledCount, one.lights);
    assert.equal(view.live, false);                                               // no test picture: dark, not a made-up colour
    assert.equal(view.root.userData.device, 'second-pc');
  }
  assert.deepEqual(['34CD-1', 'AB12-1', 'AB12-2', 'AB12-5'].map(name => fans.views.get(name).exit), [-1, -1, -1, 1]);
  const kept = fans.views.get('34CD-1');
  assert.equal(fans.set({devices: [device(), rear, topRx, topLx, cooler]}), false);
  assert.equal(fans.views.get('34CD-1'), kept);
  // A test picture on one of them: painted, and no fan built anew.
  const white = Array.from({length: 34}, (_, i) => i === 1 ? [255, 255, 255] : [0, 0, 0]);
  assert.equal(fans.set({devices: [device({colours: white}), rear, topRx, topLx]}), true);
  assert.equal(fans.views.get('34CD-1'), kept);
  assert.equal(kept.live, true);
  assert.equal(fans.set({devices: [device(), rear, topRx, topLx]}), true);        // the test ended: dark again
  assert.equal(kept.live, false);
  // Turned by the owner at the mapper: that fan is built anew where it now is; a fan taken out is gone.
  assert.equal(fans.set({devices: [device({rings: [[165, 1], [255, -1], [165, 1], [255, -1]]}), rear]}), true);
  assert.notEqual(fans.views.get('34CD-1'), kept);
  assert.deepEqual([...fans.views.keys()], ['34CD-1', 'AB12-1']);
  assert.equal(fans.group.children.length, 2);
  assert.equal(fans.set({devices: []}), true);
  assert.equal(fans.group.children.length, 0);
});

test('a fan stands at the size its owner said: a QX or LX at 140 as this PC draws its own, and an RX140 as a 120', () => {
  // The event's `size` is the owner's word, kept by the viewer: 120 unless they said 140 on the mapper.
  assert.equal(secondFanPlan(rear).size, 120);                                    // nothing said: a 120
  assert.equal(secondFanPlan({...rear, size: 120}).size, 120);
  assert.equal(secondFanPlan({...rear, size: 140}).size, 140);
  assert.equal(secondFanPlan({...topLx, size: 140}).size, 140);
  // Nothing here draws an RX140 (createFan has no model of one), so an RX said to be a 140 stands as a 120.
  assert.throws(() => createFan(T, {kind: 'RX', size: 140}, {position: [0, 0, 0], rotation: [0, 0, 0], airflow: -1}), /No model of a RX140/);
  assert.equal(secondFanSize('RX', 140), SECOND_FAN_SIZE);
  assert.equal(secondFanPlan({...topRx, size: 140}).size, 120);
  for (const odd of [130, 92, '140', 140.5, true, null, undefined]) assert.equal(secondFanPlan({...rear, size: odd}).size, 120, String(odd));
  // Drawn: the rear QX said to be a 140 is built anew as the twelve fans' stage's 140 mm QX, where the map puts it and
  // turned as it says, its lights still the map's; the RX beside it said to be a 140 is still a 120.
  const fans = createSecondFans(T, new T.Group());
  fans.set({devices: [rear, topRx]});
  const small = fans.views.get('AB12-1');
  assert.equal(small.size, 120);
  assert.equal(fans.set({devices: [{...rear, size: 140}, {...topRx, size: 140}]}), true);
  const big = fans.views.get('AB12-1');
  assert.notEqual(big, small);
  assert.deepEqual([big.size, fans.views.get('AB12-2').size], [140, 120]);
  const own = createFan(T, {kind: 'QX', size: 140}, {position: [0, 0, 0], rotation: [0, 0, 0], airflow: -1});
  assert.equal(big.frame.geometry, own.frame.geometry);
  assert.equal(big.blades.geometry, own.blades.geometry);
  assert.equal(big.root.name, 'The other PC · AB12-1');
  near(big.root.position.toArray(), rear.at, 'the 140 stands at its place');
  near(new T.Vector3(0, 0, 1).applyQuaternion(big.root.quaternion).toArray(), rear.lit, 'its lit face');
  near(new T.Vector3(0, 1, 0).applyQuaternion(big.root.quaternion).toArray(), rear.up, 'its up');
  assert.deepEqual(big.rings, rear.rings.map(([start, turn]) => ({start, turn})));
  assert.deepEqual([big.ledCount, big.exit, big.root.userData.device], [34, -1, 'second-pc']);
  // A test picture on it is painted as on a 120, and the same size again builds nothing.
  const white = Array.from({length: 34}, (_, i) => i === 1 ? [255, 255, 255] : [0, 0, 0]);
  assert.equal(fans.set({devices: [{...rear, size: 140, colours: white}, {...topRx, size: 140}]}), true);
  assert.equal(fans.views.get('AB12-1'), big);
  assert.equal(big.live, true);
  // Said to be a 120 again: a 120 again.
  fans.set({devices: [{...rear, size: 120}, topRx]});
  assert.equal(fans.views.get('AB12-1').size, 120);
});

test('an RX in the top reads the right way up through the glass: its frame alone turned half round about its axis', () => {
  // Real RX fans blowing up and out of a case's top are seen with the Corsair word right side up.
  // Its two side plates carry the word opposite ways up (case-fans.js), so the frame turned half
  // round keeps the airflow and puts the other plate toward the glass, the case's +Z.
  assert.equal(secondFanPlan(topRx).halfTurn, true);
  for (const one of [device(), rear, topLx, {...topRx, kind: 'qx', lights: 34, rings: undefined}]) assert.equal(secondFanPlan(one).halfTurn, false, one.name);
  assert.equal(secondFanPlan({...topRx, up: [-1, 0, 0]}).halfTurn, false);           // the plate toward the glass reads the right way up already
  assert.equal(secondFanPlan({...topRx, lit: [0, 1, 0], air: 'exhaust'}).halfTurn, true);       // lit face up, the cap down all the same
  assert.equal(secondFanPlan({...topRx, up: [0, 0, 1]}).halfTurn, false);           // its plates look along the glass, not through it
  assert.equal(secondFanPlan({...rear, kind: 'rx', lights: 8, rings: [[45, 1]]}).halfTurn, false);      // on the back: the word stands on end either way
  const fans = createSecondFans(T, new T.Group());
  fans.set({devices: [topRx, {...topRx, name: 'AB12-4', up: [-1, 0, 0]}]});
  const view = fans.views.get('AB12-2'), plan = secondFanPlan(topRx);
  near(view.frame.rotation.toArray().slice(0, 3), [0, 0, Math.PI], 'its frame');
  near(fans.views.get('AB12-4').frame.rotation.toArray().slice(0, 3), [0, 0, 0], 'the other one\'s frame');
  // Only the frame: its lights, blades and hub, its airflow and its place are an unturned fan's.
  const plain = createFan(T, {kind: 'RX', size: 120, ledCount: 8, rings: plan.rings}, {position: [0, 0, 0], rotation: [0, 0, 0], airflow: plan.airflow});
  for (const part of ['lights', 'blades', 'hub']) assert.equal(view[part].geometry, plain[part].geometry, part);
  for (const part of ['lights', 'rotor']) near(view[part].rotation.toArray().slice(0, 3), [0, 0, 0], part);
  assert.equal(view.frame.geometry, plain.frame.geometry);
  assert.deepEqual([view.exit, view.hubFace], [-1, 1]);
  near(view.root.position.toArray(), topRx.at, 'its place');
  // Through the glass the word reads the right way up: left to right, the I 14.53 to 15.58 right of the
  // middle and nothing else 13 to 17.5, the A narrow at its top and wide at its foot.
  view.root.updateMatrixWorld(true);
  const p = view.frame.geometry.attributes.position, c = view.frame.geometry.attributes.color, word = [];
  for (let i = 0; i < p.count; i++) {
    if (![.55, .56, .58].every((v, k) => Math.abs(c.getComponent(i, k) - v) < 1e-5)) continue;
    const q = new T.Vector3(p.getX(i), p.getY(i), p.getZ(i)).applyMatrix4(view.frame.matrixWorld);
    if (q.z > 30) word.push([q.x - topRx.at[0], q.y - topRx.at[1]]);
  }
  const spread = (pts, k) => Math.max(...pts.map(q => q[k])) - Math.min(...pts.map(q => q[k]));
  assert.ok(word.length > 300, `${word.length} points of the word toward the glass`);
  const bar = word.filter(q => q[0] > 13 && q[0] < 17.5);
  assert.ok(bar.length >= 4 && bar.every(q => [14.53, 15.58].some(x => Math.abs(q[0] - x) < .02)), 'the I');
  const a = word.filter(q => q[0] > 5.9 && q[0] < 12.4), top = a.filter(q => q[1] > 2.6), foot = a.filter(q => q[1] < -2.6);
  assert.ok(spread(top, 0) < 1.6 && spread(foot, 0) > 5, `the A: top ${spread(top, 0)}, foot ${spread(foot, 0)}`);
});

test('a frame of that PC\'s own colours is painted on its fans, and only one made for these devices', () => {
  const fans = createSecondFans(T, new T.Group());
  const devices = [device(), cooler, topRx];                                       // 34 + 20 + 8 lights; the cooler is not drawn
  fans.set({machine: '1', key: 'abcd1234', devices});
  const qx = fans.views.get('34CD-1'), rx = fans.views.get('AB12-2');
  const frame = new Uint8Array(3 * 62);
  frame.set([255, 0, 0], 0); frame.set([0, 0, 255], 3 * 54);                       // the QX's first light red, the RX's first light blue
  assert.equal(fans.light('abcd1234', null), false);                               // nothing was lit: nothing to take away
  assert.equal(fans.light('abcd1234', frame), true);
  assert.deepEqual([qx.live, rx.live], [true, true]);
  assert.equal(rx.average[2] > rx.average[0] && qx.average[0] > qx.average[2], true, 'each fan has its own part of the frame');
  // A frame made for another map's devices, or of another length, paints nothing.
  qx.live = rx.live = false;
  assert.equal(fans.light('ffff0000', frame), false);
  assert.equal(fans.light('abcd1234', frame.subarray(3)), false);
  assert.equal(fans.light(null, frame), false);
  assert.deepEqual([qx.live, rx.live], [false, false]);
  // A test picture on one fan stands in the theme's place there; the others go on with the theme.
  const white = Array.from({length: 34}, () => [255, 255, 255]);
  fans.set({machine: '1', key: 'abcd1234', devices: [device({colours: white}), cooler, topRx]});
  assert.equal(fans.light('abcd1234', frame), true);
  assert.equal(qx.average[2] > 0, true, 'the test picture stays on the fan it is on');
  assert.equal(rx.live, true);
  // That PC shows no theme any more: the fans go dark, the test picture stays.
  assert.equal(fans.light(null, null), true);
  assert.deepEqual([qx.live, rx.live], [true, false]);
  assert.equal(fans.light(null, null), false);
  // A machine without a key (an older viewer) is never painted from a frame.
  fans.set({machine: '1', devices});
  assert.equal(fans.light(undefined, frame), false);
});

test('a device that is no fan is handed to its own painter with its own part of the frame', () => {
  const got = [];
  const painters = {titan: (device, colors) => {got.push([device.name, colors && colors.length, colors && colors[0]]); return true;},
    cap: () => {throw new Error('a painter that fails');}};
  const warn = console.warn, said = [];
  console.warn = (...words) => said.push(words[0]);
  try {
    const fans = createSecondFans(T, new T.Group(), {painters});
    const cap = {...cooler, name: '34CD-14', kind: 'cap', lights: 24, place: 'cpu-cap'};
    const devices = [device(), cooler, cap, topRx];                                // 34 + 20 + 24 + 8 lights
    fans.set({machine: '1', key: 'abcd1234', devices});
    assert.deepEqual(got, [['34CD-13', null, null]]);                              // no test picture: dark
    const frame = new Uint8Array(3 * 86);
    frame.set([9, 8, 7], 3 * 34); frame.set([0, 0, 255], 3 * 78);                  // the cooler's first light, and the RX's
    assert.equal(fans.light('abcd1234', frame), true);
    assert.deepEqual(got.at(-1), ['34CD-13', 20, [9, 8, 7]]);
    assert.equal(fans.views.get('AB12-2').live, true);                             // the failing painter took nothing with it
    assert.equal(said.length, 1);                                                  // and is said once
    fans.light('abcd1234', frame);
    assert.equal(said.length, 1);
    // A test picture on the cooler stands in the theme's place there, and goes to its painter as it is.
    const white = Array.from({length: 20}, () => [255, 255, 255]);
    fans.set({machine: '1', key: 'abcd1234', devices: [device(), {...cooler, colours: white}, cap, topRx]});
    assert.deepEqual(got.at(-1), ['34CD-13', 20, [255, 255, 255]]);
    const before = got.length;
    fans.light('abcd1234', frame);
    assert.equal(got.length, before);                                              // the frame does not paint over it
    // The owner turns the cooler at the mapper: its painter is called again though no fan changed.
    assert.equal(fans.set({machine: '1', key: 'abcd1234', devices: [device(), {...cooler, colours: white, rings: [[10, 1]]}, cap, topRx]}), true);
    assert.equal(got.length, before + 1);
    // That PC shows no theme any more: the painter is told dark (or the test picture).
    fans.set({machine: '1', key: 'abcd1234', devices});
    fans.light('abcd1234', frame);
    assert.equal(fans.light(null, null), true);
    assert.deepEqual(got.at(-1), ['34CD-13', null, null]);
    // A kind named like something every object has is not a painter.
    assert.equal(createSecondFans(T, new T.Group(), {painters}).set({devices: [{...cooler, kind: 'toString'}]}), true);
  } finally {
    console.warn = warn;
  }
});

test('a device that cannot be drawn is left out and the others stand', () => {
  const warn = console.warn, said = [];
  console.warn = (...words) => said.push(words[0]);
  try {
    const fans = createSecondFans(T, new T.Group());
    assert.equal(fans.set({devices: [device({lights: 33}), rear]}), true);         // a QX that says 33 lights: no such fan
    assert.deepEqual([...fans.views.keys()], ['AB12-1']);
    assert.equal(said.length, 1);
  } finally {
    console.warn = warn;
  }
});
