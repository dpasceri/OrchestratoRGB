// The other PC's four memory sticks (case-second-ram.js), built headless with the bundled
// three.js: a Ripjaws V over each of the MSI board's four DIMM slots, wherever the datum
// stands the board. No browser, network or household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const assets = new URL('../orchestratorgb/page/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {createSecondRam, SECOND_RAM, B550_DIMM_KEY, RIPJAWS_NOTCH, DDR4_SEAT} = await import(new URL('case-second-ram.js', assets));
const {createB550Tomahawk, b550Point, B550_DIMM_SLOTS, B550_DIMM_RUN, B550_SOCKET} = await import(new URL('case-board-b550tomahawk.js', assets));
const {ATX_DATUM_7000D} = await import(new URL('case-7000d.js', assets));
const {createRamStick, createCaseRam, setRamModules, RAM_MODELS, DIMM_LENGTH} = await import(new URL('case-ram.js', assets));

const near = (a, b, tolerance, what) => assert.ok(Math.abs(a - b) <= tolerance, `${what}: ${a} against ${b}`);
// Another place for the board, beside the 7000D's: the sticks follow whichever datum they are given.
const ELSEWHERE = Object.freeze({rear: -120.5, top: 410.25, face: -33});
const boxOf = object => {object.updateMatrixWorld(true); return new T.Box3().setFromObject(object);};
// A point of a stick's own frame (along it, up from its contacts, across it) in the case, and an axis of it.
const point = (root, x, y = 0, z = 0) => new T.Vector3(x, y, z).applyMatrix4(root.matrixWorld);
const axis = (root, v) => new T.Vector3(...v).transformDirection(root.matrixWorld);
// The board's frame in the case: a point (u, v, h) and a direction.
const at = (datum, u, v, h = 0) => new T.Vector3(...b550Point(datum, u, v, h));
const toward = (datum, du, dv, dh) => at(datum, du, dv, dh).sub(at(datum, 0, 0, 0)).normalize();

test("four Ripjaws V F4-3200C14-8GVK, one over each of the board's four slots, wherever the datum stands the board", () => {
  assert.deepEqual(SECOND_RAM.slots, Object.keys(B550_DIMM_SLOTS), 'every slot the board has, and no other');
  assert.ok(Object.hasOwn(RAM_MODELS, SECOND_RAM.model) && RAM_MODELS[SECOND_RAM.model].lit === false, 'the unlit Ripjaws V this PC\'s rack draws (case-ram.js)');
  for (const datum of [ATX_DATUM_7000D, ELSEWHERE]) {
    const ram = createSecondRam(T, {datum});
    assert.deepEqual(ram.failed, []);
    assert.deepEqual(ram.sticks.map(s => s.slot), ['DIMMA1', 'DIMMA2', 'DIMMB1', 'DIMMB2']);
    assert.equal(ram.root.children.length, 4);
    const boxes = [];
    for (const stick of ram.sticks) {
      assert.equal(stick.model, 'Ripjaws V'); assert.equal(stick.part, 'F4-3200C14-8GVK'); assert.equal(stick.root.parent, ram.root);
      const box = boxOf(stick.root), size = box.getSize(new T.Vector3()), u = B550_DIMM_SLOTS[stick.slot];
      // Across: centred on the slot's centre line, as thick as the stick.
      near((box.min.x + box.max.x) / 2, at(datum, u, 0).x, 1e-3, `${stick.slot} on its slot's centre line`);
      near(size.x, RAM_MODELS['Ripjaws V'].thickness, .2, `${stick.slot}'s thickness`);
      // Along: a whole DIMM, inside the slot's run from its latch to its fixed end.
      near(size.y, DIMM_LENGTH, 1e-3, `${stick.slot}'s length`);
      assert.ok(box.max.y < at(datum, u, B550_DIMM_RUN[0]).y && box.min.y > at(datum, u, B550_DIMM_RUN[1]).y, `${stick.slot}: ${box.min.y}…${box.max.y} in its slot`);
      // Up: the Ripjaws V's 42 mm out of the board, toward the glass.
      near(size.z, RAM_MODELS['Ripjaws V'].height, .05, `${stick.slot}'s height`);
      boxes.push(box);
    }
    // Neighbours stand apart (9.15 mm between slots, 7 mm sticks).
    for (let i = 1; i < boxes.length; i++) assert.ok(boxes[i].min.x - boxes[i - 1].max.x > 1.5, `slots ${i - 1} and ${i} touch`);
  }
});
