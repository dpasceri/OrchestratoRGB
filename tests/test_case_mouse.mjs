// The NIGHTSWORD RGB, built headless with the bundled three.js. These pin its
// size against the renders it was traced from, that it stands on its feet,
// that every button Corsair's guide names is drawn, that each of its four
// lights shows where the real one does (the order and the parts seen by eye
// on a real mouse), how a frame paints them, its budget,
// and that it touches no page. No browser, network or household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';

const assets = new URL('../ledlab/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {createCaseMouse, paintCaseMouse, MOUSE_POSE} = await import(new URL('case-mouse.js', assets));

const meshes = root => {const found = []; root.traverse(o => {if (o.isMesh) found.push(o);}); return found;};
const near = (a, b, tolerance, what) => assert.ok(Math.abs(a - b) <= tolerance, `${what}: ${a} against ${b}`);
// The mouse in its own axes (+X its nose, +Y up, +Z its right), unturned at the origin.
function alone() {
  const view = createCaseMouse(T);
  view.root.position.set(0, 0, 0); view.root.rotation.set(0, 0, 0); view.root.updateMatrixWorld(true);
  return view;
}
const boxOf = (objects) => {const box = new T.Box3(); for (const o of objects) box.expandByObject(o); return box;};

test('it is the size of the renders it is traced from, and stands on its glide pads', () => {
  const view = alone(), body = meshes(view.root).filter(o => !/Cable (strain relief|ring)/.test(o.name)), box = boxOf(body);
  near(box.max.x - box.min.x, 129, .2, 'length');
  near(box.max.y, 43.8, .1, 'height');
  // The top render at 129 mm long: 50.1 mm out to the thumb rest's edge, 33.9 to the right side.
  near(box.min.z, -50.1, .5, 'the thumb rest'); near(box.max.z, 33.9, .3, 'the right side');
  near(box.min.y, 0, 1e-6, 'its feet on the pad');
  const pads = meshes(view.root).filter(o => /glide pad/i.test(o.name));
  assert.equal(pads.length, 5, 'two at the front, two at the back, one under the thumb rest');
  for (const pad of pads) near(new T.Box3().setFromObject(pad).min.y, 0, 1e-6, pad.name);
  assert.deepEqual(MOUSE_POSE.rotationY, 155);
});

test('every button the quick start guide names is drawn, where the guide puts it', () => {
  const view = alone(), find = name => meshes(view.root).filter(o => o.name === name);
  const at = name => boxOf(find(name)).getCenter(new T.Vector3());
  for (const name of ['Left button', 'Right button', 'Scroll wheel', 'Profile up button', 'Profile down button', 'DPI up button', 'DPI down button',
    'Forward button', 'Back button', 'Sniper button']) assert.ok(find(name).length, name);
  assert.ok(at('Left button').z < 0 && at('Right button').z > 0);
  // The profile buttons behind the wheel, in the channel; the DPI buttons on the left button's ridge.
  for (const name of ['Profile up button', 'Profile down button']) assert.ok(Math.abs(at(name).z) < 1 && at(name).x < at('Scroll wheel').x, name);
  assert.ok(at('Profile up button').x > at('Profile down button').x);
  for (const name of ['DPI up button', 'DPI down button']) assert.ok(at(name).z < -24, name);
  assert.ok(at('DPI up button').x > at('DPI down button').x);
  // On the left side: forward in front of back, the sniper button under forward.
  for (const name of ['Forward button', 'Back button', 'Sniper button']) assert.ok(at(name).z < -28, name);
  assert.ok(at('Forward button').x > at('Back button').x && at('Sniper button').y < at('Forward button').y - 10);
  assert.equal(find('DPI indicator').length, 3, 'three lights in a row');
});

test('the four lights are the front windows, the wheel, the palm logo and the rear, where the real ones are', () => {
  const view = alone();
  assert.equal(view.leds.length, 4);
  const named = material => meshes(view.root).filter(o => o.material === material);
  const [front, wheel, logo, rear] = view.leds.map(named);
  assert.deepEqual(front.map(o => o.name).sort(), ['Front left LED slot', 'Front left LED window', 'Front right LED window']);
  assert.deepEqual(wheel.map(o => o.name), ['Scroll wheel LED', 'Scroll wheel LED']);
  assert.deepEqual(logo.map(o => o.name), ['Palm logo LED']);
  assert.deepEqual(rear.map(o => o.name).sort(), ['Rear LED bar', 'Rear left LED window', 'Rear right LED window']);
  const middle = o => new T.Box3().setFromObject(o).getCenter(new T.Vector3());
  // Low on the sides behind the nose, the wheel's slot, the palm, low round the tail.
  for (const o of front) {const p = middle(o); assert.ok(p.x > 34 && p.y < 16, o.name); assert.equal(Math.sign(p.z), o.name.includes('right') ? 1 : -1, o.name);}
  for (const o of wheel) {const p = middle(o); assert.ok(p.x > 30 && p.x < 45 && Math.abs(p.z) < 7, o.name);}
  const sails = middle(logo[0]); assert.ok(sails.x < -35 && sails.y > 28 && Math.abs(sails.z) < 4, 'the sails on the palm');
  for (const o of rear) {const p = middle(o); assert.ok(p.x < -30 && p.y < 10, o.name);}
  assert.ok(middle(rear.find(o => o.name === 'Rear LED bar')).x < -58, 'the bar round the tail');
});

test('a frame of four colours lights the four parts; any other frame leaves them dark', () => {
  const view = alone(), colors = [[255, 0, 0], [0, 255, 0], [0, 0, 255], [255, 255, 255]];
  assert.equal(paintCaseMouse(T, view, {status: 'ok', colors}), true);
  view.leds.forEach((material, i) => assert.deepEqual(material.color.getHex(T.SRGBColorSpace), new T.Color().setRGB(...colors[i].map(c => c / 255), T.SRGBColorSpace).getHex(T.SRGBColorSpace)));
  for (const broken of [null, {status: 'ok', colors: colors.slice(1)}, {status: 'unavailable', colors}, {status: 'ok', colors: [[256, 0, 0], ...colors.slice(1)]}]) {
    assert.equal(paintCaseMouse(T, view, broken), false);
    assert.ok(view.leds.every(m => m.color.getHex() === 0));
  }
});

test('it stays a light model: its triangles and parts fit a phone', () => {
  const view = alone(), all = meshes(view.root);
  const triangles = all.reduce((n, o) => n + (o.geometry.index ? o.geometry.index.count : o.geometry.attributes.position.count) / 3, 0);
  assert.ok(triangles < 60000, `${triangles} triangles`);
  assert.ok(all.length < 80, `${all.length} meshes`);
});

test('pure geometry: it touches no page, network, storage or input', () => {
  const text = readFileSync(new URL('case-mouse.js', assets), 'utf8');
  for (const word of [/\bdocument\b/, /\bwindow\./, /\bnavigator\b/, /fetch\(/, /localStorage/, /sessionStorage/, /indexedDB/, /addEventListener/, /XMLHttpRequest/, /WebSocket/, /EventSource/])
    assert.ok(!word.test(text), String(word));
});
