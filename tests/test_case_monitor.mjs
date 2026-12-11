// The LG 39GX950B, built headless with the bundled three.js: its size is LG's, at the
// middle of the stand's travel. No browser, network or household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import { counted, cpuMs } from './build_work.mjs';

const assets = new URL('../orchestratorgb/page/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {createCaseMonitor, setMonitorCable, monitorStatus, dpPlug, onMonitorFoot,
  MONITOR_DIMENSIONS, MONITOR_SCREEN, MONITOR_POSE, MONITOR_INFO, MONITOR_STAND, MONITOR_MARKS} = await import(new URL('case-monitor.js', assets));
const {PAD_DIMENSIONS, PAD_POSE, caseToPad, onPad} = await import(new URL('case-mousepad.js', assets));
const {CASE_DIMENSIONS} = await import(new URL('case-model.js', assets));

const stats = root => {
  let draws = 0, triangles = 0;
  root.traverse(o => {if (o.isMesh) {draws++; triangles += (o.geometry.index ? o.geometry.index.count : o.geometry.attributes.position.count) / 3;}});
  return {draws, triangles};
};
// The model's bounds in its own frame (root's local frame).
const localBox = view => {
  view.root.updateMatrixWorld(true);
  const inverse = view.root.matrixWorld.clone().invert(), box = new T.Box3(), v = new T.Vector3();
  view.root.traverse(o => {
    if (!o.isMesh) return;
    const p = o.geometry.attributes.position, m = inverse.clone().multiply(o.matrixWorld);
    for (let i = 0; i < p.count; i++) box.expandByPoint(v.fromBufferAttribute(p, i).applyMatrix4(m));
  });
  return box;
};
const near = (a, b, tolerance, what) => assert.ok(Math.abs(a - b) <= tolerance, `${what}: ${a} against ${b}`);

test("its size is LG's, at the middle of the stand's travel", () => {
  const view = createCaseMonitor(T), box = localBox(view), size = box.getSize(new T.Vector3());
  // LG: 921.4 mm wide; 605.4 mm high with the stand up, 495.4 down (110 mm of travel, the manual).
  assert.equal(MONITOR_DIMENSIONS.width, 921.4);
  assert.equal(MONITOR_DIMENSIONS.height, (605.4 + 495.4) / 2);
  near(size.x, MONITOR_DIMENSIONS.width, 1, 'width');
  near(size.y, MONITOR_DIMENSIONS.height, 1, 'height');
  near(box.min.y, 0, .01, 'the foot on the surface');
  // LG lists 322.8 mm with the stand, but its own side, top and front views
  // all show the foot 248 mm deep with the screen's ends over its front edge;
  // the drawing follows them (case-monitor.js says why).
  assert.equal(MONITOR_DIMENSIONS.depth, 322.8);
  near(size.z, MONITOR_DIMENSIONS.drawnDepth, 1, 'depth as drawn');
  near(MONITOR_STAND.foot.front - MONITOR_STAND.foot.back, 248, .01, 'the foot');
  // x = 0 is the middle.
  near(box.min.x + box.max.x, 0, .5, 'centred');
  assert.equal(view.root.name, MONITOR_INFO.model);
  assert.deepEqual(view.root.userData.dimensions, MONITOR_DIMENSIONS);
  assert.equal(view.root.userData.units, 'mm');
});

// The first thing a ray from `from` toward `to` (the monitor's own mm) meets, and where.
const firstHit = (view, from, to) => {
  view.root.updateMatrixWorld(true);
  const a = view.root.localToWorld(new T.Vector3(...from)), b = view.root.localToWorld(new T.Vector3(...to));
  const hit = new T.Raycaster(a, b.clone().sub(a).normalize()).intersectObject(view.root, true)[0];
  return hit && {name: hit.object.name, at: view.root.worldToLocal(hit.point.clone())};
};
// The model's vertices in its own frame, mesh by mesh name.
const vertices = (view, name) => {
  const mesh = view.root.children.find(o => o.name === name), p = mesh.geometry.attributes.position;
  return Array.from({length: p.count}, (_, i) => new T.Vector3().fromBufferAttribute(p, i));
};
const BOTTOM = MONITOR_DIMENSIONS.height - 405, zFront = x => 1500 - Math.sqrt(1500 * 1500 - x * x), face = x => zFront(x) - 46.17;

// Every point along a cable's path, in case mm.
const pathPoints = view => {
  const tube = view.cable.children.find(o => o.name === 'Cable');
  return {tube, points: tube.geometry.parameters.path.getSpacedPoints(800), radius: tube.geometry.parameters.radius};
};
const EXAMPLE = Object.freeze({position: [-274.6, 171.5, -30], outward: [-1, 0, 0], name: 'the example socket'});
