// The TITAN 360 cooler's head, built headless with the bundled three.js: its size against
// Corsair's published figures, with the plain cap and with the screen cap.
import test from 'node:test';
import assert from 'node:assert/strict';
import { counted } from './build_work.mjs';
import { readFileSync } from 'node:fs';

const assets = new URL('../orchestratorgb/page/', import.meta.url);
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
