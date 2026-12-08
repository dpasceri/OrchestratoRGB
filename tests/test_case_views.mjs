// The quick views: the tabs of the case page and where each puts the camera.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

const assets = new URL('../ledlab/', import.meta.url);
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

test('the page has one tab for each view, in the views\' order and groups, and opens on the PC', () => {
  const page = readFileSync(new URL('case-view.html', assets), 'utf8');
  const nav = page.match(/<nav id="views"[^>]*>([\s\S]*?)<\/nav>/)[1];
  const groups = [...nav.matchAll(/<div class="panel" role="group" aria-label="([^"]+)">(.*?)<\/div>/g)];
  const tabs = group => [...group[2].matchAll(/<button type="button" data-view="([^"]+)" aria-pressed="(true|false)">([^<]+)<\/button>/g)];
  assert.deepEqual(groups.map(group => group[1]), GROUPS.map(group => group.label));
  GROUPS.forEach((group, i) => assert.deepEqual(tabs(groups[i]).map(tab => [tab[1], tab[3]]), VIEWS.filter(view => view.group === group.id).map(view => [view.id, view.label])));
  const all = groups.flatMap(tabs);
  assert.equal(all.length, VIEWS.length); assert.equal((nav.match(/<button/g) ?? []).length, VIEWS.length, 'no button without a view');
  assert.deepEqual(all.filter(tab => tab[2] === 'true').map(tab => tab[1]), [HOME_VIEW]);
  assert.equal(viewById(HOME_VIEW).label, 'PC');
  // This PC's three, the other PC's two under its case's name (7000D), and
  // the desk's four: a screen and a keyboard view, and the whole desk.
  assert.deepEqual(VIEWS.map(view => view.id), ['pc', 'front', 'back', 'second', 'second-front', 'desk', 'screen', 'keyboard', 'mouse']);
  assert.deepEqual(GROUPS.map(group => group.id), ['pc', 'second', 'desk']);
  assert.deepEqual(VIEWS.filter(view => view.group === 'second').map(view => view.label), ['Case', 'Front']);
  // No wall of buttons: no more tabs than the nine a phone shows in two rows.
  assert.ok(VIEWS.length <= 9);
  assert.equal(new Set(VIEWS.map(view => view.id)).size, VIEWS.length);
});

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

test('a wide page takes the neighbours in whole, a narrow one keeps its subject large', () => {
  const pc = viewById('pc'), gear = ['stand', 'antenna'].flatMap(name => thingCorners(THINGS[name]));
  const alone = frameView({direction: pc.from, points: shown(pc), aspect: PAGES[0].aspect, free: PAGES[0].free});
  const desktop = viewPose(pc, PAGES[0]), e = edges(gear, cameraAt(desktop, PAGES[0].aspect));
  assert.ok(e.left > VIEW_AIR - 1e-6 && e.right < 1 - VIEW_AIR + 1e-6 && e.bottom < 1 - PAGES[0].free.bottom, 'the stand and the antenna are whole beside the case on a desktop');
  assert.ok(desktop.distance <= alone.distance * ALSO_COST + 1);
  // On an iPad lying down they would cost too much, and stand whole at the
  // page's edge all the same, never cut by it.
  const iPad = edges(gear, cameraAt(viewPose(pc, PAGES[1]), PAGES[1].aspect));
  assert.ok(iPad.left > 0 && iPad.right < 1 && iPad.bottom < 1 - PAGES[1].free.bottom, `the stand and the antenna on the iPad: ${JSON.stringify(iPad)}`);
  const phone = viewPose(pc, PAGES[3]);
  assert.deepEqual(phone.position, frameView({direction: pc.tall, points: shown(pc), aspect: PAGES[3].aspect, free: PAGES[3].free}).position, 'on a phone the case alone fills the page');
  // The front view always has them: they stand in front of the case.
  assert.deepEqual(viewById('front').show, ['pc', 'stand', 'antenna']);
});

test('no two views of one PC look from nearly the same place, on any page', () => {
  // A corner view 41° off a view square to the glass and 52° off the front
  // shows what they show: such pairs fail.
  const old = {pc: [.6, .3, .74], inside: [0, .05, 1], front: [1, .05, 0]};
  assert.ok(angle(old.pc, old.inside) < APART && angle(old.pc, old.front) < APART);
  for (const group of ['pc', 'second']) {
    const views = VIEWS.filter(view => view.group === group);
    for (const page of PAGES) views.forEach((a, i) => views.slice(i + 1).forEach(b => {
      const apart = angle(seenFrom(a, page), seenFrom(b, page));
      assert.ok(apart >= APART, `${a.id} and ${b.id} on the ${page.name}: ${apart.toFixed(1)}°`);
    }));
  }
  // Each view of this PC looks at a side of it the others do not: its
  // glass and its top, its front, its back.
  const look = id => unit(viewById(id).from);
  assert.ok(look('pc')[2] > .7 && look('pc')[1] > .6 && Math.abs(look('pc')[0]) < 1e-9);
  assert.ok(look('front')[0] > .99 && look('back')[0] < -.99);
});

