// The fan kinds: the twelve fans' stage held to frozen hashes (the floor pair
// and the front three drawn from their kinds' traces, every fan's lights as the
// first drawing has them), and the QX120, RX120, LX120 and LX140 built from
// their kind alone.
// Built headless with the bundled three.js; synthetic fans only, no browser,
// network or household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import crypto from 'node:crypto';

const assets = new URL('../ledlab/', import.meta.url);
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

test("the FRAME 5000D's twelve fans come out as frozen: every buffer, the look and the light", () => {
  assert.deepEqual(Object.keys(FROZEN), Object.keys(CASE_MOUNTS));
  for (const id of Object.keys(CASE_MOUNTS)) for (const airflow of [-1, 1]) {
    const now = frozen(id, airflow);
    assert.equal(now.shape, FROZEN[id][airflow][0], `${id} airflow ${airflow}: geometry`);
    assert.equal(now.look, FROZEN[id][airflow][1], `${id} airflow ${airflow}: names, materials, uniforms, place`);
    if (airflow === 1) assert.equal(now.light, FROZEN[id].light, `${id}: light texture`);
  }
});

// ---- the kinds -----------------------------------------------------------------
const KINDS = [['QX', 34, [0, 1, 2, 3]], ['RX', 8, [2]], ['LX', 18, [0, 2]]];
const pose = airflow => ({position: [0, 0, 0], rotation: [0, 0, 0], airflow});
const meshes = root => {const list = []; root.traverse(o => {if (o.isMesh && o.material.visible !== false) list.push(o);}); return list;};
const triangles = g => (g.index ? g.index.count : g.attributes.position.count) / 3;
const boxOf = object => new T.Box3().setFromObject(object).getSize(new T.Vector3());
const rowOf = (data, row) => Array.from({length: LIGHT_TEXELS}, (_, j) => Array.from(data.slice((row * LIGHT_TEXELS + j) * 4, (row * LIGHT_TEXELS + j) * 4 + 3)));
const litRows = data => Array.from({length: LIGHT_ROWS}, (_, r) => r).filter(r => rowOf(data, r).some(rgb => rgb.some(Boolean)));

test('each kind builds from its kind alone: 120 × 120 × 25 and its own count of lights', () => {
  for (const [kind, leds] of KINDS) for (const airflow of [-1, 1]) {
    const view = createFan(T, {kind, size: 120}, pose(airflow));
    view.root.updateMatrixWorld(true);
    // The frame: 120 square within 0.1 mm (its seam line stands 0.02 proud);
    // 25 deep, its rubber pads 0.45 proud on each face. On the RX the word
    // mark printed on each side plate stands with it, 1.61 out of the side.
    const frame = boxOf(view.frame), wide = kind === 'RX' ? 123.22 : 120;
    assert.ok(Math.abs(frame.x - wide) <= .1 && Math.abs(frame.y - 120) <= .1, `${kind} frame ${frame.x} × ${frame.y}`);
    assert.ok(frame.z >= 25 && frame.z <= 26, `${kind} frame depth ${frame.z}`);
    // The whole fan: only the RX's side plates stand out of the square, 1.55
    // each side, with the mark 0.06 on them.
    const all = boxOf(view.root);
    assert.ok(Math.abs(all.y - 120) <= .1 && all.z <= 26, `${kind} ${all.toArray()}`);
    assert.ok(Math.abs(all.x - wide) <= .1, `${kind} width ${all.x}`);
    assert.equal(view.ledCount, leds); assert.equal(FAN_KINDS[`${kind}120`].ledCount, leds);
    assert.equal(createFan(T, {kind, size: 120, ledCount: leds}, pose(airflow)).ledCount, leds);
    assert.throws(() => createFan(T, {kind, size: 120, ledCount: leds + 1}, pose(airflow)), /has \d+ lights/);
    assert.equal(view.segments.reduce((n, [, count]) => n + count, 0), leds, `${kind}: the rings hold every light once`);
    assert.equal(view.size, 120); assert.equal(view.mount.size, 120);
  }
});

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

test('no geometry holds a NaN, and each kind costs what its siblings do', () => {
  const second = {QX: 5, RX: 3, LX: 7};
  let draws = 0, total = 0;
  for (const [kind] of KINDS) for (const airflow of [-1, 1]) {
    const view = createFan(T, {kind, size: 120}, pose(airflow)), list = meshes(view.root);
    for (const mesh of list) for (const [name, attribute] of Object.entries(mesh.geometry.attributes))
      assert.ok(attribute.array.every(Number.isFinite), `${kind} ${mesh.name} ${name}`);
    const tris = list.reduce((n, m) => n + triangles(m.geometry), 0);
    // Four draws a fan and under 10,000 triangles, as the stage's twelve fans
    // (4 draws, 5,976 to 6,404 triangles; twelve held to 48 and 120,000).
    assert.equal(list.length, 4, `${kind} draws`);
    assert.ok(tris <= 10000, `${kind} airflow ${airflow}: ${tris} triangles`);
    if (airflow === -1) {draws += list.length * second[kind]; total += tris * second[kind];}
  }
  // Fifteen 120s, as a slave's fans may be: 5 QX120, 3 RX120, 7 LX120.
  assert.ok(draws <= 15 * 4 && total <= 150000, `${draws} draws, ${total} triangles`);
});

