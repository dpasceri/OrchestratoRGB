// The page's shading (case-look.js), run headless with the bundled three.js: a solid part
// stops a fan's spill light, a lattice passes about half, and the light reaches round them
// softly. Synthetic parts only, no browser, GPU, network or household data.
import test from 'node:test';
import assert from 'node:assert/strict';

const assets = new URL('../orchestratorgb/page/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {patchLights, splitTwoSided, meshCoverage, staticShadows, bakeOcclusion, occlusionState, applyOcclusion, updateOcclusion, AO_BOX,
  bakeSpill, updateSpill, spillOrder, groupSpill, SPILL_BOX, SPILL_CHANNELS, createFloorMirror, mirrorFloor, MIRROR_SHEEN, MIRROR_REACH} = await import(new URL('case-look.js', assets));

const STOCK_LIGHTS = T.ShaderChunk.lights_fragment_begin;
const section = (chunk, from, to) => chunk.slice(chunk.indexOf(from), chunk.indexOf(to, chunk.indexOf(from)));
const box = (material, [x, y, z], size = 100, name = 'Part') => {
  const mesh = new T.Mesh(new T.BoxGeometry(size, size, size), material); mesh.position.set(x, y, z); mesh.name = name; return mesh;
};
const cellAt = (volume, [x, y, z]) => {
  const [nx, ny] = AO_BOX.cells, at = [x, y, z].map((v, i) => Math.floor((v - AO_BOX.min[i]) / (AO_BOX.max[i] - AO_BOX.min[i]) * AO_BOX.cells[i]));
  return volume.texture.image.data[(at[2] * ny + at[1]) * nx + at[0]];
};
const lattice = () => new T.MeshStandardMaterial({alphaMap: new T.DataTexture(new Uint8Array(4), 1, 1), alphaTest: .5, alphaToCoverage: true, side: T.DoubleSide});

// ---- the fans' spill stops at solid parts ----------------------------------------
const shareAt = (volume, channel, [x, y, z]) => {
  const [nx, ny] = SPILL_BOX.cells, at = [x, y, z].map((v, i) => Math.floor((v - SPILL_BOX.min[i]) / (SPILL_BOX.max[i] - SPILL_BOX.min[i]) * SPILL_BOX.cells[i]));
  return volume.textures[channel >> 2].image.data[((at[2] * ny + at[1]) * nx + at[0]) * 4 + (channel & 3)] / 255;
};
test('a solid part stops a spill light, a lattice passes about half, and the light reaches round them softly', () => {
  const lamp = {position: [0, 280, 0], reach: 420}, behind = [230, 280, 0], beside = [0, 280, 230], before = [80, 280, 0];
  const bake = (...parts) => {const root = new T.Group(); if (parts.length) root.add(...parts); return bakeSpill(T, [root], [lamp, undefined, lamp]);};
  const wall = material => {const mesh = new T.Mesh(new T.BoxGeometry(30, 260, 260), material); mesh.position.set(150, 280, 0); return mesh;};
  const open = bake(), solid = bake(wall(new T.MeshStandardMaterial())), mesh = bake(wall(lattice()));
  assert.equal(open.textures.length, SPILL_CHANNELS / 4);
  assert.ok(open.textures.every(t => t.image.data.every(v => v === 255)), 'nothing in the way: the light reaches everywhere');
  assert.ok(shareAt(solid, 0, behind) < .02, 'dark behind a solid part');
  assert.equal(shareAt(solid, 0, before), 1, 'lit in front of it');
  assert.equal(shareAt(solid, 0, [137, 280, 0]), 1, 'the part itself is lit on the face it turns to the light');
  assert.equal(shareAt(solid, 0, beside), 1, 'and off to the side');
  const through = shareAt(mesh, 0, behind);
  assert.ok(through > .1 && through < .6, `a lattice passes part of it (${through})`);
  // The shadow's edge is soft: from dark to lit over a few cells past the wall's rim, never back.
  const across = Array.from({length: 17}, (_, i) => shareAt(solid, 0, [260, 280, 180 + i * 14]));
  assert.ok(across[0] < .02 && across.at(-1) === 1, `dark to lit (${across})`);
  assert.ok(across.every((v, i) => !i || v >= across[i - 1]), `never back (${across})`);
  assert.ok(across.filter(v => v > .05 && v < .95).length >= 2, `a soft edge (${across})`);
  // Channels are independent; an unused one stays open; glass and rotors stop nothing.
  assert.equal(shareAt(solid, 2, behind), shareAt(solid, 0, behind)); assert.equal(shareAt(solid, 1, behind), 1);
  const glass = bake(wall(new T.MeshStandardMaterial({transparent: true})));
  assert.deepEqual(glass.textures[0].image.data, open.textures[0].image.data);
  // A light stood in a part's skin still gets out through its own few cells.
  const inside = bakeSpill(T, [wall(new T.MeshStandardMaterial())], [{position: [150, 280, 0], reach: 420}]);
  assert.ok(shareAt(inside, 0, [250, 280, 0]) > .5);
});
