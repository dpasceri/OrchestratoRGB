// The 7000D AIRFLOW's glass side, as traced from Corsair's glass-side render
// (_11) and its glass panel's render (CC-8900547): where the pane, its border,
// its channels and its catch sit, the pane clear, the slit
// at the front closed, the panel still one named part a view can take off, and
// nothing broken.
import test from 'node:test';
import assert from 'node:assert/strict';

const assets = new URL('../ledlab/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {createCase7000D, CASE_7000D_BODY} = await import(new URL('case-7000d.js', assets));

const model = createCase7000D(T);
model.root.updateMatrixWorld(true);
const panel = model.panels.glass;
const ray = new T.Raycaster();
// What a straight look from the glass side at (x, y) hits first, and where.
function look(x, y, objects = [model.root]) {
  ray.set(new T.Vector3(x, y, 400), new T.Vector3(0, 0, -1));
  const hits = ray.intersectObjects(objects, true).filter(h => {let o = h.object; while (o) {if (!o.visible) return false; o = o.parent;} return true;});
  return hits[0] ?? null;
}
const inPanel = object => {let o = object; while (o) {if (o === panel) return true; o = o.parent;} return false;};

test('the pane is its own named part: taken off with the panel, its material handed back, and clear', () => {
  assert.equal(panel.name, 'Tempered glass side panel');
  const panes = [];
  panel.traverse(o => {if (o.isMesh && o.material === model.glass) panes.push(o);});
  assert.equal(panes.length, 1);
  assert.equal(panes[0].name, 'Tempered glass side panel · Clear tempered glass');
  // Clear glass 4 mm thick: about nine tenths of the light through straight
  // on, after the near face's reflection (F0 0.04), and every colour alike.
  const through = (1 - model.glass.opacity) * (1 - .04);
  assert.ok(through > .88 && through < .92, `light through straight on: ${through}`);
  const {r, g, b} = model.glass.color;
  assert.ok(r === g && g === b && r < .01, `the pane's own colour, a dark neutral grey: ${r} ${g} ${b}`);
  // Still glass: the reflection that grows at a glancing angle adds light on top of the inside.
  assert.equal(model.glass.premultipliedAlpha, true);
  assert.ok(model.glass.roughness <= .05 && model.glass.metalness === 0, 'polished, not metal');
  const shader = {fragmentShader: '#include <opaque_fragment>\n#include <premultiplied_alpha_fragment>'};
  model.glass.onBeforeCompile(shader);
  assert.ok(shader.fragmentShader.includes('float glassF = .04 + .96 * pow( 1. - saturate( dot( normal, geometryViewDir ) ), 5. );'), 'Fresnel');
  assert.ok(!shader.fragmentShader.includes('#include'), shader.fragmentShader);
  let draws = 0; panel.traverse(o => {if (o.isMesh) draws++;});
  assert.equal(draws, 2, 'the glass and its steel and border: two draws');
});

test('the pane\'s outline and its 20 mm border sit where the render puts them', () => {
  const box = new T.Box3();
  panel.traverse(o => {if (o.isMesh && o.material === model.glass) box.expandByObject(o);});
  const near = (a, b, what) => assert.ok(Math.abs(a - b) < .05, `${what}: ${a} against ${b}`);
  near(box.min.x, -266, 'rear edge'); near(box.max.x, 243.25, 'front edge');
  near(box.min.y, 19.75, 'bottom edge'); near(box.max.y, 599.5, 'top edge');
  near(box.max.z, 123.6, 'outer face'); near(box.min.z, 119.6, 'inner face: 4 mm of glass');
  // Behind the glass at the border: its black print; 20 mm in: the inside.
  for (const [x, y] of [[-256, 300], [233, 300], [0, 589], [0, 30]]) {
    const hits = (ray.set(new T.Vector3(x, y, 400), new T.Vector3(0, 0, -1)), ray.intersectObject(panel, true));
    assert.ok(hits.some(h => h.object.material !== model.glass), `border at ${x}, ${y}`);
  }
  for (const [x, y] of [[-245, 300], [222, 300], [0, 578.5], [0, 41]]) {
    const hits = (ray.set(new T.Vector3(x, y, 400), new T.Vector3(0, 0, -1)), ray.intersectObject(panel, true));
    assert.ok(hits.every(h => h.object.material === model.glass), `clear glass at ${x}, ${y}`);
  }
});

test('the top and bottom channels and the catch go with the panel; the front slit is closed on the case', () => {
  // The rolled channels: behind the glass at the very top and bottom, the pane's length.
  for (const [x, y] of [[-250, 599.7], [0, 599.7], [235, 599.7], [0, 20.5]]) {
    const hit = look(x, y);
    assert.ok(hit && inPanel(hit.object), `channel at ${x}, ${y}`);
  }
  // The two catch studs stand behind the front border, on the panel.
  let studs = 0;
  for (const y of [454.6, 167.2]) {
    ray.set(new T.Vector3(235.7, y, 400), new T.Vector3(0, 0, -1));
    if (ray.intersectObject(panel, true).some(h => h.point.z < 118.3)) studs++;
  }
  assert.equal(studs, 2);
  // Between the pane's front edge and the bezel pillar no light passes.
  for (const y of [30, 300, 590]) assert.ok(look(244.4, y), `front slit at ${y}`);
  // With the panel off the slit stays dark and the case behind it does not move.
  panel.visible = false;
  try {
    for (const y of [30, 300, 590]) {const hit = look(244.4, y); assert.ok(hit && !inPanel(hit.object), `recess at ${y}`);}
    // Above the frame there is then nothing of the panel's: the top's own channel lies further in.
    const above = look(0, 599.7);
    assert.ok(!(above && inPanel(above.object)), 'the channel left with the panel');
  } finally {panel.visible = true;}
  assert.deepEqual({...CASE_7000D_BODY}, {rear: -264.5, front: 275, bottom: 21.5, top: 600, half: 124});
});

test('no NaN in the glass side\'s geometry', () => {
  panel.traverse(o => {
    if (!o.isMesh) return;
    for (const name of ['position', 'normal', 'uv']) assert.ok(o.geometry.attributes[name].array.every(Number.isFinite), `${o.name} ${name}`);
  });
});