test('PC looks down through this PC\'s glass, high enough to see the floor fans over the low row; from higher on a tall page', () => {
  const pc = viewById('pc');
  // Square on to the glass, from above.
  for (const from of [pc.from, pc.tall]) assert.ok(Math.abs(from[0]) < 1e-9 && from[1] > 0 && from[2] > 0);
  assert.ok(pc.tall[1] / pc.tall[2] > pc.from[1] / pc.from[2], 'higher on a tall page');
  // The floor fans lie face up behind the low row of fans at the glass. From
  // the far edge of each floor fan's face, a line toward the camera clears the
  // top of the low row: past it, the fan shows through the glass.
  const floor = Object.values(CASE_MOUNTS).filter(mount => mount.kind === 'LXR120'), low = ['fan-2', 'fan-4', 'fan-6'].map(id => CASE_MOUNTS[id]);
  assert.equal(floor.length, 2);
  const lowTop = Math.max(...low.map(mount => mount.position[1] + mount.size / 2)), lowBack = Math.min(...low.map(mount => mount.position[2] - FAN_DEPTH / 2));
  for (const from of [pc.from, pc.tall]) for (const fan of floor) {
    const [, y, z] = fan.position, face = y + FAN_DEPTH / 2, far = z - fan.size / 2;
    const atLow = face + (lowBack - far) * from[1] / from[2], atGlass = face + (CASE_DIMENSIONS.width / 2 - far) * from[1] / from[2];
    assert.ok(atLow > lowTop, `the floor fan at ${fan.position} is hidden by the low row: ${atLow.toFixed(1)} under ${lowTop}`);
    assert.ok(atGlass < CASE_DIMENSIONS.height, 'and seen through the glass, not over it');
  }
});

test('the other PC\'s first tab looks through its glass from the owner\'s chair; its Front, at its front and board side', () => {
  const turn = SECOND_PC_POSE.rotationY * RAD, [c, s] = [Math.cos(turn), Math.sin(turn)], p = SECOND_PC_POSE.position;
  const toDesk = ([x, y, z]) => [x * c + z * s, y, -x * s + z * c], own = ([x, y, z]) => [x * c - z * s, y, x * s + z * c];
  const glass = toDesk(SECOND_PC_GLASS_MIDDLE).map((v, i) => v + p[i]), eyes = padToCase(SECOND_PC_EYES);
  const seat = viewById('second'), front = viewById('second-front');
  // Along the line from the middle of its glass to the owner's eyes, on every
  // page (no other direction for a tall one): the glass is square to it.
  assert.equal(seat.tall, undefined);
  assert.ok(angle(seat.from, eyes.map((v, i) => v - glass[i])) < 1e-5);
  assert.ok(angle([seat.from[0], 0, seat.from[2]], toDesk([0, 0, 1])) < 1e-5, 'square on to the glass');
  // The front and the board side (its -Z) alike, from a little above.
  const [x, y, z] = unit(own(front.from));
  assert.ok(x > .6 && z < -.6 && Math.abs(x + z) < 1e-9 && y > .1 && y < .5, `${x} ${y} ${z}`);
  // Both frame the other PC alone (the test above has it whole on every page).
  for (const view of [seat, front]) assert.deepEqual([view.show, view.also], [['secondPc'], undefined]);
});

test('the desk and the screen are seen from higher on a tall page', () => {
  for (const id of ['desk', 'screen']) assert.ok(viewById(id).tall[1] > viewById(id).from[1], id);
  // The screen is looked at from where the owner sits: square on, a little from above.
  const monitor = THINGS.monitor, facing = [Math.sin(monitor.rotationY * Math.PI / 180), 0, Math.cos(monitor.rotationY * Math.PI / 180)], from = viewById('screen').from;
  assert.ok(from[0] * facing[0] + from[2] * facing[2] > .99 && from[1] > 0 && from[1] < .2);
});

