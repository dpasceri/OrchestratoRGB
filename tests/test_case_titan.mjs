// The TITAN 360 cooler's models built headless with the bundled three.js:
// sizes against Corsair's published figures, the screen and lit parts left
// dark, the ports, the tube between two ports, and the cost.
import test from 'node:test';
import assert from 'node:assert/strict';
import { counted } from './build_work.mjs';
import { readFileSync } from 'node:fs';

const assets = new URL('../ledlab/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const titan = await import(new URL('case-titan.js', assets));
const {createTitanPump, createTitanRadiator, createTitanTube, portInWorld, TITAN_DIMENSIONS, TITAN_SCREEN, TITAN_LIGHTS, TITAN_INFO} = titan;

const box = object => new T.Box3().setFromObject(object);
const named = (root, name) => {let found = null; root.traverse(o => {if (o.name === name) found = o;}); return found;};
const cost = (...roots) => {
  let draws = 0, triangles = 0;
  for (const root of roots) root.traverse(o => {
    if (!o.isMesh) return;
    draws++; triangles += (o.geometry.index ? o.geometry.index.count : o.geometry.attributes.position.count) / 3;
  });
  return {draws, triangles};
};
const near = (a, b, tolerance, what) => assert.ok(Math.abs(a - b) <= tolerance, `${what}: ${a} against ${b} ± ${tolerance}`);

test('both models build headless in a blink, every number finite', () => {
  // What they make, counted (build_work.mjs): about 0.96 million numbers. And how
  // long their first build takes, as this thread's processor time: within 1.5 s.
  const { value: [pump, radiator], work, ms } = counted(T, () => [createTitanPump(T), createTitanRadiator(T)]);
  assert.ok(work <= 16_000_000, `${work} numbers made`);
  assert.ok(ms < 1500, `built in ${Math.round(ms)} ms of processor time`);
  for (const root of [pump.root, radiator.root]) root.traverse(o => {
    if (!o.isMesh) return;
    for (const [name, attribute] of Object.entries(o.geometry.attributes))
      assert.ok(attribute.array.every(Number.isFinite), `${o.name}: ${name} has a NaN or infinity`);
  });
  assert.deepEqual(Object.keys(TITAN_INFO).sort(), ['about', 'kind', 'model']);
});

test('head and radiator stay within 16 draws and 40,000 triangles together', () => {
  const {draws, triangles} = cost(createTitanPump(T).root, createTitanRadiator(T).root);
  assert.ok(draws <= 16, `${draws} draws`);
  assert.ok(triangles <= 40000, `${triangles} triangles`);
});

test('the head is the published size: 78 mm across, 69 mm with the plain cap plus 6 for the screen cap', () => {
  const pump = createTitanPump(T, {bracket: null});
  // The cap's sides stand on the collar's 78 mm rounded square, 7.6 mm toward -X of the cold plate.
  const sides = box(named(pump.root, 'TITAN · Cap side light')), size = sides.getSize(new T.Vector3());
  near(size.x, TITAN_DIMENSIONS.pump.width, .1, 'cap width'); near(size.z, TITAN_DIMENSIONS.pump.depth, .1, 'cap depth');
  near((sides.min.x + sides.max.x) / 2, -7.6, .05, 'cap middle');
  // Corsair's caps: the plain one 30 mm high, the screen cap 36.
  const whole = box(pump.root);
  near(whole.max.y, TITAN_DIMENSIONS.pump.heightPlainCap + 6, 1, 'height with the screen cap');
  assert.ok(Math.abs(whole.min.y) < .1, `the contact face is y 0: ${whole.min.y}`);
  // The copper: 55 mm published, 56 on the guide's drawing.
  const copper = box(named(pump.root, 'TITAN · Copper')).getSize(new T.Vector3());
  near(copper.x, 55, 1.2, 'copper'); near(copper.z, 55, 1.2, 'copper');
  // The elbows stand off the +X face; nothing reaches past the cap toward -X.
  near(whole.min.x, -46.6, .05, 'the -X face'); assert.ok(whole.max.x > 47 && whole.max.x < 49, `elbows reach x ${whole.max.x}`);
  // The AMD bracket's screws sit at the socket's 54 x 90 mm.
  const fitted = box(createTitanPump(T).root);
  near(fitted.max.z, 45 + 5, .1, 'the bracket lobes'); near(fitted.min.y, -6, .1, 'the screws reach the board');
});

test('the radiator is 396 x 120 x 27 mm, its tubes leaving one end tank', () => {
  const radiator = createTitanRadiator(T);
  const body = box(named(radiator.root, 'TITAN radiator · Body')).getSize(new T.Vector3());
  near(body.x, TITAN_DIMENSIONS.radiator.length, .1, 'length'); near(body.y, TITAN_DIMENSIONS.radiator.thickness, .1, 'thickness');
  near(body.z, TITAN_DIMENSIONS.radiator.width, .1, 'width');
  // Three fans at a 120 mm pitch.
  assert.deepEqual(radiator.fans.slice(1).map((c, i) => +(c - radiator.fans[i]).toFixed(3)), [120, 120]);
  assert.equal(radiator.ports.length, 2);
  for (const port of radiator.ports) {
    assert.deepEqual(port.direction, [0, 1, 0]);
    assert.ok(port.position[0] > 177.5 && port.position[0] < 198, `on the +X end tank: ${port.position}`);
    near(port.position[1], 13.5 + 14, .01, 'top of its ferrule');
  }
});

test('the screen is a dark disc whose UVs span its picture, up toward the sockets', () => {
  const pump = createTitanPump(T), {screen} = pump;
  assert.equal(screen.name, 'TITAN · Screen');
  assert.deepEqual(screen.material.emissive.toArray(), [0, 0, 0]);
  assert.ok(!screen.material.map && !screen.material.emissiveMap, 'nothing drawn on it');
  const p = screen.geometry.attributes.position, uv = screen.geometry.attributes.uv;
  let u0 = 1, u1 = 0, v0 = 1, v1 = 0, right = 0, up = 0;
  for (let i = 0; i < p.count; i++) {
    u0 = Math.min(u0, uv.getX(i)); u1 = Math.max(u1, uv.getX(i)); v0 = Math.min(v0, uv.getY(i)); v1 = Math.max(v1, uv.getY(i));
    if (p.getX(i) > p.getX(right)) right = i;
    if (p.getZ(i) < p.getZ(up)) up = i;
    near(p.getY(i), TITAN_SCREEN.centre[1], 1e-4, 'flat');
  }
  for (const [a, b] of [[u0, 0], [u1, 1], [v0, 0], [v1, 1]]) near(a, b, 1e-6, 'UV span');
  near(uv.getX(right), 1, 1e-6, 'u grows toward +X'); near(uv.getY(up), 1, 1e-6, 'v grows toward -Z');
  // The visible round is the 2.1-inch panel's.
  const size = box(screen).getSize(new T.Vector3());
  near(size.x, TITAN_SCREEN.visibleDiameter, .02, 'screen'); near(TITAN_SCREEN.visibleDiameter, 53.3, .1, 'panel');
  assert.deepEqual([...TITAN_SCREEN.resolution], [480, 480]);
});

test('each lit part is its own dark mesh, with what the hub counts there', () => {
  const pump = createTitanPump(T);
  assert.deepEqual(pump.lights.map(l => l.name), ['ring', 'skirt', 'top']);
  for (const light of pump.lights) {
    assert.ok(light.mesh?.isMesh, light.name);
    assert.equal(light.mesh.name, TITAN_LIGHTS.find(l => l.name === light.name).mesh);
    assert.deepEqual(light.mesh.material.emissive.toArray(), [0, 0, 0], `${light.name} is unlit`);
    // u runs once round the head.
    const uv = light.mesh.geometry.attributes.uv;
    let u0 = 1, u1 = 0;
    for (let i = 0; i < uv.count; i++) {u0 = Math.min(u0, uv.getX(i)); u1 = Math.max(u1, uv.getX(i));}
    near(u0, 0, 1e-6, `${light.name} u`); near(u1, 1, 1e-6, `${light.name} u`);
  }
  // The hub: 20 for the cooler and 24 for its screen cap, Corsair's 44 in all.
  const counts = Object.fromEntries(TITAN_LIGHTS.map(l => [l.name, [l.group, l.count]]));
  assert.deepEqual(counts, {ring: ['cap', 24], skirt: ['cooler', 20], top: [null, null]});
  // Each lit mesh is apart from every other mesh.
  const meshes = []; pump.root.traverse(o => {if (o.isMesh) meshes.push(o);});
  for (const light of pump.lights) assert.equal(meshes.filter(m => m.material === light.mesh.material).length, 1);
});

test('the tubes leave the +X face upward through the ferrules, and the swivel turns them', () => {
  const {ports} = createTitanPump(T);
  assert.equal(ports.length, 2);
  for (const port of ports) {
    assert.deepEqual(port.direction, [0, 1, 0]);
    assert.ok(port.position[0] > 31.3 && port.position[0] < 49, `beside the +X face: ${port.position}`);
    near(Math.abs(port.position[2]), 26.9 / 2, 1e-6, 'elbow spacing');
    assert.ok(port.position[1] > 42.6, `above the collar: ${port.position}`);
  }
  // Turned a quarter about its stub, an outlet points along +Z, still the same distance out.
  const turned = createTitanPump(T, {swivel: 90}).ports[0];
  for (const [a, b] of turned.direction.map((v, i) => [v, [0, 0, 1][i]])) near(a, b, 1e-6, 'turned outlet');
  near(Math.hypot(turned.position[1] - 22.2, turned.position[2] + 26.9 / 2), ports[0].position[1] - 22.2, 1e-3, 'turned about the stub');
});

test('a tube joins two ports, leaving and arriving along them, 450 mm long', () => {
  const pump = createTitanPump(T), radiator = createTitanRadiator(T);
  radiator.root.position.set(150, 250, 40); radiator.root.rotation.set(0, 0, Math.PI / 2);
  const scene = new T.Group(); scene.add(pump.root, radiator.root); scene.updateMatrixWorld(true);
  const from = portInWorld(T, pump.root, pump.ports[0]), to = portInWorld(T, radiator.root, radiator.ports[0]);
  const tube = createTitanTube(T, from, to);
  near(tube.length, 450, 1, 'length');
  const start = tube.curve.getPoint(0), end = tube.curve.getPoint(1);
  assert.ok(start.distanceTo(new T.Vector3(...from.position)) < 1e-6 && end.distanceTo(new T.Vector3(...to.position)) < 1e-6, 'its ends are on the ports');
  assert.ok(tube.curve.getTangent(0).dot(new T.Vector3(...from.direction)) > .999, 'it leaves along the first port');
  assert.ok(tube.curve.getTangent(1).dot(new T.Vector3(...to.direction)) < -.999, 'it arrives along the second');
  assert.ok(tube.mesh.geometry.attributes.position.array.every(Number.isFinite));
  // Ports further apart than the tube is long: still joined, gently.
  const far = createTitanTube(T, {position: [0, 0, 0], direction: [0, 1, 0]}, {position: [600, 0, 0], direction: [0, 1, 0]});
  assert.ok(far.length > 600 && far.curve.getPoint(1).distanceTo(new T.Vector3(600, 0, 0)) < 1e-6);
});

test('the module is pure geometry and draws nothing on the screen', () => {
  const source = readFileSync(new URL('case-titan.js', assets), 'utf8').replace(/\/\*[\s\S]*?\*\/|\/\/.*$/gm, '');
  for (const word of ['document', 'window', 'fetch(', 'localStorage', 'sessionStorage', 'indexedDB', 'WebSocket', 'XMLHttpRequest', 'CanvasTexture', 'VideoTexture'])
    assert.ok(!source.includes(word), `uses ${word}`);
});
