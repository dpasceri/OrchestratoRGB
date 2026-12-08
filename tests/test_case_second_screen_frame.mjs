// What a slave's cooler screen shows on the page (case-live.js, MachineScreen):
// the last `machine-screen` frame is kept and shown again when that PC's `machines`
// entry comes, so a frame that arrives first is not lost while the screen's frame
// stands still. Made-up frames only; no browser, network or household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import {machineEntry, MachineScreen} from '../ledlab/case-live.js';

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

test('in the usual order every frame is shown as it comes', () => {
  const {shown, show} = shower(), screen = new MachineScreen(show);
  screen.machineIs('1');
  screen.screen({machines: [entry('1', 1)]});
  screen.screen({machines: [entry('1', 2)]});
  assert.deepEqual(shown, [null, entry('1', 1), entry('1', 2)]);
});

test('another machine, no entry, a lost stream or no machine show the screen dark', () => {
  const {shown, show} = shower(), screen = new MachineScreen(show);
  screen.machineIs('2');
  screen.screen({machines: [entry('1', 5)]});
  assert.equal(shown.at(-1), null, "that frame is the other machine's");
  screen.screen({machines: [entry('2', 5)]});
  screen.screen(null);
  assert.equal(shown.at(-1), null, 'the stream was lost: dark, and the frame is not kept');
  screen.machineIs('2');
  assert.equal(shown.at(-1), null, 'nothing kept to show again');
  screen.screen({machines: [entry('2', 6)]});
  screen.machineIs(null);
  assert.equal(shown.at(-1), null, 'the machine went away');
  for (const value of [null, undefined, {}, {machines: 'no'}, {machines: [null, 7]}]) assert.equal(machineEntry(value, '2'), null);
  assert.equal(machineEntry({machines: [entry('2', 1)]}, undefined), null);
  assert.deepEqual(machineEntry({machines: [entry('1', 1), entry('2', 3)]}, '2'), entry('2', 3));
});