test('on the iPad, both ways, the Screen tab shows the keyboard and its palm rest whole', () => {
  // With its palm rest the keyboard costs 1.11 on the iPad lying down, past
  // ALSO_COST, where it would be left out: it would reach under the bottom bar,
  // the rest under the bar and off the page.
  const keyboard = keyboardWithRest(), drawn = [], v = new T.Vector3();
  keyboard.updateWorldMatrix(true, true);
  keyboard.traverse(object => {
    if (!object.isMesh) return;
    const position = object.geometry.attributes.position;
    for (let i = 0; i < position.count; i++) drawn.push(v.fromBufferAttribute(position, i).applyMatrix4(object.matrixWorld).toArray());
  });
  for (const page of PAGES.filter(page => page.name.startsWith('iPad'))) {
    const e = edges(drawn, cameraAt(viewPose(viewById('screen'), page), page.aspect));
    assert.ok(e.left >= 0 && e.right <= 1 && e.top >= page.free.top && e.bottom <= 1 - page.free.bottom, `on the ${page.name}: ${JSON.stringify(e)}`);
  }
});

test('each thing\'s box holds everything its model draws, and no more', () => {
  const built = {pc: createCaseModel(T).root, stand: createCaseStand(T).root, antenna: createCaseAntenna(T).root, pad: createCaseMousepad(T).root,
    monitor: createCaseMonitor(T).root, mouse: createCaseMouse(T).root, keyboard: keyboardWithRest(), secondPc: createSecondPC(T).root};
  assert.deepEqual(Object.keys(built).sort(), Object.keys(THINGS).sort(), 'every thing is built and checked');
  // A new thing on the desk gets a box and joins the Desk tab's list.
  assert.deepEqual(Object.keys(THINGS).filter(name => !viewById('desk').show.includes(name)), [], 'the Desk tab shows every thing');
  for (const [name, root] of Object.entries(built)) {
    const thing = THINGS[name]; root.updateWorldMatrix(true, true);
    // The other PC's turn is worked out, not a whole degree: compared to a hair, not rounded.
    assert.deepEqual(root.position.toArray(), [...thing.position], `${name} stands where its model stands`);
    assert.ok(Math.abs(root.rotation.y * 180 / Math.PI - thing.rotationY) < 1e-9, `${name} turns as its model turns`);
    const inverse = root.matrixWorld.clone().invert(), drawn = new T.Box3(), v = new T.Vector3();
    root.traverse(object => {
      if (!object.isMesh) return;
      const local = inverse.clone().multiply(object.matrixWorld), position = object.geometry.attributes.position;
      for (let i = 0; i < position.count; i++) drawn.expandByPoint(v.fromBufferAttribute(position, i).applyMatrix4(local));
    });
    for (let i = 0; i < 3; i++) {
      assert.ok(thing.min[i] <= drawn.min.getComponent(i) + .5 && thing.max[i] >= drawn.max.getComponent(i) - .5, `${name} is drawn outside its box on axis ${i}: ${drawn.min.toArray()} ${drawn.max.toArray()}`);
      assert.ok(thing.min[i] >= drawn.min.getComponent(i) - 3 && thing.max[i] <= drawn.max.getComponent(i) + 3, `${name}'s box is loose on axis ${i}: ${drawn.min.toArray()} ${drawn.max.toArray()}`);
    }
  }
});

test('the keyboard\'s view aims at the keyboard where it is drawn: on the mat in front of the monitor', () => {
  // Its box is the model's own (the box test above builds it): where it lies, as it turns.
  assert.deepEqual([THINGS.keyboard.position, THINGS.keyboard.rotationY], [KEYBOARD_POSE.position, KEYBOARD_POSE.rotationY]);
  const corners = thingCorners(THINGS.keyboard).map(p => caseToPad(p));
  for (const [x, , z] of thingCorners(THINGS.keyboard)) assert.ok(onPad(x, z), 'on the pad');
  // In front of the monitor's foot, in the middle of the pad's width (under the middle of the screen), clear of the mouse.
  const footFront = -PAD_DIMENSIONS.depth / 2 + MONITOR_STAND.foot.front - MONITOR_STAND.foot.back;
  assert.ok(Math.min(...corners.map(p => p[2])) > footFront, 'in front of the foot');
  assert.ok(Math.abs(Math.min(...corners.map(p => p[0])) + Math.max(...corners.map(p => p[0]))) < 1e-6, 'in the middle of the pad');
  const mouse = thingCorners(THINGS.mouse).map(p => caseToPad(p)[0]);
  assert.ok(Math.min(...mouse) > Math.max(...corners.map(p => p[0])) + 50, 'clear of the mouse');
  assert.deepEqual(viewById('keyboard').show, ['keyboard']);
});
