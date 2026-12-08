// A slave's cooler lit in the picture (case-second-lights.js), built headless with
// the bundled three.js on the cooler as it stands in the case (case-second-cooler.js).
// These pin that a light's colour lands on the drawn part where the map says the light
// is: read back from the strip, found on the mesh's own surface, and compared with the
// way the map's entry points. No browser, network or household data.
import test from 'node:test';
import assert from 'node:assert/strict';

const assets = new URL('../ledlab/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {createCoolerPainters, createCardPainters, lightDirections, fillCoolerStrip, COOLER_GROUPS, COOLER_TEXELS, COOLER_GLOW, CARD_GLOW, CARD_CATCH} = await import(new URL('case-second-lights.js', assets));
const {createSecondCard} = await import(new URL('case-second-card.js', assets));
const {createSecondCooler} = await import(new URL('case-second-cooler.js', assets));

const cooler = createSecondCooler(T);
const cap = more => ({name: '34CD-14', kind: 'cap', lights: 24, up: [0, 1, 0], lit: [0, 0, 1], rings: [[0, 1]], ...more});
const head = more => ({name: '34CD-13', kind: 'titan', lights: 20, up: [0, 1, 0], lit: [0, 0, 1], rings: [[0, 1]], ...more});
const only = (count, at, colour = [255, 0, 0]) => Array.from({length: count}, (_, i) => i === at ? colour : [0, 0, 0]);
const meshOf = group => cooler.pump.lights.find(light => light.group === group).mesh;

// Where on the lit mesh the strip is brightest, as a way out from the mesh's middle in the case's frame,
// flat against the lit face (a lit part is a band with some height along the head's own axis).
function brightestWay(mesh) {
  const data = mesh.material.emissiveMap.image.data;
  let best = 0;
  for (let x = 0; x < COOLER_TEXELS; x++) if (data[4 * x] + data[4 * x + 1] + data[4 * x + 2] > data[4 * best] + data[4 * best + 1] + data[4 * best + 2]) best = x;
  const u = (best + .5) / COOLER_TEXELS, uv = mesh.geometry.attributes.uv, position = mesh.geometry.attributes.position;
  cooler.root.updateWorldMatrix(true, true);
  const toCase = new T.Matrix4().copy(cooler.root.matrixWorld).invert().multiply(mesh.matrixWorld);
  const middle = new T.Box3().setFromBufferAttribute(position).getCenter(new T.Vector3()).applyMatrix4(toCase);
  let nearest = 0, gap = Infinity;
  for (let i = 0; i < uv.count; i++) {
    const apart = Math.abs(uv.getX(i) - u), d = Math.min(apart, 1 - apart);
    if (d < gap) {gap = d; nearest = i;}
  }
  return new T.Vector3().fromBufferAttribute(position, nearest).applyMatrix4(toCase).sub(middle).setZ(0).normalize().toArray();
}
const near = (got, want, what) => assert.ok(got.reduce((sum, n, i) => sum + n * want[i], 0) > Math.cos(12 * Math.PI / 180), `${what}: ${got.map(n => n.toFixed(2))} against ${want}`);

test('the cooler stands, and each of its two groups of lights has a painter', () => {
  assert.deepEqual(cooler.faults, []);
  assert.deepEqual({...COOLER_GROUPS}, {titan: 'cooler', cap: 'cap'});
  const painters = createCoolerPainters(T, cooler.pump, cooler.root);
  assert.deepEqual(Object.keys(painters).sort(), ['cap', 'titan']);
  for (const group of ['cooler', 'cap']) {
    const mesh = meshOf(group);
    assert.ok(mesh.geometry.attributes.uv, `${group}: its mesh has a u to paint along`);
    assert.equal(mesh.material.emissiveMap.image.width, COOLER_TEXELS);
    assert.equal(mesh.material.emissiveIntensity, COOLER_GLOW);
    assert.ok([...mesh.material.emissiveMap.image.data].every((n, i) => i % 4 === 3 ? n === 255 : n === 0), `${group}: dark until painted`);
  }
  // The cap's frosted top is nobody's: it stays as it was drawn.
  assert.equal(cooler.pump.lights.find(light => light.group === null).mesh.material.emissiveMap ?? null, null);
  // A cooler that could not be drawn gives no painters, and nothing throws.
  assert.deepEqual(createCoolerPainters(T, null, cooler.root), {});
  assert.deepEqual(createCoolerPainters(T, {lights: 'none'}, cooler.root), {});
});

test('a light lands where the map says it is: up at 0 degrees, clockwise seen through the glass', () => {
  const painters = createCoolerPainters(T, cooler.pump, cooler.root);
  for (const [kind, group, device, count] of [['cap', 'cap', cap, 24], ['titan', 'cooler', head, 20]]) {
    const mesh = meshOf(group);
    assert.equal(painters[kind](device(), only(count, 0)), true);
    near(brightestWay(mesh), [0, 1, 0], `${kind}: the first light at 0 degrees is at the top`);
    painters[kind](device({rings: [[90, 1]]}), only(count, 0));
    near(brightestWay(mesh), [1, 0, 0], `${kind}: at 90 degrees it is to the right, seen through the glass (the case's front)`);
    painters[kind](device(), only(count, count / 4));
    near(brightestWay(mesh), [1, 0, 0], `${kind}: a quarter of the way round a ring that runs clockwise`);
    painters[kind](device({rings: [[0, -1]]}), only(count, count / 4));
    near(brightestWay(mesh), [-1, 0, 0], `${kind}: and the other way on one that runs anticlockwise`);
    painters[kind](device({rings: [[180, 1]]}), only(count, 0));
    near(brightestWay(mesh), [0, -1, 0], `${kind}: at 180 degrees it is at the bottom`);
  }
});

test('the colours are the lights\' own, dark is dark, and nothing is painted twice', () => {
  const painters = createCoolerPainters(T, cooler.pump, cooler.root), data = meshOf('cap').material.emissiveMap.image.data;
  const blue = Array.from({length: 24}, () => [0, 0, 255]);
  assert.equal(painters.cap(cap(), blue), true);
  assert.ok([...data].every((n, i) => i % 4 === 2 ? n === 255 : i % 4 === 3 ? n === 255 : n === 0), 'every light blue: blue all the way round');
  assert.equal(painters.cap(cap(), blue), false);                                 // the same again: nothing to do
  assert.equal(painters.cap(cap(), null), true);
  assert.ok([...data].every((n, i) => i % 4 === 3 || n === 0), 'dark');
  assert.equal(painters.cap(cap(), null), false);
  for (const not of [[cap(), blue.slice(1)], [cap({lights: 20}), blue], [cap({rings: [[0, 2]]}), blue], [cap({up: [0, 1]}), blue], [cap({rings: [[0, 1], [0, 1]]}), blue]]) {
    painters.cap(cap(), blue);
    assert.equal(painters.cap(...not), true);                                      // a count or an entry that does not fit: dark, never a guess
    assert.ok([...data].every((n, i) => i % 4 === 3 || n === 0));
  }
});

test('the two plain parts: where each light points, and a strip that adds up and never runs over', () => {
  const ways = lightDirections(cap({rings: [[90, 1]]}));
  assert.equal(ways.length, 24);
  assert.ok(Math.abs(ways[0][0] - 1) < 1e-9 && Math.abs(ways[0][1]) < 1e-9, 'the first light at 90 degrees points to the right');
  assert.ok(Math.abs(ways[6][1] + 1) < 1e-9, 'a quarter on, clockwise, it points down');
  assert.equal(lightDirections({lights: 0, up: [0, 1, 0], lit: [0, 0, 1], rings: [[0, 1]]}), null);
  assert.equal(lightDirections(null), null);
  const data = new Uint8Array(4 * 64), places = Array.from({length: 24}, (_, i) => i / 24);
  fillCoolerStrip(data, places.map((_, i) => i === 12 || i === 13 ? [255, 255, 255] : [0, 0, 0]), places);       // two neighbours lit
  assert.equal(Math.max(...data), 255);                                             // where they overlap it adds up, and stops at full
  assert.ok(data[4 * 33] > 200, 'bright between the two');
  assert.ok(data[0] < 5, 'and nothing on the far side of the ring');
  // A colour that adds up past full keeps its hue: a ring all gold is drawn gold, not lime.
  fillCoolerStrip(data, places.map(() => [255, 180, 36]), places);
  const [r, g, b] = [data[4 * 20], data[4 * 20 + 1], data[4 * 20 + 2]];
  assert.equal(r, 255);
  assert.ok(Math.abs(g / r - 180 / 255) < .02 && Math.abs(b / r - 36 / 255) < .02, `gold stays gold: ${[r, g, b]}`);
});

test('the graphics card\'s five lit parts each take their own colour, and the clear fin catches the top logo\'s', () => {
  const card = createSecondCard(T), painters = createCardPainters(T, card);
  assert.deepEqual(Object.keys(painters), ['aorus']);
  assert.deepEqual(card.lights.map(light => light.part), [1, 2, 3, 4, 5]);
  const device = {name: '7550-1', kind: 'aorus', lights: 5}, colours = [[255, 0, 0], [0, 255, 0], [0, 0, 255], [255, 255, 0], [0, 255, 255]];
  const shown = () => card.lights.map(light => [light.mesh.material.emissive.clone().convertLinearToSRGB().toArray().map(n => Math.round(n * 255)), light.mesh.material.emissiveIntensity]);
  assert.equal(painters.aorus(device, colours), true);
  assert.deepEqual(shown(), colours.map(colour => [colour, CARD_GLOW]));
  const fin = card.lights[3].catches[0].mesh;
  assert.deepEqual([fin.material.emissive.clone().convertLinearToSRGB().toArray().map(n => Math.round(n * 255)), fin.material.emissiveIntensity], [[255, 255, 0], CARD_GLOW * CARD_CATCH]);
  assert.equal(painters.aorus(device, colours), false);                           // the same again: nothing to do
  assert.equal(painters.aorus(device, null), true);                               // dark
  assert.ok(shown().every(([colour]) => colour.every(n => n === 0)));
  for (const not of [colours.slice(1), [...colours, [1, 2, 3]], colours.map(() => [1, 2]), 'red']) {
    painters.aorus(device, colours);
    assert.equal(painters.aorus(device, not), true);                              // a count or a colour that does not fit: dark, never a guess
    assert.ok(shown().every(([colour]) => colour.every(n => n === 0)));
  }
  // A card that could not be drawn gives no painter, and nothing throws.
  assert.deepEqual(createCardPainters(T, null), {});
  assert.deepEqual(createCardPainters(T, {lights: [{part: 1}]}), {});
});
