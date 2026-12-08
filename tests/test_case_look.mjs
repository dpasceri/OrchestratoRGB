// The Fans view's shading helpers (case-look.js), run headless with the
// bundled three.js: synthetic parts only, no browser, GPU, network or
// household data.
import test from 'node:test';
import assert from 'node:assert/strict';

const assets = new URL('../ledlab/', import.meta.url);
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

test('lights skip only what adds nothing, and the fans spill reads its own volume, never the occlusion', () => {
  patchLights(T);
  const chunk = T.ShaderChunk.lights_fragment_begin;
  patchLights(T);
  assert.equal(T.ShaderChunk.lights_fragment_begin, chunk, 'patching twice changes nothing');
  assert.notEqual(chunk, STOCK_LIGHTS);
  // Past its reach a point light is not visible; a surface facing away from a light gets none of it.
  const point = section(chunk, '#if ( NUM_POINT_LIGHTS > 0 ) && defined( RE_Direct )', '#if ( NUM_SPOT_LIGHTS > 0 )');
  assert.match(point, /if \( directLight\.visible && LIGHT_FACES \) RE_Direct\( directLight/);
  const directional = section(chunk, '#if ( NUM_DIR_LIGHTS > 0 ) && defined( RE_Direct )', '#if ( NUM_RECT_AREA_LIGHTS > 0 )');
  assert.match(directional, /getDirectionalLightInfo\( directionalLight, directLight \);\n\t\tif \( LIGHT_FACES \) \{[\s\S]*getShadow\([\s\S]*RE_Direct\( directLight[^;]*;\n\t\t\}/);
  assert.match(chunk, /#if defined\( STANDARD \) && ! defined\( USE_CLEARCOAT \)\n#define LIGHT_FACES \( dot\( geometryNormal, directLight\.direction \) > 0\.0 \)\n#else\n#define LIGHT_FACES true/);
  // The fans' spill (point lights) never reads the occlusion, which dims only the unshadowed lamps and the studio;
  // each spill light is scaled by its own share of the spill volume, read once a pixel, before the light is weighed.
  assert.ok(!point.includes('volumeAO'), 'the point lights read no occlusion');
  assert.match(point, /getPointLightInfo\( pointLight, geometryPosition, directLight \);\n\t\t#if defined\( USE_SPILL_VIS \) && NUM_POINT_LIGHTS <= SPILL_SLOTS\n\t\tdirectLight\.color \*= spillShare\( uSpillChannel\[ i \], spillA, spillB \);/);
  assert.equal((point.match(/texture\( uSpillVis/g) ?? []).length, 2);
  assert.ok(!directional.includes('spill'), 'the studio lamps read no spill');
  assert.match(directional, /UNROLLED_LOOP_INDEX >= NUM_DIR_LIGHT_SHADOWS \)\n\t\tdirectLight\.color \*= volumeAO;/);
  assert.match(T.ShaderChunk.aomap_fragment, /#ifdef USE_VOLUME_AO\n\treflectedLight\.indirectDiffuse \*= volumeAO;/);
  // Still one block per loop, and the rear steel's way of leaving out the fans' lights still finds its line.
  assert.equal(chunk.split('{').length, chunk.split('}').length);
  assert.equal((chunk.match(/#pragma unroll_loop_start/g) ?? []).length, (STOCK_LIGHTS.match(/#pragma unroll_loop_start/g) ?? []).length);
  assert.ok(chunk.includes('#if ( NUM_POINT_LIGHTS > 0 ) && defined( RE_Direct )'));
});

test('a see-through two-sided part draws its back faces, then its front, from one shared material state', () => {
  const root = new T.Group();
  const edit = shader => shader;
  const glass = new T.MeshStandardMaterial({transparent: true, opacity: .2, side: T.DoubleSide, premultipliedAlpha: true});
  glass.onBeforeCompile = edit;
  const air = new T.ShaderMaterial({uniforms: {uAlpha: {value: 0}}, transparent: true, side: T.DoubleSide});
  const steel = new T.MeshStandardMaterial({side: T.DoubleSide}), label = new T.MeshStandardMaterial({transparent: true});
  const frame = new T.MeshBasicMaterial({transparent: true, side: T.DoubleSide});
  const panes = [box(glass, [0, 0, 0]), box(glass, [200, 0, 0])], streamlines = box(air, [0, 200, 0]), marker = box(frame, [0, 0, 200]);
  root.add(...panes, streamlines, box(steel, [0, 400, 0]), box(label, [0, 600, 0]), marker);
  assert.equal(splitTwoSided(T, root, object => object === marker), 1);
  for (const pane of panes) {
    const [back, front] = pane.material;
    assert.equal(back, glass); assert.equal(back.side, T.BackSide); assert.equal(front.side, T.FrontSide);
    assert.equal(front.onBeforeCompile, edit); assert.equal(front.premultipliedAlpha, true); assert.equal(front.opacity, .2);
    assert.deepEqual(pane.geometry.groups, [{start: 0, count: Infinity, materialIndex: 0}, {start: 0, count: Infinity, materialIndex: 1}]);
  }
  assert.equal(panes[0].material, panes[1].material, 'a shared material stays shared');
  // The airflow's shader material is drawn in one pass already, and its uniforms stay its own.
  assert.equal(streamlines.material, air); assert.equal(air.side, T.DoubleSide);
  assert.equal(marker.material, frame); assert.equal(frame.side, T.DoubleSide);
  assert.ok(!Array.isArray(root.children[3].material) && !Array.isArray(root.children[4].material), 'opaque or one-sided parts are left alone');
});

test('each Y lattice keeps three.js coverage up close and its share of steel far away', () => {
  const scene = new T.Scene(), front = lattice(), rear = lattice(), plain = new T.MeshStandardMaterial({alphaTest: .5});
  scene.add(box(front, [0, 0, 0]), box(front, [0, 100, 0]), box(rear, [0, 200, 0]), box(plain, [0, 300, 0]));
  const stockKey = front.customProgramCacheKey();
  assert.equal(meshCoverage(T, scene), 2);
  assert.notEqual(front.customProgramCacheKey(), stockKey);
  const shader = {fragmentShader: 'void main() {\n#include <alphatest_fragment>\n}', vertexShader: '', uniforms: {}};
  front.onBeforeCompile(shader);
  assert.ok(!shader.fragmentShader.includes('#include <alphatest_fragment>'));
  assert.match(shader.fragmentShader, /mix\( sharp, a, smoothstep\( \.7, 1\.8, footprint \) \)/);
  assert.equal(plain.onBeforeCompile.toString(), new T.MeshStandardMaterial().onBeforeCompile.toString(), 'a material without coverage is left alone');
});

test('the key light shadow is drawn once and again only when asked; turning rotors cast none', () => {
  const renderer = {shadowMap: {autoUpdate: true, needsUpdate: false}};
  const rotor = new T.Group(), blade = box(new T.MeshStandardMaterial(), [0, 0, 0]), frame = box(new T.MeshStandardMaterial(), [0, 0, 0]);
  blade.castShadow = frame.castShadow = true; rotor.add(blade);
  const redraw = staticShadows(renderer, [rotor, undefined]);
  assert.equal(renderer.shadowMap.autoUpdate, false);
  assert.equal(renderer.shadowMap.needsUpdate, true, 'drawn on the first frame');
  renderer.shadowMap.needsUpdate = false;
  redraw();
  assert.equal(renderer.shadowMap.needsUpdate, true);
  assert.equal(blade.castShadow, false); assert.equal(frame.castShadow, true);
});

test('the occlusion darkens round solid parts, a lattice less, never below its floor', () => {
  const at = [-150, 300, 0], open = [150, 450, 0];
  const bake = (...parts) => {const root = new T.Group(); root.add(...parts); return bakeOcclusion(T, [root]);};
  const empty = bake(), solid = bake(box(new T.MeshStandardMaterial(), at)), mesh = bake(box(lattice(), at));
  assert.equal(empty.texture.image.width * empty.texture.image.height * empty.texture.image.depth, AO_BOX.cells.reduce((a, b) => a * b));
  assert.equal(cellAt(empty, at), 255, 'open air is not occluded');
  assert.equal(cellAt(empty, [0, 2, 0]), 255, 'a flat floor on its own is not a crevice');
  assert.ok(cellAt(bake(box(new T.MeshStandardMaterial(), [0, 50, 0])), [-55, 4, 0]) < 255, 'the floor round a part standing on it is');
  assert.ok(cellAt(solid, [at[0], at[1] - 50, at[2]]) < 235, 'at a solid part');
  assert.ok(cellAt(mesh, [at[0], at[1] - 50, at[2]]) > cellAt(solid, [at[0], at[1] - 50, at[2]]), 'a lattice counts as half steel');
  assert.equal(cellAt(solid, open), 255, 'away from it');
  assert.ok(solid.texture.image.data.every(v => v >= Math.round(255 * .3)), 'never below its floor');
  // Glass, rotors, airflow and printed markings occlude nothing.
  const glass = new T.MeshStandardMaterial({transparent: true});
  const none = bake(box(glass, at), box(new T.MeshStandardMaterial(), at, 100, 'Fan rotor'), box(new T.MeshStandardMaterial(), at, 100, 'CORSAIR marking'));
  assert.deepEqual(none.texture.image.data, empty.texture.image.data);
  // The same parts bake the same volume, and the parts stay where they are.
  const part = box(new T.MeshStandardMaterial(), at);
  assert.deepEqual(bake(part).texture.image.data, solid.texture.image.data);
  assert.deepEqual(part.position.toArray(), at);
});

test('the occlusion reaches lit solid materials once, and a bake swaps its texture without a recompile', () => {
  const scene = new T.Scene(), steel = new T.MeshStandardMaterial(), mesh = lattice(), glass = new T.MeshStandardMaterial({transparent: true}), lamp = new T.MeshBasicMaterial();
  scene.add(box(steel, [0, 0, 0]), box(mesh, [0, 100, 0]), box(glass, [0, 200, 0]), box(lamp, [0, 300, 0]), box(steel, [0, 400, 0]));
  const state = occlusionState(T);
  assert.deepEqual(Array.from(state.uniforms.uVolumeAO.value.image.data), [255], 'compiled against a volume that occludes nothing');
  assert.equal(applyOcclusion(T, scene, state), 2);
  assert.equal(applyOcclusion(T, scene, state), 0, 'once per material');
  assert.equal(steel.defines.USE_VOLUME_AO, ''); assert.equal(steel.defines.STANDARD, '');
  assert.equal(glass.defines.USE_VOLUME_AO, undefined); assert.equal(lamp.defines, undefined);
  const shader = {uniforms: {}, vertexShader: '#include <common>\n#include <project_vertex>', fragmentShader: '#include <common>'};
  steel.onBeforeCompile(shader);
  assert.equal(shader.uniforms.uVolumeAO, state.uniforms.uVolumeAO);
  assert.match(shader.vertexShader, /vVolumeP = \( modelMatrix \* vec4\( transformed, 1\. \) \)\.xyz;/);
  assert.match(shader.fragmentShader, /uniform highp sampler3D uVolumeAO;/);
  // A new bake: the same uniform objects, the new texture, the old one released.
  const uniform = state.uniforms.uVolumeAO, old = uniform.value, volume = bakeOcclusion(T, [scene]);
  let released = false; old.addEventListener('dispose', () => {released = true;});
  updateOcclusion(state, volume);
  assert.equal(state.uniforms.uVolumeAO, uniform); assert.equal(uniform.value, volume.texture); assert.ok(released);
  assert.deepEqual(state.uniforms.uVolumeMin.value.toArray(), AO_BOX.min);
});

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

test('spill lights that stand together share a channel, and never more channels than the volume holds', () => {
  const at = (x, y, z) => ({position: [x, y, z], reach: 420});
  const {groups, channelOf} = groupSpill([at(0, 100, 0), at(300, 100, 0), at(20, 110, 10), at(-10, 105, 0), at(300, 400, 0)]);
  assert.deepEqual(channelOf, [0, 1, 0, 0, 2]);
  assert.equal(groups.length, 3);
  assert.deepEqual(groups[0].position.map(Math.round), [3, 105, 3], 'a shared channel spreads from the middle of its lights');
  const many = groupSpill(Array.from({length: 20}, (_, i) => at(i * 200, 100, 0)));
  assert.equal(many.groups.length, SPILL_CHANNELS);
  assert.ok(many.channelOf.every(c => c >= 0 && c < SPILL_CHANNELS));
  assert.equal(many.channelOf[19], SPILL_CHANNELS - 1, 'a light past the last channel joins the nearest group');
});

test("each point light reads its own channel in the scene's order; another light and a hidden branch read none", () => {
  const scene = new T.Scene(), state = occlusionState(T), hidden = new T.Group(), rack = new T.Group();
  const spill = channel => {const light = new T.PointLight(); light.userData.spill = channel; return light;};
  hidden.visible = false; hidden.add(spill(5));
  rack.add(new T.Mesh(), new T.PointLight());
  scene.add(new T.DirectionalLight(), rack, hidden, spill(3), spill(0), spill(3));
  assert.equal(spillOrder(scene, state), 4);
  assert.deepEqual(Array.from(state.uniforms.uSpillChannel.value.slice(0, 6)), [-1, 3, 0, 3, -1, -1]);
  // A bake swaps both volumes in under the same uniforms and releases the old ones.
  const uniform = state.uniforms.uSpillVis0, old = uniform.value; let released = false; old.addEventListener('dispose', () => {released = true;});
  const volume = bakeSpill(T, [new T.Group()], [{position: [0, 100, 0], reach: 420}]);
  updateSpill(state, volume);
  assert.equal(state.uniforms.uSpillVis0, uniform); assert.equal(uniform.value, volume.textures[0]); assert.ok(released);
  assert.deepEqual(state.uniforms.uSpillMin.value.toArray(), SPILL_BOX.min);
  // The same materials that read the occlusion read the spill.
  const steel = new T.MeshStandardMaterial(); scene.add(new T.Mesh(new T.BoxGeometry(1, 1, 1), steel));
  applyOcclusion(T, scene, state);
  assert.equal(steel.defines.USE_SPILL_VIS, '');
  const shader = {uniforms: {}, vertexShader: '#include <common>\n#include <project_vertex>', fragmentShader: '#include <common>'};
  steel.onBeforeCompile(shader);
  assert.equal(shader.uniforms.uSpillChannel, state.uniforms.uSpillChannel);
  assert.match(shader.fragmentShader, /float spillShare\( int channel, vec4 a, vec4 b \)/);
});

// ---- the floor's sheen -----------------------------------------------------------
test("the floor's mirror is the view turned over under the floor, read where it was taken, and fades out when asked", () => {
  const mirror = createFloorMirror(T, {type: T.UnsignedByteType, samples: 0});
  mirror.setSize(900, 600);
  assert.deepEqual([mirror.target.width, mirror.target.height], [300, 200], 'a third the size');
  assert.ok(mirror.target.depthTexture, 'with its depths, for the softness');
  assert.deepEqual([mirror.reach.width, mirror.reach.height], [300, 200]);
  const view = new T.PerspectiveCamera(30, 1.5, 20, 12000); view.position.set(600, 400, 800); view.lookAt(0, 100, 0); view.updateMatrixWorld(true);
  mirror.place(view);
  const eye = new T.Vector3().setFromMatrixPosition(mirror.camera.matrixWorld);
  assert.deepEqual(eye.toArray().map(Math.round), [600, -400, 800]);
  assert.ok(mirror.camera.matrixWorld.determinant() > 0, 'a proper camera: nothing drawn inside out');
  assert.equal(mirror.uniforms.uMirrorSheen.value.w, 400, "the eye's height over the floor");
  // A point of the floor lies in the mirror's picture where the view sees it, left and right changed over.
  for (const point of [[0, 0, 0], [200, 0, -150], [-300, 0, 250]]) {
    const seen = new T.Vector3(...point).project(view), read = new T.Vector4(...point, 1).applyMatrix4(mirror.uniforms.uMirrorMatrix.value);
    assert.ok(Math.abs(read.x / read.w - (1 - (seen.x + 1) / 2)) < 1e-6 && Math.abs(read.y / read.w - (seen.y + 1) / 2) < 1e-6);
  }
  // A part above the floor is seen from below: mirrored about the floor.
  const part = new T.Vector3(100, 120, 0), under = new T.Vector3(100, -120, 0).project(view), up = part.clone().project(mirror.camera);
  assert.ok(Math.abs(up.x + under.x) < 1e-6 && Math.abs(up.y - under.y) < 1e-6);
  // The sheen eases out and back; once out, the mirror need not be drawn.
  assert.deepEqual([mirror.uniforms.uMirrorSheen.value.x, mirror.uniforms.uMirrorSheen.value.y, mirror.uniforms.uMirrorSheen.value.z], [...MIRROR_SHEEN, MIRROR_REACH]);
  assert.equal(mirror.show(true, .016), true);
  assert.equal(mirror.show(false, .016), true, 'still fading');
  assert.ok(mirror.uniforms.uMirrorSheen.value.y < MIRROR_SHEEN[1] && mirror.uniforms.uMirrorSheen.value.y > 0);
  let shown = true; for (let i = 0; i < 120; i++) shown = mirror.show(false, .016);
  assert.equal(shown, false); assert.equal(mirror.uniforms.uMirrorSheen.value.y, 0);
  for (let i = 0; i < 120; i++) shown = mirror.show(true, .016);
  assert.equal(shown, true); assert.equal(mirror.uniforms.uMirrorSheen.value.y, MIRROR_SHEEN[1]);
  // The floor's material reads it, after its own shader edits.
  const floor = new T.MeshPhysicalMaterial(), key = floor.customProgramCacheKey();
  mirrorFloor(floor, mirror);
  assert.notEqual(floor.customProgramCacheKey(), key);
  const shader = {uniforms: {}, vertexShader: '#include <common>\n#include <project_vertex>', fragmentShader: '#include <common>\n#include <opaque_fragment>'};
  floor.onBeforeCompile(shader);
  assert.equal(shader.uniforms.uMirror.value, mirror.target.texture);
  assert.match(shader.vertexShader, /vMirror = uMirrorMatrix \* modelMatrix \* vec4\( transformed, 1\. \);/);
  assert.match(shader.fragmentShader, /if \( uMirrorSheen\.y > 0\. \) \{[\s\S]*outgoingLight \+= max\( mirrorLight, 0\. \)[\s\S]*\}\n#include <opaque_fragment>/);
  assert.equal(shader.uniforms.uMirrorReach.value, mirror.reach.texture, 'and how far the nearest part round each pixel is');
});
