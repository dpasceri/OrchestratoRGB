// The floor's mirror never draws the key light's shadow (case-look.js,
// createFloorMirror's draw): its camera sees layer 0 alone, and three.js draws a
// waiting shadow with only the parts the first picture's camera sees. A made-up
// renderer stands in for three.js's; no browser or GPU.
import test from 'node:test';
import assert from 'node:assert/strict';

const assets = new URL('../ledlab/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {createFloorMirror} = await import(new URL('case-look.js', assets));

// What three.js does with a waiting shadow: the first render that comes draws it
// from its own camera and stops the wait.
function renderer(waiting) {
  const drawnFrom = [], seen = [];
  return {
    drawnFrom, seen, shadowMap: {needsUpdate: waiting},
    setRenderTarget() {},
    render(scene, camera) {
      seen.push(this.shadowMap.needsUpdate);
      if (this.shadowMap.needsUpdate) {drawnFrom.push(camera); this.shadowMap.needsUpdate = false;}
    },
  };
}

test("a shadow that waits is drawn by the view's own picture, never the mirror's", () => {
  const mirror = createFloorMirror(T, {type: T.UnsignedByteType}), view = new T.PerspectiveCamera(), scene = new T.Scene();
  const gl = renderer(true);
  mirror.draw(gl, scene);
  assert.deepEqual(gl.seen, [false, false], 'the mirror\'s two pictures see no wait');
  assert.equal(gl.shadowMap.needsUpdate, true, 'the wait is kept');
  gl.render(scene, view);
  assert.deepEqual(gl.drawnFrom, [view], 'drawn from the view\'s camera, which sees every layer');
});

test('with nothing waiting the mirror leaves the shadow alone, and a wait asked for while it draws is kept', () => {
  const mirror = createFloorMirror(T, {type: T.UnsignedByteType}), scene = new T.Scene();
  const gl = renderer(false);
  mirror.draw(gl, scene);
  assert.equal(gl.shadowMap.needsUpdate, false);
  assert.deepEqual(gl.drawnFrom, []);
  const asking = renderer(false), render = asking.render.bind(asking);
  asking.render = (...args) => {render(...args); asking.shadowMap.needsUpdate = true;};
  mirror.draw(asking, scene);
  assert.equal(asking.shadowMap.needsUpdate, true);
});

test('the wait comes back even when the mirror\'s picture throws', () => {
  const mirror = createFloorMirror(T, {type: T.UnsignedByteType}), gl = renderer(true);
  gl.render = () => {throw new Error('lost context');};
  assert.throws(() => mirror.draw(gl, new T.Scene()), /lost context/);
  assert.equal(gl.shadowMap.needsUpdate, true);
});
