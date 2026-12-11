// A slave's cooler lit in the picture (case-second-lights.js), built headless with
// the bundled three.js on the cooler as it stands in the case (case-second-cooler.js).
// These pin that a light's colour lands on the drawn part where the map says the light
// is: read back from the strip, found on the mesh's own surface, and compared with the
// way the map's entry points. No browser, network or household data.
import test from 'node:test';
import assert from 'node:assert/strict';

const assets = new URL('../orchestratorgb/page/', import.meta.url);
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
