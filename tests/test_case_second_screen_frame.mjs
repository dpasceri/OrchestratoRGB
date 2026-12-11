// What a slave's cooler screen shows on the page (case-live.js, MachineScreen):
// the last `machine-screen` frame is kept and shown again when that PC's `machines`
// entry comes, so a frame that arrives first is not lost while the screen's frame
// stands still. Made-up frames only; no browser, network or household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import {machineEntry, MachineScreen} from '../orchestratorgb/page/case-live.js';

const entry = (machine, frame) => ({machine, theme: 'beads', key: 'k1', frame, level: 1});
const shower = () => {
  const shown = [];
  return {shown, show: one => shown.push(one)};
};

test('a frame that comes before its machine is shown when the machine comes', () => {
  const {shown, show} = shower(), screen = new MachineScreen(show);
  screen.screen({machines: [entry('1', 132)]});
  assert.deepEqual(shown, [null], 'no machine yet: dark, as before');
  screen.machineIs('1');
  assert.deepEqual(shown.at(-1), entry('1', 132), 'the frame that stands, from the kept one');
  screen.machineIs('1');                          // the map again (built anew or not): the same frame
  assert.deepEqual(shown.at(-1), entry('1', 132));
});
