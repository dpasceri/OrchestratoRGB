// The AORUS Radeon RX 9070 XT ELITE's model, built headless with the bundled three.js: its
// size against Gigabyte's. No browser, network or household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import {counted} from './build_work.mjs';
import {readFileSync} from 'node:fs';

const assets = new URL('../orchestratorgb/page/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const card = await import(new URL('case-gpu-aorus9070xt.js', assets));
const {CARD_FRAME} = await import(new URL('case-gpus.js', assets));
const {createAorus9070XT, AORUS_9070XT_DIMENSIONS: SIZE, AORUS_9070XT_FRAME: FRAME, DISPLAY_SOCKETS} = card;

const {value: built, work, ms} = counted(T, () => createAorus9070XT(T));
built.root.updateMatrixWorld(true);
const meshes = [];
built.root.traverse(o => {if (o.isMesh) meshes.push(o);});
// Every vertex in the card's frame.
const vertices = function* () {
  const v = new T.Vector3();
  for (const mesh of meshes) {
    const p = mesh.geometry.attributes.position;
    for (let i = 0; i < p.count; i++) yield v.fromBufferAttribute(p, i).applyMatrix4(mesh.matrixWorld);
  }
};

test("its box is Gigabyte's L 339 × W 136 × H 59 mm", () => {
  const box = new T.Box3().setFromObject(built.root);
  // Length: from the bracket's outer face to the lit fin's tip, within 2 mm
  // (the shroud alone is 335.2; with the bracket and the fin 340.5).
  assert.ok(Math.abs(box.max.x - FRAME.bracket - SIZE.length) <= 2, `length ${box.max.x - FRAME.bracket}`);
  // Height: the fingers' edge (z 0) to the top edge, within 0.5 mm; only the
  // bracket's tongues reach below the fingers.
  assert.ok(Math.abs(box.max.z - SIZE.height) <= .5, `top ${box.max.z}`);
  let low = Infinity;
  for (const v of vertices()) if (v.x > 0) low = Math.min(low, v.z);
  assert.ok(Math.abs(low) < 1e-6, `lowest point off the bracket ${low}`);
  // Thickness: the fans' rims to the backplate's face, within 0.5 mm (screw heads stand 0.5 proud).
  assert.ok(Math.abs(FRAME.top - FRAME.bottom - SIZE.thickness) <= .5, `thickness ${FRAME.top - FRAME.bottom}`);
  assert.ok(Math.abs(box.min.y - FRAME.bottom) < 1e-6 && box.max.y - FRAME.top <= .6, `y ${box.min.y} to ${box.max.y}`);
});
