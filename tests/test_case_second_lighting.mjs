// A slave's colours on the page (case-live.js, MachineLighting): the last
// `machine-lighting` frame is kept and painted again when that PC's `machines`
// entry comes, so a frame that arrives first is not lost while the picture stands
// still. Made-up frames only; no browser, network or household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import {machineFrame, MachineLighting} from '../ledlab/case-live.js';

const bytes = list => Buffer.from(list).toString('base64');
const frame = (machine, key, list) => ({machines: [{machine, key, rgb: bytes(list)}]});
const painter = () => {
  const painted = [];
  return {painted, light: (key, rgb) => painted.push([key, rgb === null ? null : [...rgb]])};
};

test('a frame that comes before its machine is painted when the machine comes', () => {
  const {painted, light} = painter(), lighting = new MachineLighting(light);
  lighting.lighting(frame('1', 'k1', [0, 255, 0, 0, 255, 0]));
  assert.deepEqual(painted, [[null, null]], 'no machine yet: dark, as before');
  lighting.machineIs('1');
  assert.deepEqual(painted.at(-1), ['k1', [0, 255, 0, 0, 255, 0]], 'the held picture, from the kept frame');
  // The map comes again (built anew or not): the same picture, nothing new needed.
  lighting.machineIs('1');
  assert.deepEqual(painted.at(-1), ['k1', [0, 255, 0, 0, 255, 0]]);
});

test('in the usual order every frame is painted as it comes', () => {
  const {painted, light} = painter(), lighting = new MachineLighting(light);
  lighting.machineIs('1');
  assert.deepEqual(painted, [[null, null]], 'a machine with no frame yet is dark');
  lighting.lighting(frame('1', 'k1', [1, 2, 3]));
  lighting.lighting(frame('1', 'k1', [4, 5, 6]));
  assert.deepEqual(painted.slice(1), [['k1', [1, 2, 3]], ['k1', [4, 5, 6]]]);
});

test('a frame for another machine, no machine, or bytes that do not read light nothing', () => {
  const {painted, light} = painter(), lighting = new MachineLighting(light);
  lighting.machineIs('2');
  lighting.lighting(frame('1', 'k1', [9, 9, 9]));
  assert.deepEqual(painted.at(-1), [null, null], 'that frame is the other machine\'s');
  lighting.lighting({machines: [{machine: '2', key: 'k2', rgb: '%%%'}]});
  assert.deepEqual(painted.at(-1), ['k2', null], 'its key with no colours: the fans go dark');
  lighting.lighting({machines: []});
  assert.deepEqual(painted.at(-1), [null, null], 'following no beat: dark');
  lighting.lighting(frame('2', 'k2', [7, 7, 7]));
  lighting.machineIs(null);
  assert.deepEqual(painted.at(-1), [null, null], 'the machine went away: dark, though its last frame is kept');
  for (const value of [null, undefined, {}, {machines: 'no'}, {machines: [null, 7]}]) assert.equal(machineFrame(value, '2'), null);
  assert.equal(machineFrame(frame('2', 'k2', [1, 1, 1]), undefined), null);
  assert.deepEqual(machineFrame({machines: [{machine: '2', key: 'k2'}]}, '2'), {key: 'k2', rgb: null});
});