test('a kind turns round as the real one does: the QX and RX whole, the LX into the reverse-blade LX-R', () => {
  for (const [kind] of KINDS) {
    const view = createFan(T, {kind, size: 120}, pose(-1)), blades = view.blades.geometry, frame = view.frame.geometry;
    assert.deepEqual([view.exit, view.spin, view.hubFace], [-1, 1, 1]);
    setCaseFanPose(T, view, pose(1));
    assert.notEqual(view.blades.geometry, blades, `${kind}: new blades`);
    if (kind === 'LX') {
      assert.deepEqual([view.exit, view.spin, view.hubFace], [1, 1, 1]);
      assert.equal(view.frame.geometry, frame, 'the LX-R keeps its frame: its lit face stays F');
    } else {
      assert.deepEqual([view.exit, view.spin, view.hubFace], [1, -1, -1]);
      assert.notEqual(view.frame.geometry, frame, `${kind}: the frame turns round with it`);
    }
    // The edge that leads the rotation sits on the side the air comes in by:
    // on the first blade (its triangles come first), half way out.
    for (const airflow of [-1, 1]) {
      setCaseFanPose(T, view, pose(airflow));
      const p = view.blades.geometry.attributes.position, mid = (view.kind.hub.r + view.kind.blades.tip) / 2, first = p.count / view.kind.blades.count;
      let lead = null, ref = null;
      for (let i = 0; i < first; i++) {
        if (Math.abs(Math.hypot(p.getX(i), p.getY(i)) - mid) > 2) continue;
        const a = Math.atan2(p.getY(i), p.getX(i)); ref ??= a;
        const along = view.spin * (((a - ref + 3 * Math.PI) % (2 * Math.PI)) - Math.PI);
        if (!lead || along > lead.along) lead = {along, z: p.getZ(i)};
      }
      assert.ok(lead && Math.sign(lead.z - view.hubFace * view.kind.blades.shift) === -view.exit, `${kind} airflow ${airflow}`);
    }
  }
});

test("a kind's view poses, paints, fades and spins as a first-PC fan's does", () => {
  const view = createFan(T, {kind: 'RX', size: 120, name: 'Synthetic RX'}, pose(-1));
  assert.equal(view.root.name, 'Synthetic RX');
  setCaseFanPose(T, view, {position: caseToLayout([100, 200, 30]), rotation: [0, 90, 0], airflow: -1});
  assert.deepEqual(view.root.position.toArray().map(v => Math.round(v * 1e6) / 1e6), [100, 200, 30]);
  paintCaseFan(T, view, {status: 'ok', colors: Array.from({length: 8}, () => [255, 0, 0])});
  setFanPower(view, .5);
  assert.equal(view.lights.material.emissiveIntensity, fans.LED_GAIN * .5);
  const state = motion.createFanMotion(T, view);
  motion.setMotionTelemetry(state, {status: 'ok', rpm: 1500, valid_for_ms: 5000}, 0);
  for (let t = 0; t < 1000; t += 16) motion.advanceFanMotion(T, state, .016, t);
  assert.notEqual(view.rotor.rotation.z, 0);
  assert.equal(view.light.uniforms.uRotor.value, view.rotor.rotation.z);
});

