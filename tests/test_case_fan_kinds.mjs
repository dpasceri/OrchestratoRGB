// The fan kinds, each built from its kind alone with the bundled three.js: painting a kind
// fills its own rings, through the same texture and knee, and a wrong frame leaves it dark;
// a ring starts where it is told and runs the way it is told, and left out it starts at the
// top, never at a datum of the twelve fans' stage. Synthetic fans only, no browser, network
// or household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import crypto from 'node:crypto';

const assets = new URL('../orchestratorgb/page/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const fans = await import(new URL('case-fans.js', assets));
const motion = await import(new URL('case-motion.js', assets));
const {CASE_MOUNTS, caseToLayout, createCaseFan, createFan, setCaseFanPose, paintCaseFan, setFanPower, rxWordTops, FAN_KINDS, FAN_MODELS, LIGHT_TEXELS, LIGHT_ROWS} = fans;

// ---- the twelve fans' stage ----------------------------------------------------
// Each fan's hashes, each id as tests/test_case_model.mjs assigns it, in both airflows:
// `shape` hashes every mesh's geometry (each attribute's name, item size and
// bytes, and the index), `look` the rest of what is drawn (mesh names and
// places, materials, the shader each material's patch makes, the blade
// uniforms, the root's transform), `light` the light texture and the mean
// colour after paintCaseFan with fixed colours.
// The seven QX fans are as case-fans.js drew them at commit e2ad812, before the
// kinds were added. fan-3 and fan-5, the floor pair, are LX120-R fans drawn
// from that kind's trace (FAN_KINDS.LXR120), and fan-14, fan-16 and fan-17, the
// front three, LX140 fans drawn from theirs (FAN_KINDS.LX140), so their shape
// and look are their kinds'. The light of all twelve, which LED shows where
// round the fan, is as it was at e2ad812.
const FROZEN = {
  'fan-1': {light: 'cc8fc658b5ba9706bf815ea0ac172425', '-1': ['1ab0eaee1877b0134b4e610332d8d911', '572a13ed45cb75ff1e444c9f9c5dc191'], '1': ['6998d1682f2210abddb102a605b24f54', '1c2c11f2787a89cc027f7784ef1ef19e']},
  'fan-2': {light: '3eca1f4d657e366e92c81253498c8e23', '-1': ['1ab0eaee1877b0134b4e610332d8d911', '03666b81f3873ac2a40672a3e98c975f'], '1': ['6998d1682f2210abddb102a605b24f54', '80bafd6219111c3758065d32f03e044d']},
  'fan-3': {light: 'f2d7eed7513220a984fc01e3821206df', '-1': ['af5066efd4d131974960c5644ec9ab50', '566b288345869463895fa5d166e024b0'], '1': ['853687c2c35c75453fb00c5dd9404fb9', '9d3737a9d35e7e855d576949660118ac']},
  'fan-4': {light: 'cc8fc658b5ba9706bf815ea0ac172425', '-1': ['1ab0eaee1877b0134b4e610332d8d911', 'fee72721b76aebcbb68933bed7265e59'], '1': ['6998d1682f2210abddb102a605b24f54', 'd9cbf54e9983d908bc852088f55ccde9']},
  'fan-5': {light: 'f2d7eed7513220a984fc01e3821206df', '-1': ['af5066efd4d131974960c5644ec9ab50', 'e611b6f5ebbac1e88152d7f742ec1d97'], '1': ['853687c2c35c75453fb00c5dd9404fb9', 'c8a55e05f3a18d292e948312081731bb']},
  'fan-6': {light: 'cc8fc658b5ba9706bf815ea0ac172425', '-1': ['1ab0eaee1877b0134b4e610332d8d911', 'c6f6c4d8ad24bb1f231bf124ce9d233c'], '1': ['6998d1682f2210abddb102a605b24f54', '487e07d402326a2b449f2496762005de']},
  'fan-13': {light: 'cc8fc658b5ba9706bf815ea0ac172425', '-1': ['8dff98dcb464207e5565de12d5bba557', 'e1ec8705f97a8c71786e20eab731ab3a'], '1': ['ac7479dce4bb5676b209e475583fd64e', '76c6e49dcc94ec68396b24bf39e4dde3']},
  'fan-14': {light: 'f2d7eed7513220a984fc01e3821206df', '-1': ['6e4ca860978267350e073b755d79a2d4', 'c1a6c07a7bcce749e5e27d9b1576993b'], '1': ['222111711538220af181ffe369196125', 'cbe4be4c9e06b8451da51526ab8de51e']},
  'fan-15': {light: '3eca1f4d657e366e92c81253498c8e23', '-1': ['8dff98dcb464207e5565de12d5bba557', 'ff5865364f630b64e44531c8106c4079'], '1': ['ac7479dce4bb5676b209e475583fd64e', 'e72047a62a18b1bdc06345aed9e46a25']},
  'fan-16': {light: 'f2d7eed7513220a984fc01e3821206df', '-1': ['6e4ca860978267350e073b755d79a2d4', '070718c9c0e409f0e8543a1198becfeb'], '1': ['222111711538220af181ffe369196125', '567c5afeed6f9391475831f992256714']},
  'fan-17': {light: 'f2d7eed7513220a984fc01e3821206df', '-1': ['6e4ca860978267350e073b755d79a2d4', '8c02b362e605e32e579e92b27a3fad4c'], '1': ['222111711538220af181ffe369196125', '3885a765372c96f56d9897864d926c6e']},
  'fan-18': {light: '3eca1f4d657e366e92c81253498c8e23', '-1': ['8dff98dcb464207e5565de12d5bba557', '1f3b6867b89c2491b12ded60b1fb88d1'], '1': ['ac7479dce4bb5676b209e475583fd64e', '1b7bc395f56ef94a2b5ba716d2253e9e']},
};
const QX = new Set(['fan-1', 'fan-2', 'fan-4', 'fan-6', 'fan-13', 'fan-15', 'fan-18']);
const casePose = (id, airflow) => {
  const {position} = CASE_MOUNTS[id], x = position[0];
  const rotation = Math.abs(x) > 200 ? [0, 90, 0] : position[1] < 60 ? [-90, 0, 0] : [0, 0, 0];
  return {position: caseToLayout(position), rotation, airflow};
};
const testColours = n => Array.from({length: n}, (_, i) => [(i * 37 + 11) % 256, (i * 91 + 53) % 256, (i * 13 + 200) % 256]);
const bytes = a => Buffer.from(a.buffer, a.byteOffset, a.byteLength);
const hex = h => h.digest('hex').slice(0, 32);
function frozen(id, airflow) {
  const model = QX.has(id) ? 'QX' : 'LX', count = model === 'QX' ? 34 : 18;
  const view = createCaseFan(T, {id, channel: Number(id.slice(4)), name: `Synthetic ${id}`, model, led_count: count}, casePose(id, airflow));
  const shape = crypto.createHash('sha256'), look = crypto.createHash('sha256');
  view.root.updateMatrixWorld(true);
  look.update(JSON.stringify([view.root.name, view.root.matrixWorld.elements, view.size, view.segments, view.ledCount, view.exit, view.spin, view.hubFace]));
  view.root.traverse(o => {
    look.update(JSON.stringify([o.type, o.name, o.position.toArray(), o.rotation.toArray(), o.scale.toArray()]));
    if (!o.isMesh) return;
    const g = o.geometry;
    shape.update(o.name);
    for (const name of Object.keys(g.attributes).sort()) {
      const a = g.attributes[name];
      shape.update(`${name}:${a.itemSize}:${a.array.constructor.name}`); shape.update(bytes(a.array));
    }
    if (g.index) {shape.update(`index:${g.index.array.constructor.name}`); shape.update(bytes(g.index.array));}
    const m = o.material, keys = ['type', 'visible', 'roughness', 'metalness', 'side', 'vertexColors', 'emissiveIntensity', 'transparent', 'opacity'];
    look.update(JSON.stringify([keys.map(k => m[k]), m.color?.getHex(), m.emissive?.getHex(), Boolean(m.emissiveMap)]));
    const shader = {uniforms: {}, vertexShader: '#include <common>\n#include <begin_vertex>\n', fragmentShader: '#include <common>\n#include <emissivemap_fragment>\n'};
    if (m.onBeforeCompile && m.onBeforeCompile !== T.Material.prototype.onBeforeCompile) m.onBeforeCompile(shader);
    look.update(JSON.stringify([shader.vertexShader, shader.fragmentShader, Object.keys(shader.uniforms).sort()]));
  });
  const u = view.light.uniforms;
  look.update(JSON.stringify([u.uHub.value, u.uTip.value, u.uGlow.value, u.uRotor.value]));
  const out = {shape: hex(shape), look: hex(look)};
  if (airflow === 1) {
    const painted = paintCaseFan(T, view, {status: 'ok', colors: testColours(count)});
    const light = crypto.createHash('sha256');
    light.update(bytes(view.light.data)); light.update(JSON.stringify([painted, view.average, view.lights.material.emissiveIntensity, u.uGlow.value]));
    out.light = hex(light);
  }
  return out;
}

// ---- the kinds -----------------------------------------------------------------
const KINDS = [['QX', 34, [0, 1, 2, 3]], ['RX', 8, [2]], ['LX', 18, [0, 2]]];
const pose = airflow => ({position: [0, 0, 0], rotation: [0, 0, 0], airflow});
const meshes = root => {const list = []; root.traverse(o => {if (o.isMesh && o.material.visible !== false) list.push(o);}); return list;};
const triangles = g => (g.index ? g.index.count : g.attributes.position.count) / 3;
const boxOf = object => new T.Box3().setFromObject(object).getSize(new T.Vector3());
const rowOf = (data, row) => Array.from({length: LIGHT_TEXELS}, (_, j) => Array.from(data.slice((row * LIGHT_TEXELS + j) * 4, (row * LIGHT_TEXELS + j) * 4 + 3)));
const litRows = data => Array.from({length: LIGHT_ROWS}, (_, r) => r).filter(r => rowOf(data, r).some(rgb => rgb.some(Boolean)));

test("painting a kind fills its own rings, through the same texture and knee; a wrong frame is dark", () => {
  for (const [kind, leds, rows] of KINDS) {
    const view = createFan(T, {kind, size: 120}, pose(-1));
    for (const [k, [start, count, row]] of view.segments.entries()) {
      const colors = Array.from({length: leds}, (_, i) => i >= start && i < start + count ? [0, 0, 255] : [0, 0, 0]);
      assert.equal(paintCaseFan(T, view, {status: 'ok', colors}), true);
      assert.deepEqual(litRows(view.light.data), [row], `${kind} ring ${k}`);
      assert.ok(rows.includes(row));
    }
    assert.deepEqual(litRows(view.light.data).length, 1);
    paintCaseFan(T, view, {status: 'ok', colors: Array.from({length: leds}, () => [255, 255, 255])});
    assert.ok(view.average.every(v => Math.abs(v - 1) < 1e-6), `${kind} mean ${view.average}`);
    // Full brightness keeps below white: the knee, as for every fan.
    assert.ok(rowOf(view.light.data, rows[0]).every(rgb => rgb[0] < 255), `${kind} held under the knee`);
    for (const fan of [{status: 'unavailable', colors: null}, {status: 'ok', colors: Array.from({length: leds - 1}, () => [9, 9, 9])}]) {
      assert.equal(paintCaseFan(T, view, fan), false);
      assert.ok(view.light.data.every(v => v === 0)); assert.deepEqual(view.average, [0, 0, 0]);
    }
  }
});

test('a ring starts where it is told and runs the way it is told; left out, it starts at the top, never at a first-PC datum', () => {
  // fan-2 is an id of the twelve fans' stage with a calibrated datum of 120°;
  // a kind's fan with that id must not take it.
  // An LED lies between two texels; its brightest texel is within one of it.
  const brightest = (data, row) => {const red = rowOf(data, row).map(rgb => rgb[0]); return red.indexOf(Math.max(...red));};
  const near = (texel, degrees) => {const at = degrees / 360 * LIGHT_TEXELS - .5, d = Math.abs(texel - at); return Math.min(d, LIGHT_TEXELS - d) <= 1;};
  const one = (n, i) => Array.from({length: n}, (_, k) => k === i ? [255, 0, 0] : [0, 0, 0]);
  const plain = createFan(T, {kind: 'LX', size: 120, id: 'fan-2'}, pose(-1));
  paintCaseFan(T, plain, {status: 'ok', colors: one(18, 0)});
  assert.ok(near(brightest(plain.light.data, 0), 0), `LED 0 at the top: texel ${brightest(plain.light.data, 0)}`);
  paintCaseFan(T, plain, {status: 'ok', colors: one(18, 3)});
  assert.ok(near(brightest(plain.light.data, 0), 90), 'LED 3 a quarter turn clockwise');
  const turned = createFan(T, {kind: 'LX', size: 120, rings: [{start: 90, turn: -1}, {start: 0, turn: 1}]}, pose(-1));
  paintCaseFan(T, turned, {status: 'ok', colors: one(18, 0)});
  assert.ok(near(brightest(turned.light.data, 0), 90), 'LED 0 at 90°');
  paintCaseFan(T, turned, {status: 'ok', colors: one(18, 3)});
  assert.ok(near(brightest(turned.light.data, 0), 0), 'and LED 3 back at the top, anticlockwise');
  assert.throws(() => createFan(T, {kind: 'QX', size: 120, rings: [{start: 0, turn: 2}]}, pose(-1)));
});

// ---- the LX's stator face ------------------------------------------------------
// What an intake LX shows inside a case: the face the air leaves by. Corsair's
// LX120 pictures (08 straight on, the
// gallery's BLK_12 lit, BLK_05 at an angle) show it: the motor's wires run out
// along one vane, on a shelf beside it under two clips, into the frame. A
// place on that face is given as seen from it: r from the middle, t degrees
// clockwise from up, depth below the face (which is at z -12.5, the LX's cap
// being on +Z), so x = -r sin t, y = r cos t.
const LXK = FAN_KINDS.LX120, HALF_DEPTH = 12.5;
const onStator = (r, t) => [-r * Math.sin(t * Math.PI / 180), r * Math.cos(t * Math.PI / 180)];
// A fan's root at the world's middle (a pose's place is round the case's layout origin).
const atMiddle = view => {view.root.position.set(0, 0, 0); view.root.updateMatrixWorld(true); return view;};
// How deep below the stator face a ray straight in first meets the frame at r, t.
const firstHit = (view, r, t) => {
  const [x, y] = onStator(r, t), [hit] = new T.Raycaster(new T.Vector3(x, y, -40), new T.Vector3(0, 0, 1)).intersectObject(view.frame);
  return hit ? hit.point.z + HALF_DEPTH : null;
};
const flareBelow = (r, t) => {
  const d = LXK.faces.stator.dish, a = t * Math.PI / 180;
  const rim = Math.min(d.circle, (60 - d.edge) / Math.max(Math.abs(Math.sin(a)), Math.abs(Math.cos(a))));
  return r >= rim ? 0 : d.depth * (1 - (r - d.from) / (rim - d.from)) ** d.curve;
};
// A vane's middle at r, by its trace and the bend over the flare (vane 0; add 40° a vane).
const vaneAt = r => {
  const line = [...LXK.stator.vanes, ...LXK.stator.tips];
  let j = 0; while (j + 2 < line.length && line[j + 1][0] < r) j++;
  const [r0, c0] = line[j], [r1, c1] = line[j + 1]; return c0 + (c1 - c0) * (r - r0) / (r1 - r0);
};

// ---- the RX120 against Corsair's pictures ------------------------------------
// Corsair's RX120 RGB renders (02 and 01 the
// cap face, 12 a side, 03, 05 and 06 at angles, G09 the box's contents) and
// the plain RX120's 08 (the stator face), each laid over the drawing through a
// camera fitted to its outline. A vertex's part is told by its colour.
const RXK = FAN_KINDS.RX120, PRINTED = [.55, .56, .58], GOLDEN = [.3, .2, .045], RUBBERY = [.022, .024, .027], WIRY = [.0032, .0035, .004];
const coloured = (g, rgb) => {
  const p = g.attributes.position, c = g.attributes.color, out = [];
  for (let i = 0; i < p.count; i++) if ([c.getX(i), c.getY(i), c.getZ(i)].every((v, k) => Math.abs(v - rgb[k]) < 1e-5)) out.push([p.getX(i), p.getY(i), p.getZ(i)]);
  return out;
};
const spread = (pts, k) => Math.max(...pts.map(q => q[k])) - Math.min(...pts.map(q => q[k]));

// ---- the floor pair: LX120-R -------------------------------------------------
const floorFan = (id, airflow, model = 'LX') => createCaseFan(T, {id, channel: Number(id.slice(4)), model, led_count: model === 'QX' ? 34 : 18}, casePose(id, airflow));
const sameBytes = (a, b) => assert.deepEqual(bytes(a), bytes(b));

// ---- the front three: LX140 --------------------------------------------------
// Corsair's LX140 gallery (BLK_10, the cap face lit, and BLK_12, the
// stator face lit from behind, both straight on) and Hardware Busters'
// photographs of both faces unlit: seven blades, the LX120's plan at 7/6 of
// each radius, and on the face that looks into the case nine vanes and the
// motor's wires out along one of them under two clips. Its lights are the
// first drawing's. A place on the stator face is given as for the
// LX120 above (its cap is on +Z too).
const LX4 = FAN_KINDS.LX140, FRONT = ['fan-14', 'fan-16', 'fan-17'];
const frontFan = (id, airflow) => createCaseFan(T, {id, channel: Number(id.slice(4)), model: 'LX', led_count: 18}, casePose(id, airflow));
const flare140 = (r, t) => {
  const d = LX4.faces.stator.dish, a = t * Math.PI / 180;
  const rim = Math.min(d.circle, (70 - d.edge) / Math.max(Math.abs(Math.sin(a)), Math.abs(Math.cos(a))));
  return r >= rim ? 0 : d.depth * (1 - (r - d.from) / (rim - d.from)) ** d.curve;
};
const vane140 = r => {
  const line = [...LX4.stator.vanes, ...LX4.stator.tips];
  let j = 0; while (j + 2 < line.length && line[j + 1][0] < r) j++;
  const [r0, c0] = line[j], [r1, c1] = line[j + 1]; return c0 + (c1 - c0) * (r - r0) / (r1 - r0);
};

test('a QX or an LX at 200 is its kind\'s model drawn at that size, as a QX at 140 is; an RX is a 120 alone', () => {
  // The three sizes a fan's owner can say it is. No 200 is traced: a QX or an LX at 200 is FAN_MODELS'
  // drawing at that size, its frame 200 across and its lights and blades where those proportions put them.
  assert.deepEqual([...fans.FAN_SIZES], [120, 140, 200]);
  const glow = view => [view.light.uniforms.uHub.value, view.light.uniforms.uTip.value];
  for (const [kind, leds] of [['QX', 34], ['LX', 18]]) {
    const view = createFan(T, {kind, size: 200, ledCount: leds}, pose(-1)), at140 = createFan(T, {kind, size: 140}, pose(-1));
    assert.deepEqual([view.size, view.mount.size, view.kind ?? null, view.ledCount, view.root.name], [200, 200, null, leds, `${kind}200`]);
    assert.deepEqual(view.segments, FAN_MODELS[kind].segments);
    const frame = boxOf(view.frame), pick = boxOf(view.pick);
    assert.ok(Math.abs(frame.x - 200) < .01 && Math.abs(frame.y - 200) < .01, `${kind}200's frame: ${frame.x} by ${frame.y}`);
    assert.deepEqual([pick.x, pick.y], [200, 200]);
    // The blades take the loops' light between a 140's two radii, each at 200 / 140 of it (an LX140 is traced, its lights the drawing's own).
    glow(view).forEach((r, i) => assert.ok(Math.abs(r - glow(at140)[i] * 200 / 140) < 1e-9, `${kind}200's glow at ${glow(view)}`));
    // Its rings are painted as any fan's are.
    assert.equal(paintCaseFan(T, view, {status: 'ok', colors: testColours(leds)}), true);
  }
  assert.throws(() => createFan(T, {kind: 'RX', size: 200}, pose(-1)), /No model of a RX200/);
  for (const size of [92, 180, 240]) assert.throws(() => createFan(T, {kind: 'QX', size}, pose(-1)), /No model of a QX/);
});
