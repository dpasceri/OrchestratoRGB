// The Corsair ST100 RGB headset stand, built headless with the bundled
// three.js. These pin what must stay put when its drawing changes: the nine
// lights in the order and places seen by eye one at a time on a real one,
// its spot on the desk from the build, its size against the
// listing, the side port under the right light, the arm's tip rounded in plan
// as Corsair's and the reviews' pictures show it, sound geometry in a small
// budget, how its lights are painted and when its cable is rebuilt. No
// browser, network or household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import {counted, cpuMs} from './build_work.mjs';

const assets = new URL('../ledlab/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {createCaseStand, paintCaseStand, setStandCable, STAND_LEDS, STAND_POSE, STAND_DIMENSIONS, PERIMETER} =
  await import(new URL('case-stand.js', assets));

const meshes = root => {const found = []; root.traverse(o => {if (o.isMesh) found.push(o);}); return found;};
const near = (a, b, tolerance, what) => assert.ok(Math.abs(a - b) <= tolerance, `${what}: ${a} against ${b}`);
const inPlug = object => {let found = false; object.traverseAncestors(a => {found ||= a.name === 'USB Micro-B plug';}); return found;};
// Every vertex of the meshes `keep` picks, in the stand's own frame.
function points(view, keep = () => true) {
  view.root.updateMatrixWorld(true);
  const inverse = view.root.matrixWorld.clone().invert(), out = [];
  for (const o of meshes(view.root)) {
    if (!keep(o)) continue;
    const p = o.geometry.attributes.position, m = inverse.clone().multiply(o.matrixWorld);
    for (let i = 0; i < p.count; i++) out.push(new T.Vector3().fromBufferAttribute(p, i).applyMatrix4(m));
  }
  return out;
}

test('the nine lights keep their order and their places round the light pipe', () => {
  assert.deepEqual(STAND_LEDS.map(led => led.name),
    ['back', 'back-right', 'right', 'front-right', 'logo', 'front', 'front-left', 'left', 'back-left']);
  // Distance round the light pipe from the back middle, clockwise seen from
  // above; the right one sits over the side USB port, the fifth is the logo.
  const s = [0, 56.996, 134.791, 170.987, null, 227.982, 284.978, 341.973, 398.969];
  STAND_LEDS.forEach((led, i) => s[i] === null ? assert.equal(led.s, null) : near(led.s, s[i], .01, led.name));
  near(PERIMETER, 455.965, .01, 'the pipe round');
});

test('it stands where the sample build puts it, at the listing\'s size', () => {
  assert.deepEqual({...STAND_POSE, position: [...STAND_POSE.position]}, {position: [510, 0, 80], rotationY: 0});
  assert.deepEqual({...STAND_DIMENSIONS}, {width: 120, depth: 120, height: 250});
  const view = createCaseStand(T);
  assert.deepEqual(view.root.position.toArray(), [510, 0, 80]);
  assert.equal(view.root.rotation.y, 0);
  // The stand itself: not the light it throws on the desk, not the cable's plug.
  const box = new T.Box3().setFromPoints(points(view, o => !o.name.includes('Light on the desk') && !inPlug(o)));
  near(box.min.y, 0, 1e-6, 'on the desk'); near(box.max.y, 250, .01, 'its height');
  near(box.min.x, -60, .05, 'left'); near(box.max.x, 60.05, .05, 'right, the side ports');
  near(box.max.z, 60.3, .05, 'front, the foot plate\'s end'); near(box.min.z, -60.3, .05, 'back, the post');
});

test('the arm\'s tip is rounded in plan; the post\'s back corners are square', () => {
  const view = createCaseStand(T), alu = points(view, o => o.name === 'ST100 · Dark anodised aluminium').filter(p => p.y > 241);
  const reach = x => Math.max(...alu.filter(p => Math.abs(Math.abs(p.x) - x) < .03).map(p => p.z));
  near(reach(17), 20, .01, 'the end, square across between the corners');
  near(reach(20), 17, .05, 'a front corner, 3 mm round');
  near(reach(17 + 3 * Math.sin(Math.PI / 4)), 17 + 3 * Math.cos(Math.PI / 4), .05, 'half way round the corner');
  assert.ok(alu.every(p => Math.abs(p.x) <= 17 || p.z <= 17 + Math.sqrt(Math.max(0, 9 - (Math.abs(p.x) - 17) ** 2)) + 1e-3), 'nothing outside the round');
  // Where the J's 0.5 mm rounded edges end, the post's back is full width.
  const back = x => Math.min(...alu.filter(p => Math.abs(Math.abs(p.x) - x) < .03).map(p => p.z));
  near(back(19.5), -60.3, .01, 'the post\'s back at its side');
});

test('sound geometry in a small budget', () => {
  // What it makes, counted (build_work.mjs): about 0.38 million numbers. And how
  // long it takes: this thread's processor time, the best of three builds, within its 80 ms.
  const {value: view, work} = counted(T, () => createCaseStand(T));
  assert.ok(work <= 2_000_000, `${work} numbers made`);
  const ms = cpuMs(() => createCaseStand(T));
  assert.ok(ms < 80, `built in ${ms.toFixed(1)} ms of processor time`);
  const parts = meshes(view.root);
  assert.ok(parts.length <= 16, `${parts.length} draws`);
  const triangles = parts.reduce((n, o) => n + (o.geometry.index ? o.geometry.index.count : o.geometry.attributes.position.count) / 3, 0);
  assert.ok(triangles < 10000, `${triangles} triangles`);
  for (const o of parts) for (const name of ['position', 'normal']) {
    const a = o.geometry.attributes[name];
    if (a) assert.ok(a.array.every(Number.isFinite), `${o.name} ${name}`);
  }
});

test('its lights: nine colours by id light it; anything else leaves it dark', () => {
  const view = createCaseStand(T), nine = STAND_LEDS.map((_, i) => [30 * i, 255 - 25 * i, 128]);
  assert.equal(paintCaseStand(T, view, {status: 'ok', colors: nine}), true);
  assert.equal(view.live, true);
  assert.ok(view.light.data.some((v, i) => i % 4 !== 3 && v > 0), 'the pipe lit');
  assert.ok(view.logo.emissive.r + view.logo.emissive.g + view.logo.emissive.b > 0, 'the logo lit');
  for (const source of [{status: 'ok', colors: nine.slice(1)}, {status: 'stale', colors: nine}, {status: 'ok', colors: [...nine.slice(1), [256, 0, 0]]}, null]) {
    assert.equal(paintCaseStand(T, view, source), false);
    assert.ok(view.light.data.every((v, i) => v === (i % 4 === 3 ? 255 : 0)), 'the pipe dark');
    assert.deepEqual(view.logo.emissive.toArray(), [0, 0, 0]);
  }
});

test('its cable is rebuilt only when its socket changes', () => {
  const view = createCaseStand(T);
  setStandCable(T, view, null);
  const floor = view.cable.children.slice();
  assert.equal(floor.length, 1);
  setStandCable(T, view, null);
  assert.deepEqual(view.cable.children, floor);
  const socket = {position: [430, 60, 120], outward: [1, 0, 0]};
  setStandCable(T, view, socket);
  assert.equal(view.cable.children.length, 2, 'the plug in the socket and the cord');
  const plugged = view.cable.children.slice();
  setStandCable(T, view, {position: [...socket.position], outward: [...socket.outward]});
  assert.deepEqual(view.cable.children, plugged);
});