test('createFan draws a QX140 or LX140 as the FRAME 5000D\'s fans are drawn, and refuses a kind it has no model of', () => {
  const kindFan = createFan(T, {kind: 'QX', size: 140}, pose(-1)), caseFan = createCaseFan(T, {id: 'fan-4', channel: 4, model: 'QX', led_count: 34}, pose(-1));
  assert.equal(kindFan.frame.geometry, caseFan.frame.geometry);
  assert.equal(kindFan.blades.geometry, caseFan.blades.geometry);
  assert.deepEqual(kindFan.segments, FAN_MODELS.QX.segments);
  // The LX140 is the front three's trace, its lights the first drawing's.
  const lx = createFan(T, {kind: 'LX', size: 140}, pose(-1)), front = createCaseFan(T, {id: 'fan-14', channel: 14, model: 'LX', led_count: 18}, pose(-1));
  for (const part of ['frame', 'blades', 'hub', 'lights']) assert.equal(lx[part].geometry, front[part].geometry, part);
  assert.ok(lx.kind && lx.kind === FAN_KINDS.LX140, 'the LX140 kind');
  assert.deepEqual(lx.segments, FAN_MODELS.LX.segments);
  assert.throws(() => createFan(T, {kind: 'RX', size: 140}, pose(-1)), /No model of a RX140/);
  assert.throws(() => createFan(T, {kind: 'QX', size: 92}, pose(-1)));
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

test('the LX carries its wires out along a vane on a shelf, under two clips, into the frame: the bracket seen from inside a case', () => {
  const cable = LXK.stator.cable;
  assert.equal(cable.wires, 6); assert.equal(cable.clips.length, 2); assert.equal(cable.vane, 7);
  for (const airflow of [-1, 1]) {
    const view = atMiddle(createFan(T, {kind: 'LX', size: 120}, pose(airflow)));
    // Each clip's top stands just under the face, over the wires' far side, where Corsair's 08 has it.
    for (const [r, t] of cable.clips) assert.ok(Math.abs(firstHit(view, r, t) - cable.clip[2]) < .05, `clip at ${r}, ${t}: ${firstHit(view, r, t)}`);
    // The wires lie packed on the shelf along the vane; past the bore they dive into the frame.
    for (const [r, t, depth] of cable.path.filter(([, , , spread]) => spread === 1)) {
      const d = firstHit(view, r, t);
      assert.ok(d > depth - cable.wire / 2 - .05 && d < depth + .05, `wires at ${r}, ${t}: ${d}`);
    }
    assert.ok(cable.path[0][0] < LXK.stator.cap && cable.path.at(-1)[0] > LXK.faces.stator.dish.from, 'from under the cap into the frame');
    assert.ok(cable.path.at(-1)[2] > flareBelow(cable.path.at(-1)[0], cable.path.at(-1)[1]), 'the wires end inside the frame, under the flare');
    // They run on the clockwise side of their vane, as seen from the stator face.
    for (const [r, t] of cable.path.filter(([r]) => r > 26 && r < 48)) assert.ok(t > vaneAt(r) + 40 * cable.vane, `wires at ${r} beside the vane`);
  }
});

test("the LX's vanes run on over the flare into the corners and stand on its slope all the way", () => {
  const view = atMiddle(createFan(T, {kind: 'LX', size: 120}, pose(-1)));
  // The flare reaches the corners: 36° round, between two vanes, it is still about 0.6 mm below the face at r 64
  // (0.61 by its curve, 0.68 by its facets).
  assert.ok(flareBelow(64, 36) > .5 && firstHit(view, 64, 36) > .4 && firstHit(view, 64, 36) < .8, `flare ${firstHit(view, 64, 36)}`);
  // Vane 1 runs on to its point there: at r 64 its top edge is at the face.
  const hw = (LXK.stator.width - 1) / 2 / 64 * 180 / Math.PI, edge = vaneAt(64) + 40 - hw + .5 / 64 * 180 / Math.PI;
  assert.ok(firstHit(view, 64, edge) < .05, `vane 1 at r 64: ${firstHit(view, 64, edge)}`);
  // Just past the bore no vane floats over the flare: a ray across each, along the face
  // 6.5 mm down (deeper than an RX's vane and above the slope), meets it.
  const r = 52.2;
  for (let v = 0; v < 9; v++) {
    const t = vaneAt(r) + 40 * v, [x, y] = onStator(r, t), tangent = new T.Vector3(-Math.cos(t * Math.PI / 180), -Math.sin(t * Math.PI / 180), 0);
    assert.ok(flareBelow(r, t) > 6.5 + .5, 'the ray is over the slope');
    const start = new T.Vector3(x, y, -HALF_DEPTH + 6.5).addScaledVector(tangent, -2.5), [hit] = new T.Raycaster(start, tangent, 0, 5).intersectObject(view.frame);
    assert.ok(hit, `vane ${v} stands on the flare`);
  }
});

test("the LX's and LX-R's lights are drawn as before: the bracket, the vanes and the flare touch no light", () => {
  const geometryHash = g => {
    const h = crypto.createHash('sha256');
    for (const name of Object.keys(g.attributes).sort()) {const a = g.attributes[name]; h.update(`${name}:${a.itemSize}:${a.array.constructor.name}`); h.update(bytes(a.array));}
    if (g.index) {h.update(`index:${g.index.array.constructor.name}`); h.update(bytes(g.index.array));}
    return hex(h);
  };
  // Hashed from case-fans.js at b2a4d7d.
  const lights = {LX: 'c607923fca916ce1a55e677a0b421004', LXR: 'f3575bf4e50c426a5a3121dd6ce6667e'};
  for (const [kind, expected] of Object.entries(lights)) for (const airflow of [-1, 1])
    assert.equal(geometryHash(createFan(T, {kind, size: 120}, pose(airflow)).lights.geometry), expected, `${kind} airflow ${airflow}`);
});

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

test("the RX carries Corsair's word mark on both side plates, opposite ways up", () => {
  // Real RX fans in a case's top, blowing up, are seen with the Corsair word right side up, and the word is
  // taken to be flipped half round from one side to the other (a guess). Corsair's product pictures have both plates
  // with the tops toward the cap face (03 the left one seen from the cap face, as APH's photograph 016 has
  // it, 05 and 06 the right one); its pictures in a case have the tops toward the stator face. The plate
  // opposite the motor's wires is drawn as 03 and APH have it, the one on the wires' side the other way up.
  for (const airflow of [-1, 1]) {
    const view = createFan(T, {kind: 'RX', size: 120}, pose(airflow)), cap = view.hubFace, mark = coloured(view.frame.geometry, PRINTED);
    // The wires run out to the frame on the side the cap is toward: +X when the cap is on +Z.
    const wires = coloured(view.frame.geometry, WIRY);
    assert.ok(wires.length > 50 && wires.every(q => Math.sign(q[0]) === cap), `airflow ${airflow}: the wires`);
    for (const side of [1, -1]) {
      const pts = mark.filter(q => Math.sign(q[0]) === side);
      // On the plate, 46.9 long and centred along it, its round letters 6.22 tall.
      assert.ok(pts.length > 300 && pts.every(q => side * q[0] > 59.5 && side * q[0] < 61.62), `side ${side}: ${pts.length} points`);
      assert.ok(Math.abs(spread(pts, 1) - 46.9) < .05 && Math.abs(spread(pts, 2) - 6.22) < .03, `${spread(pts, 1)} × ${spread(pts, 2)}`);
      assert.ok(Math.abs(Math.max(...pts.map(q => q[1])) + Math.min(...pts.map(q => q[1]))) < .05, 'centred');
      // Seen from the cap face with the wires on the right it reads downward
      // on both plates: 13 to 17.5 under the middle there is only the I, the
      // word's one plain bar, 14.53 to 15.58 (read the other way, the O's
      // curves would be there).
      const bar = pts.filter(q => -q[1] > 13 && -q[1] < 17.5);
      assert.ok(bar.length >= 4 && bar.every(q => [14.53, 15.58].some(y => Math.abs(-q[1] - y) < .02)), `airflow ${airflow} side ${side}: the I`);
      // The tops of its letters face the cap face, but on the wires' side the
      // stator face: the A is narrow at its top and wide at its foot. The page
      // that stands a slave's fans reads the same from rxWordTops.
      const up = side === cap ? -cap : cap;
      assert.equal(rxWordTops(side), up);
      const a = pts.filter(q => -q[1] > 5.9 && -q[1] < 12.4);
      const top = a.filter(q => up * q[2] > 2.6), foot = a.filter(q => up * q[2] < -2.6);
      assert.ok(spread(top, 1) < 1.6 && spread(foot, 1) > 5, `the A: top ${spread(top, 1)}, foot ${spread(foot, 1)}`);
    }
  }
});

test("the RX's side plates are Corsair's: notched at each end, in a channel, and lit as before", () => {
  const {half: [hy, hz], notch: [nh, nd]} = RXK.side.plate, row = (RXK.side.plate.row + .5) / LIGHT_ROWS;
  assert.deepEqual([hy, hz, nh, nd], [37.7, 9.15, 2.125, 1.2]);
  for (const airflow of [-1, 1]) {
    const view = createFan(T, {kind: 'RX', size: 120}, pose(airflow)), g = view.lights.geometry, p = g.attributes.position, uv = g.attributes.uv;
    let count = 0;
    for (let i = 0; i < p.count; i++) {
      const x = p.getX(i), y = p.getY(i), z = p.getZ(i);
      if (Math.abs(x) < 59) continue;
      count++;
      assert.ok(Math.abs(y) <= hy + 1e-4 && Math.abs(z) <= hz + 1e-4, `plate ${x} ${y} ${z}`);
      assert.ok(!(Math.abs(y) > hy - nd + .01 && Math.abs(z) < nh - .01), `in a notch: ${y} ${z}`);
      // Each point samples the hub's ring at its own angle round the fan.
      const u = (((Math.atan2(x, y) % (2 * Math.PI)) + 2 * Math.PI) % (2 * Math.PI)) / (2 * Math.PI);
      assert.ok(Math.abs(uv.getX(i) - u) < 1e-5 && Math.abs(uv.getY(i) - row) < 1e-6, 'its light');
      // In the channel, 0.48 under the side, but for its bulge in the middle.
      assert.ok(Math.abs(x) >= 59.52 - 1e-4 && Math.abs(x) <= 61.55 + 1e-4, `plate out ${x}`);
    }
    assert.ok(count > 200, `${count} plate points`);
  }
});

test("the RX's light shows what it showed before: its painting, materials and hub untouched", () => {
  // Hashed from case-fans.js at 97ae02d (the plates aside, whose outline is
  // traced): the painted texture, its mean, the light's and the blades'
  // materials and shader patches, the uniforms, and the hub's light geometry.
  const expected = {'-1': ['9cbd8c5493ad4e804513ef9901be2712', 'eeb53b1e844cb2b4f8f8a037960f4e16'], '1': ['9cbd8c5493ad4e804513ef9901be2712', '01ea23d0d2787d113dca72ebb4e17a33']};
  for (const airflow of [-1, 1]) {
    const view = createFan(T, {kind: 'RX', size: 120}, pose(airflow)), h = crypto.createHash('sha256');
    paintCaseFan(T, view, {status: 'ok', colors: testColours(8)});
    h.update(bytes(view.light.data)); h.update(JSON.stringify(view.average));
    for (const m of [view.lights.material, view.blades.material]) {
      h.update(JSON.stringify([m.type, m.color.getHex(), m.emissive.getHex(), m.emissiveIntensity, m.roughness, m.metalness, m.side, Boolean(m.emissiveMap)]));
      const shader = {uniforms: {}, vertexShader: '#include <common>\n#include <begin_vertex>\n', fragmentShader: '#include <common>\n#include <emissivemap_fragment>\n'};
      if (m.onBeforeCompile !== T.Material.prototype.onBeforeCompile) m.onBeforeCompile(shader);
      h.update(shader.vertexShader + shader.fragmentShader + Object.keys(shader.uniforms).sort().join());
    }
    const u = view.light.uniforms; h.update(JSON.stringify([u.uHub.value, u.uTip.value, u.uGlow.value, u.uRotor.value]));
    const g = view.lights.geometry, p = g.attributes.position, hub = crypto.createHash('sha256');
    for (let i = 0; i < p.count; i++) if (Math.hypot(p.getX(i), p.getY(i)) < 50)
      hub.update(JSON.stringify([p.getX(i), p.getY(i), p.getZ(i), g.attributes.normal.getX(i), g.attributes.normal.getY(i), g.attributes.normal.getZ(i), g.attributes.uv.getX(i), g.attributes.uv.getY(i)].map(v => Math.round(v * 1e5))));
    assert.deepEqual([hex(h), hex(hub)], expected[airflow], `airflow ${airflow}`);
  }
});

test("the RX's cap face as Corsair's 02: its pads, the bore's mouth and wall, blade tips out to 57.4", () => {
  for (const airflow of [-1, 1]) {
    const view = createFan(T, {kind: 'RX', size: 120}, pose(airflow)), cap = view.hubFace, g = view.frame.geometry, p = g.attributes.position;
    // The pads, 3.1 to 5.45 round each hole, on both faces.
    const pads = coloured(g, RUBBERY);
    for (const [hx, hy] of [[52.5, 52.5], [-52.5, 52.5], [-52.5, -52.5], [52.5, -52.5]]) for (const f of [1, -1]) {
      const r = pads.filter(q => Math.sign(q[0]) === Math.sign(hx) && Math.sign(q[1]) === Math.sign(hy) && Math.sign(q[2]) === f).map(q => Math.hypot(q[0] - hx, q[1] - hy));
      assert.ok(Math.abs(Math.min(...r) - 3.1) < 1e-3 && Math.abs(Math.max(...r) - 5.45) < 1e-3, `pad ${hx} ${hy} ${f}: ${Math.min(...r)} to ${Math.max(...r)}`);
    }
    // The cap face's flat ends at 58.6, where the bore's rounded entry falls to its wall at 57.7.
    let mouth = Infinity, wall = [];
    for (let i = 0; i < p.count; i++) {
      const r = Math.hypot(p.getX(i), p.getY(i)), depth = 12.5 - cap * p.getZ(i);
      if (Math.abs(depth) < 1e-6) mouth = Math.min(mouth, r);
      if (depth > 1.3 && depth < 16.5 && r > 50 && r < 59) wall.push(r);
    }
    assert.ok(Math.abs(mouth - 58.6) < 1e-3, `mouth ${mouth}`);
    assert.ok(wall.length && wall.every(r => Math.abs(r - 57.7) < 1e-3), `wall ${Math.min(...wall)} to ${Math.max(...wall)}`);
    // The blades' sickle tips reach 57.4, inside the wall.
    const b = view.blades.geometry.attributes.position;
    let tip = 0; for (let i = 0; i < b.count; i++) tip = Math.max(tip, Math.hypot(b.getX(i), b.getY(i)));
    assert.ok(Math.abs(tip - 57.4) < 1e-3 && tip < 57.7, `tips ${tip}`);
  }
  // The corner pockets are shallow, their floors in sight in Corsair's 06: no
  // arm's end and no slot reaches into one (at 22 deep both would).
  assert.equal(RXK.pockets.depth, 5.5);
});

test("the RX's edges and stator face: the boards, the arms as traced, the motor's two bundles of wires on the boards' side", () => {
  for (const airflow of [-1, 1]) {
    const view = createFan(T, {kind: 'RX', size: 120}, pose(airflow)), cap = view.hubFace, g = view.frame.geometry;
    // A board with gold contacts in the slot at the +X end of each slotted edge
    // (the fan turned round carries it to -X), clear of the corner pocket behind.
    const gold = coloured(g, GOLDEN);
    for (const e of [1, -1]) {
      const pts = gold.filter(q => Math.sign(q[1]) === e);
      assert.ok(pts.length && pts.every(q => cap * q[0] > 35 && cap * q[0] < 46.5 && e * q[1] >= 58.3 - 1e-4 && e * q[1] <= 59.2 + 1e-4), `board on edge ${e}`);
    }
    // The wires: from the motor out along two arms to the frame, on the boards' side.
    const wires = coloured(g, WIRY), r = wires.map(q => Math.hypot(q[0], q[1]));
    assert.ok(wires.length && wires.every(q => Math.sign(q[0]) === cap), 'the wires are on the boards\' side');
    assert.ok(Math.min(...r) < 23 && Math.max(...r) > 56.5, `wires ${Math.min(...r)} to ${Math.max(...r)}`);
    assert.ok(wires.every(q => cap * q[2] < -12.5 + 1.8), 'just under the stator face');
  }
  // The nine arms are the RX's own, traced on the plain RX120's 08: 6.3 to
  // 6.4 degrees clockwise of the LX's vanes from 24 to 48 out, seen from that face.
  const lx = FAN_KINDS.LX120.stator.vanes, at = (line, r) => {
    let j = 0; while (j + 2 < line.length && line[j + 1][0] < r) j++;
    const [r0, c0] = line[j], [r1, c1] = line[j + 1]; return c0 + (c1 - c0) * (r - r0) / (r1 - r0);
  };
  for (const r of [24, 30, 36, 42, 48]) {const d = at(RXK.stator.vanes, r) - at(lx, r); assert.ok(d > 6.2 && d < 6.5, `r ${r}: ${d}`);}
  assert.equal(RXK.stator.housing, 22.7);
});

// ---- the floor pair: LX120-R -------------------------------------------------
const floorFan = (id, airflow, model = 'LX') => createCaseFan(T, {id, channel: Number(id.slice(4)), model, led_count: model === 'QX' ? 34 : 18}, casePose(id, airflow));
const sameBytes = (a, b) => assert.deepEqual(bytes(a), bytes(b));

test('the floor pair are drawn as the LX120-R: lit face up, the LX120 turned reverse-blade, four struts', () => {
  for (const id of ['fan-3', 'fan-5']) {
    assert.equal(CASE_MOUNTS[id].kind, 'LXR120');
    const view = floorFan(id, 1), lx = createFan(T, {kind: 'LX', size: 120}, pose(1));
    assert.equal(view.kind, FAN_KINDS.LXR120);
    // In the case F, the lit face, points up and the air leaves through it.
    assert.deepEqual([view.exit, view.spin, view.hubFace], [1, 1, 1]);
    view.root.updateMatrixWorld(true);
    const up = new T.Vector3(0, 0, 1).transformDirection(view.root.matrixWorld);
    assert.ok(up.y > .999, `F points ${up.toArray()}`);
    // The blades are the LX120's own plan, as Corsair's LX120-R pictures show.
    sameBytes(view.blades.geometry.attributes.position.array, lx.blades.geometry.attributes.position.array);
    // The lit face and frame are the LX's; the cap and the struts are its own.
    assert.equal(FAN_KINDS.LXR120.faces, FAN_KINDS.LX120.faces);
    assert.equal(FAN_KINDS.LXR120.stator.arms.count, 4);
    assert.ok(FAN_KINDS.LXR120.hub.cap > FAN_KINDS.LX120.hub.cap);
    view.frame.geometry.computeBoundingBox();
    const frame = view.frame.geometry.boundingBox.getSize(new T.Vector3());
    assert.ok(Math.abs(frame.x - 120) <= .1 && Math.abs(frame.y - 120) <= .1 && frame.z <= 26, `${frame.toArray()}`);
    const list = meshes(view.root);
    assert.equal(list.length, 4);
    assert.ok(list.reduce((n, m) => n + triangles(m.geometry), 0) <= 10000);
    for (const mesh of list) for (const attribute of Object.values(mesh.geometry.attributes)) assert.ok(attribute.array.every(Number.isFinite), mesh.name);
  }
});

test("the floor pair's lights fall where they did: each LED alone gives the old drawing's texture", () => {
  // The texture is the only way a light reaches the drawing; it is filled
  // from the fan's id (the stage's own places), as the first drawing fills it.
  for (const id of ['fan-3', 'fan-5']) {
    const view = floorFan(id, 1);
    for (let i = 0; i < 18; i++) {
      const colors = Array.from({length: 18}, (_, k) => k === i ? [255, 40, 0] : [0, 0, 0]);
      paintCaseFan(T, view, {status: 'ok', colors});
      const expected = new Uint8Array(LIGHT_TEXELS * LIGHT_ROWS * 4);
      fans.fillFanLight(expected, id, FAN_MODELS.LX.segments, colors);
      sameBytes(view.light.data, expected);
    }
  }
});

test('a floor mount whose fan is not an LX keeps the first drawing', () => {
  assert.equal(floorFan('fan-3', 1, 'QX').kind, undefined);
});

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

test("the front three are drawn as the LX140: 140 square, the LX120's seven blades at 7/6, its own holes", () => {
  for (const id of FRONT) {
    assert.equal(CASE_MOUNTS[id].kind, 'LX140');
    for (const airflow of [-1, 1]) {
      const view = frontFan(id, airflow);
      assert.equal(view.kind, LX4);
      // F, the lit face with the rotor's cap, looks out through the front; the vanes look into the case.
      view.root.updateMatrixWorld(true);
      assert.equal(view.hubFace, 1);
      assert.ok(new T.Vector3(0, 0, 1).transformDirection(view.root.matrixWorld).x > .999);
      view.frame.geometry.computeBoundingBox();
      const frame = view.frame.geometry.boundingBox.getSize(new T.Vector3());
      assert.ok(Math.abs(frame.x - 140) <= .1 && Math.abs(frame.y - 140) <= .1 && frame.z >= 25 && frame.z <= 26, `${frame.toArray()}`);
      const list = meshes(view.root);
      assert.equal(list.length, 4);
      assert.ok(list.reduce((n, m) => n + triangles(m.geometry), 0) <= 10000);
      for (const mesh of list) for (const attribute of Object.values(mesh.geometry.attributes)) assert.ok(attribute.array.every(Number.isFinite), mesh.name);
    }
  }
  assert.equal(LX4.blades.count, 7);
  assert.deepEqual(LX4.blades.trace.slice(1), FAN_KINDS.LX120.blades.trace.map(([r, c, w]) => [r * 7 / 6, c, w]));
  assert.ok(LX4.blades.trace[0][0] < LX4.hub.r, 'the blades start inside the hub');
  // The pads, 3.8 to 6.65 round holes 62.5 from the middle each way, on both faces.
  const pads = coloured(frontFan('fan-16', -1).frame.geometry, RUBBERY);
  for (const [hx, hy] of [[62.5, 62.5], [-62.5, 62.5], [-62.5, -62.5], [62.5, -62.5]]) for (const f of [1, -1]) {
    const r = pads.filter(q => Math.sign(q[0]) === Math.sign(hx) && Math.sign(q[1]) === Math.sign(hy) && Math.sign(q[2]) === f).map(q => Math.hypot(q[0] - hx, q[1] - hy));
    assert.ok(Math.abs(Math.min(...r) - 3.8) < 1e-3 && Math.abs(Math.max(...r) - 6.65) < 1e-3, `pad ${hx} ${hy} ${f}`);
  }
});

test("the LX140's stator face as Corsair's 12: nine vanes into the corners, the wires out along one under two clips", () => {
  const cable = LX4.stator.cable;
  assert.equal(cable.wires, 6); assert.equal(cable.clips.length, 2); assert.equal(cable.vane, 7);
  assert.equal(LX4.stator.width, 4.4);
  for (const airflow of [-1, 1]) {
    const view = atMiddle(createFan(T, {kind: 'LX', size: 140}, pose(airflow)));
    // Each clip's top just under the face, over the wires' far side, where 12 has it.
    for (const [r, t] of cable.clips) assert.ok(Math.abs(firstHit(view, r, t) - cable.clip[2]) < .05, `clip at ${r}, ${t}: ${firstHit(view, r, t)}`);
    // The wires lie packed beside the vane; from under the cap; past the bore they dive into the frame.
    for (const [r, t, depth] of cable.path.filter(([, , , spread]) => spread === 1)) {
      const d = firstHit(view, r, t);
      assert.ok(d > depth - cable.wire / 2 - .05 && d < depth + .05, `wires at ${r}, ${t}: ${d}`);
    }
    assert.ok(cable.path[0][0] < LX4.stator.cap && cable.path.at(-1)[0] > LX4.faces.stator.dish.from, 'from under the cap into the frame');
    assert.ok(cable.path.at(-1)[2] > flare140(cable.path.at(-1)[0], cable.path.at(-1)[1]), 'the wires end inside the frame, under the flare');
    for (const [r, t] of cable.path.filter(([r]) => r > 26 && r < 56)) assert.ok(t > vane140(r) + 40 * cable.vane, `wires at ${r} beside the vane`);
    // Vane 1 runs on to its point in the corner, 79.5 out: at r 78 its top edge is at the face.
    const hw = (LX4.stator.width - 1) / 2 / 78 * 180 / Math.PI, edge = vane140(78) + 40 - hw + .5 / 78 * 180 / Math.PI;
    assert.ok(firstHit(view, 78, edge) < .05, `vane 1 at r 78: ${firstHit(view, 78, edge)}`);
    // Just past the bore no vane floats over the flare: a ray across each, 6.5 mm down, meets it.
    const r = LX4.faces.stator.dish.from + .5;
    for (let v = 0; v < 9; v++) {
      const t = vane140(r) + 40 * v, [x, y] = onStator(r, t), tangent = new T.Vector3(-Math.cos(t * Math.PI / 180), -Math.sin(t * Math.PI / 180), 0);
      assert.ok(flare140(r, t) > 6.5 + .5, 'the ray is over the slope');
      const start = new T.Vector3(x, y, -HALF_DEPTH + 6.5).addScaledVector(tangent, -2.5), [hit] = new T.Raycaster(start, tangent, 0, 5).intersectObject(view.frame);
      assert.ok(hit, `vane ${v} stands on the flare`);
    }
  }
});

test("the front three's lights show what they showed before: the same geometry, places and painting", () => {
  const geometryHash = g => {
    const h = crypto.createHash('sha256');
    for (const name of Object.keys(g.attributes).sort()) {const a = g.attributes[name]; h.update(`${name}:${a.itemSize}:${a.array.constructor.name}`); h.update(bytes(a.array));}
    if (g.index) {h.update(`index:${g.index.array.constructor.name}`); h.update(bytes(g.index.array));}
    return hex(h);
  };
  for (const id of FRONT) for (const airflow of [-1, 1]) {
    const view = frontFan(id, airflow);
    // Hashed from case-fans.js at 439a869, where the front three were drawn
    // from FAN_MODELS' proportions: loops, lips, hub ring and bar.
    assert.equal(geometryHash(view.lights.geometry), 'd1fdbab435119f0c9c2e4dcddab33d4b', `${id} airflow ${airflow}`);
    // The blades take the loops' light from the first drawing's radii.
    assert.deepEqual([view.light.uniforms.uHub.value, view.light.uniforms.uTip.value], [140 * FAN_MODELS.LX.hub, 140 * .438]);
    assert.equal(view.rings, undefined);
  }
  // Each LED alone gives the first drawing's texture: filled from the fan's id, the stage's own places.
  for (const id of FRONT) {
    const view = frontFan(id, 1);
    for (let i = 0; i < 18; i++) {
      const colors = Array.from({length: 18}, (_, k) => k === i ? [255, 40, 0] : [0, 0, 0]);
      paintCaseFan(T, view, {status: 'ok', colors});
      const expected = new Uint8Array(LIGHT_TEXELS * LIGHT_ROWS * 4);
      fans.fillFanLight(expected, id, FAN_MODELS.LX.segments, colors);
      sameBytes(view.light.data, expected);
    }
  }
  // The rotor's cap reaches out to that drawing's hub ring (21.52 to 26.32), outside the real ring (19.1 to 21.95).
  const hub = createFan(T, {kind: 'LX', size: 140}, pose(-1)).hub.geometry.attributes.position, atCap = [];
  for (let i = 0; i < hub.count; i++) if (Math.abs(hub.getZ(i) - 12.3) < 1e-4) atCap.push(Math.hypot(hub.getX(i), hub.getY(i)));
  assert.ok(atCap.some(r => Math.abs(r - (140 * FAN_MODELS.LX.hub - .6)) < 1e-4) && Math.abs(Math.max(...atCap) - LX4.hub.r) < 1e-4, `cap ${Math.max(...atCap)}`);
  assert.equal(frontFan('fan-14', -1).frame.geometry, frontFan('fan-17', -1).frame.geometry, 'the three share their geometry');
});

test('a front mount whose fan is not an LX keeps the first drawing', () => {
  assert.ok(LX4 && frontFan('fan-14', -1).kind === LX4, 'an LX there is the LX140');
  assert.equal(createCaseFan(T, {id: 'fan-14', channel: 14, model: 'QX', led_count: 34}, casePose('fan-14', -1)).kind, undefined);
});
