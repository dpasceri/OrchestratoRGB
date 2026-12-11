// The quick views (case-views.js): every view shows its things whole, in the middle of the
// free part of the page and as large as they fit, on every shape of page.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const assets = new URL('../orchestratorgb/page/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {VIEWS, GROUPS, HOME_VIEW, THINGS, ALSO_COST, VIEW_AIR, ORBIT, APART, viewById, viewPose, frameView, thingCorners} = await import(new URL('case-views.js', assets));
const {createCaseModel, CASE_DIMENSIONS} = await import(new URL('case-model.js', assets));
const {CASE_MOUNTS, FAN_DEPTH} = await import(new URL('case-fans.js', assets));
const {createCaseStand} = await import(new URL('case-stand.js', assets));
const {createCaseAntenna} = await import(new URL('case-antenna.js', assets));
const {createCaseMousepad, onPad, caseToPad, padToCase, PAD_DIMENSIONS} = await import(new URL('case-mousepad.js', assets));
const {createCaseMonitor, MONITOR_STAND} = await import(new URL('case-monitor.js', assets));
const {createCaseMouse} = await import(new URL('case-mouse.js', assets));
const {createCaseKeyboard, KEYBOARD_POSE} = await import(new URL('case-keyboard.js', assets));
const {createPalmRest} = await import(new URL('case-palm-rest.js', assets));
const {createSecondPC, SECOND_PC_POSE, SECOND_PC_EYES, SECOND_PC_GLASS_MIDDLE} = await import(new URL('case-second-pc.js', assets));
// The keyboard as the page draws it: its palm rest on its front.
const keyboardWithRest = () => {const view = createCaseKeyboard(T); view.root.add(createPalmRest(T).root); return view.root;};

// The pages the viewer is used at: a desktop window, an iPad in Home
// Assistant lying and upright, a phone with its two rows of tabs, and two
// shapes beyond them. `free` is what the bars cover, as shares of the page.
const PAGES = [
  {name: 'desktop', aspect: 1600 / 900, free: {top: 54 / 900, bottom: 54 / 900}},
  {name: 'iPad', aspect: 924 / 690, free: {top: 54 / 690, bottom: 54 / 690}},
  {name: 'iPad upright', aspect: 820 / 1044, free: {top: 54 / 1044, bottom: 54 / 1044}},
  {name: 'phone', aspect: 390 / 680, free: {top: 102 / 680, bottom: 58 / 680}},
  {name: 'very wide', aspect: 2.6, free: {}},
  {name: 'very tall', aspect: .42, free: {top: .1, bottom: .06}},
];
// The camera as the page sets it: OrbitControls looks from the position at the target, +Y up.
function cameraAt(pose, aspect) {
  const camera = new T.PerspectiveCamera(30, aspect, 20, 12000);
  camera.position.fromArray(pose.position); camera.lookAt(new T.Vector3(...pose.target));
  camera.updateMatrixWorld(); camera.updateProjectionMatrix();
  return camera;
}
// The edges of a group of points on the page, as shares of it from the left and from the top.
function edges(points, camera) {
  let left = Infinity, right = -Infinity, top = Infinity, bottom = -Infinity;
  for (const p of points) {
    const v = new T.Vector3(...p).project(camera), x = (v.x + 1) / 2, y = (1 - v.y) / 2;
    left = Math.min(left, x); right = Math.max(right, x); top = Math.min(top, y); bottom = Math.max(bottom, y);
  }
  return {left, right, top, bottom};
}
const shown = view => view.show.flatMap(name => thingCorners(THINGS[name], view.room ?? 1));
const RAD = Math.PI / 180;
const unit = v => {const n = Math.hypot(...v); return v.map(x => x / n);};
const angle = (a, b) => Math.acos(Math.min(1, unit(a).reduce((sum, x, i) => sum + x * unit(b)[i], 0))) / RAD;
// The direction a view stands in on a page of this shape.
const seenFrom = (view, page) => page.aspect < 1 && view.tall ? view.tall : view.from;

test('every view shows its things whole, in the middle of the free part of the page and as large as they fit, on any page', () => {
  for (const page of PAGES) for (const view of VIEWS) {
    const pose = viewPose(view, page), camera = cameraAt(pose, page.aspect), where = `${view.id} on ${page.name}`;
    const free = {left: VIEW_AIR, right: 1 - VIEW_AIR, top: (page.free.top ?? 0) + VIEW_AIR, bottom: 1 - (page.free.bottom ?? 0) - VIEW_AIR};
    const e = edges(shown(view), camera), slack = 1e-6;
    // Nothing cut off, nothing under the bars.
    assert.ok(e.left >= free.left - slack && e.right <= free.right + slack && e.top >= free.top - slack && e.bottom <= free.bottom + slack, `${where}: ${JSON.stringify(e)}`);
    // The picture is the fit of the view's things with those of its
    // neighbours it took in: that group touches both edges along the tighter
    // side (no dead space, dead centre) and sits in the middle along the
    // other, where the two margins differ only by what perspective makes of
    // things at different depths.
    const direction = page.aspect < 1 && view.tall ? view.tall : view.from, also = view.also ?? [];
    const groups = Array.from({length: 1 << also.length}, (_, bits) => [...shown(view), ...also.filter((_, i) => bits >> i & 1).flatMap(name => thingCorners(THINGS[name]))]);
    const group = groups.find(points => frameView({direction, points, aspect: page.aspect, free: page.free}).position.every((n, i) => Math.abs(n - pose.position[i]) < 1e-6));
    assert.ok(group, `${where}: not a fit of its things`);
    const g = edges(group, camera), wide = [g.left - free.left, free.right - g.right], high = [g.top - free.top, free.bottom - g.bottom];
    assert.ok(Math.max(...wide) < 1e-6 || Math.max(...high) < 1e-6, `${where}: fills neither side ${wide} ${high}`);
    assert.ok(Math.abs(wide[0] - wide[1]) < .07 && Math.abs(high[0] - high[1]) < .07, `${where}: off centre ${wide} ${high}`);
    // The orbit turns round a point on the line of sight, among the things.
    const sight = new T.Vector3(...pose.target).sub(camera.position);
    assert.ok(Math.abs(sight.length() - pose.distance) < 1e-6 && pose.reach >= pose.distance, where);
    const centre = new T.Vector3(...pose.target).project(camera);
    assert.ok(Math.abs(centre.x) < 1e-9 && Math.abs(centre.y) < 1e-9, where);
    // Within what the page lets the camera do: not too near, not too far, never under the floor.
    assert.ok(pose.distance > ORBIT.near && pose.distance < ORBIT.far && pose.reach < 20000 && camera.position.y > 0, `${where}: ${pose.distance}`);
  }
});
