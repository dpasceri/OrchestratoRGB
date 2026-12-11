// A slave's colours on the page (case-live.js, MachineLighting): the last
// `machine-lighting` frame is kept and painted again when that PC's `machines`
// entry comes, so a frame that arrives first is not lost while the picture stands
// still. Made-up frames only; no browser, network or household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import {machineFrame, MachineLighting} from '../orchestratorgb/page/case-live.js';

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
