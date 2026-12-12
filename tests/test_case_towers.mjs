// The LT100 starter kit, headless. Each piece keeps its own place on the wire.
import assert from 'node:assert/strict';
import test from 'node:test';
import * as T from '../orchestratorgb/page/vendor/three/three.module.min.js';
import {createTower, towerStatus} from '../orchestratorgb/page/case-towers.js';
import {lightPlaces, paintLights} from '../orchestratorgb/page/case-lights.js';

test('one controller, two separate feet, a single band then 26 lights going up each reversible post', () => {
  const a = createTower(T, 0, 'front'), b = createTower(T, 1, 'rear'), id = 'light-towers';
  assert.ok(a.root.getObjectByName('LT100 · Profile button'));
  assert.ok(!b.root.getObjectByName('LT100 · Profile button'));
  for (const view of [a, b]) {
    view.root.position.set(0, 0, 0); view.root.rotation.y = 0;
    assert.equal(new T.Box3().setFromObject(view.root, true).max.y, 422);
  }
  const places = (towers, count = 54) => lightPlaces(T, {towers}, {devices: [{id, led_count: count}]})[id];
  const map = places([a, b]);
  assert.equal(map.length, 54);
  assert.deepEqual(map[0], map[27]);
  assert.ok(map[0].length > 4);
  for (let i = 1; i <= 26; i++) {
    const [[x, y, z]] = map[i];
    assert.ok(z > 0 && y > map[i - 1][0][1]);
    assert.deepEqual(map[27 + i], [[x, y, -z]]);
  }
  assert.equal(places([a, b], 53), undefined);
  assert.deepEqual(places([null, b]).slice(27), map.slice(27));
  const colors = Array.from({length: 54}, () => [0, 0, 0]);
  colors[0] = [255, 0, 0]; colors[1] = [0, 255, 0]; colors[26] = [0, 0, 255];
  colors[27] = [0, 255, 0]; colors[28] = [255, 0, 0];
  const draw = (frame, towers = [a, b]) => paintLights(T, {fanViews: new Map(), towers}, new Map([[id, frame]]));
  for (const bad of [null, {status: 'stale', colors}, {status: 'ok', colors: colors.slice(1)},
    {status: 'ok', colors: [...colors.slice(1), [0, 256, 0]]}]) {
    draw({status: 'ok', colors});
    assert.ok(a.band.emissive.r > 0 && b.band.emissive.g > 0);
    assert.ok(a.data[1] > 0 && a.data[25 * 4 + 2] > 0 && b.data[0] > 0);
    draw(bad);
    for (const v of [a, b]) {
      assert.equal(v.band.emissive.getHex(), 0);
      assert.equal(v.pool.color.getHex(), 0);
      assert.ok(v.data.every((n, i) => n === (i % 4 === 3 ? 255 : 0)));
    }
  }
  draw({status: 'ok', colors}, [null, b]);
  assert.ok(b.band.emissive.g > 0 && b.data[0] > 0);
  assert.equal(towerStatus({devices: [{vendor: '1b1c', product: '0c23'}]}).state, 'connected');
  assert.equal(towerStatus({devices: []}).state, 'missing');
});
