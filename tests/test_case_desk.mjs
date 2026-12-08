// What of the desk stands on a PC's page: the viewer's word, and what the page makes of it
// (ledlab/case-desk.js). Four made-up PCs: one with everything, one with nothing, one with a
// keyboard and a mouse and nothing else, one with the twelve fans and nothing else.
import assert from 'node:assert/strict';
import test from 'node:test';

const assets = new URL('../ledlab/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {DRAWS, CARD_DRAWS, BARE_VIEW, deskSaid, deskPlan, deskWords} = await import(new URL('case-desk.js', assets));
const {VIEWS, GROUPS, THINGS, HOME_VIEW, VIEW_AIR, ORBIT, viewPose, thingCorners} = await import(new URL('case-views.js', assets));
const {GPUS} = await import(new URL('case-gpus.js', assets));
const {createCaseKeyboard, KEYBOARD_POSE} = await import(new URL('case-keyboard.js', assets));
const {createPalmRest} = await import(new URL('case-palm-rest.js', assets));

const PARTS = ['twelve-fans', 'keyboard', 'deck', 'mouse', 'case-strip', 'ram', 'headset-stand', 'mousepad', 'board', 'power-supply', 'card-fans'];
// The viewer's word for each made-up PC, as fan_map.desk_of gives it (tests/test_drawings.py holds the two together).
const EVERYTHING = {parts: PARTS, draws: [...DRAWS]};
const NOTHING = {parts: [], draws: []};
const KEYS_AND_MOUSE = {parts: ['keyboard', 'mouse'], draws: ['keyboard', 'mouse']};
const TWELVE_FANS = {parts: ['twelve-fans'], draws: ['frame-5000d']};
const PAGES = [
  {name: 'desktop', aspect: 1600 / 900, free: {top: 54 / 900, bottom: 54 / 900}},
  {name: 'iPad', aspect: 924 / 690, free: {top: 54 / 690, bottom: 54 / 690}},
  {name: 'iPad upright', aspect: 820 / 1044, free: {top: 54 / 1044, bottom: 54 / 1044}},
  {name: 'phone', aspect: 390 / 680, free: {top: 102 / 680, bottom: 58 / 680}},
];
const ids = views => views.map(view => view.id);
// The edges of a group of points on the page, as shares of it, from the camera a pose gives.
function edges(points, pose, aspect) {
  const camera = new T.PerspectiveCamera(30, aspect, 20, 20000);
  camera.position.fromArray(pose.position); camera.lookAt(new T.Vector3(...pose.target)); camera.updateMatrixWorld(); camera.updateProjectionMatrix();
  let left = Infinity, right = -Infinity, top = Infinity, bottom = -Infinity;
  for (const p of points) {
    const v = new T.Vector3(...p).project(camera), x = (v.x + 1) / 2, y = (1 - v.y) / 2;
    left = Math.min(left, x); right = Math.max(right, x); top = Math.min(top, y); bottom = Math.max(bottom, y);
  }
  return {left, right, top, bottom};
}
// Every view of a plan shows its things whole in the free part of each page.
function showsWhole(plan, name) {
  for (const page of PAGES) for (const view of plan.views) {
    const pose = viewPose(view, {...page, things: plan.things}), where = `${name}: ${view.id} on ${page.name}`;
    assert.ok([...pose.position, ...pose.target, pose.distance, pose.reach].every(Number.isFinite), where);
    const e = edges(view.show.flatMap(thing => thingCorners(plan.things[thing], view.room ?? 1)), pose, page.aspect), slack = 1e-6;
    assert.ok(e.left >= VIEW_AIR - slack && e.right <= 1 - VIEW_AIR + slack && e.top >= (page.free.top ?? 0) + VIEW_AIR - slack
      && e.bottom <= 1 - (page.free.bottom ?? 0) - VIEW_AIR + slack, `${where}: ${JSON.stringify(e)}`);
    assert.ok(pose.distance > ORBIT.near && pose.distance < ORBIT.far && pose.position[1] > 0, `${where}: ${pose.distance}`);
  }
}

test('the viewer\'s word is read as names, and a viewer that says none is told apart from a PC with nothing', () => {
  assert.deepEqual(deskSaid({fans: [], desk: {parts: ['keyboard'], draws: ['keyboard', 'monitor']}}), {parts: ['keyboard'], draws: ['keyboard', 'monitor']});
  assert.deepEqual(deskSaid({desk: {parts: [], draws: []}}), {parts: [], draws: []});
  // what is no name is left out, and a field this page does not know is ignored
  assert.deepEqual(deskSaid({desk: {parts: ['mouse', 7, null], draws: [{}, 'mouse'], more: true}}), {parts: ['mouse'], draws: ['mouse']});
  // an older viewer answers the fans alone; an answer that is not one says nothing either
  for (const none of [{fans: []}, {}, null, undefined, 'desk', {desk: null}, {desk: []}, {desk: {parts: ['mouse']}}, {desk: {draws: ['mouse']}}, {desk: {parts: 'mouse', draws: []}}])
    assert.equal(deskSaid(none), null, JSON.stringify(none));
});

test('a PC with everything has the page it always had: every thing, every tab, the same cameras', () => {
  const plan = deskPlan(EVERYTHING);
  for (const flag of ['pc', 'psu', 'board', 'memory', 'processor', 'keyboard', 'palmRest', 'mouse', 'pad', 'stand', 'monitor', 'antenna', 'second', 'psuReading'])
    assert.equal(plan[flag], true, flag);
  assert.equal(plan.bare, false);
  assert.deepEqual(plan.cards, [...GPUS]);
  // the things are the views' own boxes, each the very one
  assert.deepEqual(Object.keys(plan.things).sort(), Object.keys(THINGS).sort());
  for (const name of Object.keys(THINGS)) assert.equal(plan.things[name], THINGS[name], name);
  // the nine tabs in their three groups, opening on PC, each as VIEWS has it
  assert.deepEqual(plan.views.map(view => ({...view})), VIEWS.map(view => ({...view})));
  assert.deepEqual(plan.groups, [...GROUPS]);
  assert.equal(plan.home, HOME_VIEW);
  for (const page of PAGES) for (const view of VIEWS)
    assert.deepEqual(viewPose(plan.views.find(one => one.id === view.id), {...page, things: plan.things}), viewPose(view, page), `${view.id} on ${page.name}`);
  assert.deepEqual(plan.lights, ['case-strip', 'mouse', 'headset-stand', 'mousepad', 'keyboard', 'deck-keys', 'deck-rings']);
  const words = deskWords(plan);
  assert.equal(words.hint, 'Tap a fan · drag to turn · pinch to zoom');
  assert.equal(words.label, 'The Corsair FRAME 5000D with its twelve RGB fans and its motherboard, processor, RAM, 3 graphics cards and power supply, '
    + 'the Z-Wave antenna, the headset stand, the mouse pad, the mouse, the keyboard, the monitor and the other PC, live. '
    + 'Tap a fan for its speed or a device for what it is, drag to turn, pinch to zoom.');
});

test('a PC with nothing has nothing built and no tab, and the page says so where the case would stand', () => {
  const plan = deskPlan(NOTHING);
  for (const flag of ['pc', 'psu', 'board', 'memory', 'processor', 'keyboard', 'palmRest', 'mouse', 'pad', 'stand', 'monitor', 'antenna', 'second', 'psuReading'])
    assert.equal(plan[flag], false, flag);
  assert.deepEqual([plan.cards, plan.views, plan.groups, plan.lights, Object.keys(plan.things)], [[], [], [], [], []]);
  assert.equal(plan.home, null); assert.equal(plan.bare, true);
  // the camera looks at the main place as the PC tab would, so the words in the middle of the page are where a case would stand
  assert.equal(BARE_VIEW.id, 'pc');
  for (const page of PAGES) assert.ok(viewPose(BARE_VIEW, page).position.every(Number.isFinite));
  assert.deepEqual(deskWords(plan), {label: 'Nothing of this PC is drawn here. Drag to turn, pinch to zoom.', hint: 'Drag to turn · pinch to zoom'});
  // the same for no word at all: nothing is ever built that was not named
  assert.equal(deskPlan(null).bare, true); assert.equal(deskPlan(undefined).bare, true); assert.equal(deskPlan({}).bare, true);
});

test('a PC with a keyboard and a mouse and nothing else has those two where they stand, and the three tabs that show them', () => {
  const plan = deskPlan(KEYS_AND_MOUSE);
  assert.deepEqual(Object.entries(plan).filter(([, value]) => value === true).map(([name]) => name), ['keyboard', 'mouse']);
  assert.deepEqual(Object.keys(plan.things).sort(), ['keyboard', 'mouse']);
  // where they stand: the mouse's box is the very one, the keyboard's ends at its own front edge, since no rest lies there
  assert.equal(plan.things.mouse, THINGS.mouse);
  assert.deepEqual([plan.things.keyboard.position, plan.things.keyboard.rotationY, plan.things.keyboard.min], [THINGS.keyboard.position, THINGS.keyboard.rotationY, THINGS.keyboard.min]);
  assert.ok(plan.things.keyboard.max[2] < THINGS.keyboard.max[2]);
  assert.deepEqual(ids(plan.views), ['desk', 'keyboard', 'mouse']);
  assert.equal(plan.home, 'desk', 'it opens on the first tab that has something in it');
  assert.deepEqual(plan.groups, [{id: 'desk', label: 'The desk'}]);
  assert.deepEqual(plan.views[0].show, ['mouse', 'keyboard']);
  assert.deepEqual(plan.lights, ['mouse', 'keyboard', 'deck-keys', 'deck-rings']);
  showsWhole(plan, 'a keyboard and a mouse');
  assert.equal(deskWords(plan).label, 'The mouse and the keyboard, live. Tap a device for what it is, drag to turn, pinch to zoom.');
  assert.equal(deskWords(plan).hint, 'Tap a device · drag to turn · pinch to zoom');
  // The keyboard without its rest is drawn within its box, and the box is no looser than the views' own are
  // (tests/test_case_views.mjs holds each of THINGS to its model the same way, the keyboard with its rest).
  const drawnBox = root => {
    root.updateWorldMatrix(true, true);
    const inverse = root.matrixWorld.clone().invert(), drawn = new T.Box3(), v = new T.Vector3();
    root.traverse(object => {
      if (!object.isMesh) return;
      const local = inverse.clone().multiply(object.matrixWorld), position = object.geometry.attributes.position;
      for (let i = 0; i < position.count; i++) drawn.expandByPoint(v.fromBufferAttribute(position, i).applyMatrix4(local));
    });
    return drawn;
  };
  const alone = createCaseKeyboard(T).root, drawn = drawnBox(alone), box = plan.things.keyboard;
  assert.deepEqual(alone.position.toArray(), [...box.position]);
  for (let i = 0; i < 3; i++) {
    assert.ok(box.min[i] <= drawn.min.getComponent(i) + .5 && box.max[i] >= drawn.max.getComponent(i) - .5, `the keyboard alone is drawn outside its box on axis ${i}: ${drawn.min.toArray()} ${drawn.max.toArray()}`);
    assert.ok(box.min[i] >= drawn.min.getComponent(i) - 3 && box.max[i] <= drawn.max.getComponent(i) + 3, `the keyboard alone's box is loose on axis ${i}: ${drawn.min.toArray()} ${drawn.max.toArray()}`);
  }
  // With its rest it is the views' own box, and the rest reaches past the keyboard's own front edge.
  const withRest = deskPlan({parts: ['keyboard'], draws: ['keyboard', 'palm-rest']});
  assert.equal(withRest.palmRest, true); assert.equal(withRest.things.keyboard, THINGS.keyboard);
  const rested = createCaseKeyboard(T).root; rested.add(createPalmRest(T).root);
  assert.ok(drawnBox(rested).max.z > box.max[2] + 50, 'the rest lies in front of the keyboard');
});

test('a PC with the twelve fans and nothing else has the case with its fans, and this PC\'s tabs and the desk\'s', () => {
  const plan = deskPlan(TWELVE_FANS);
  assert.deepEqual(Object.entries(plan).filter(([, value]) => value === true).map(([name]) => name), ['pc']);
  assert.deepEqual(plan.cards, []);
  assert.deepEqual(Object.keys(plan.things), ['pc']); assert.equal(plan.things.pc, THINGS.pc);
  assert.deepEqual(ids(plan.views), ['pc', 'front', 'back', 'desk']);
  assert.equal(plan.home, 'pc');
  assert.deepEqual(plan.groups.map(group => group.id), ['pc', 'desk']);
  // each shows the case and nothing that is not there
  for (const view of plan.views) {assert.deepEqual(view.show, ['pc'], view.id); assert.deepEqual(view.also ?? [], [], view.id);}
  assert.deepEqual(plan.lights, ['case-strip']);
  showsWhole(plan, 'the twelve fans');
  assert.equal(deskWords(plan).label, 'The Corsair FRAME 5000D with its twelve RGB fans, live. Tap a fan for its speed or a device for what it is, drag to turn, pinch to zoom.');
  assert.equal(deskWords(plan).hint, 'Tap a fan · drag to turn · pinch to zoom');
});

test('each thing stands by its own name and nothing else brings it', () => {
  const only = (...draws) => deskPlan({parts: [], draws});
  const stood = plan => Object.entries(plan).filter(([key, value]) => value === true && key !== 'bare').map(([key]) => key);
  const FLAG = {'frame-5000d': 'pc', 'own-pc': 'own', keyboard: 'keyboard', mouse: 'mouse', mousepad: 'pad', 'headset-stand': 'stand', board: 'board', memory: 'memory',
    processor: 'processor', monitor: 'monitor', antenna: 'antenna', 'second-pc': 'second'};
  // what stands in another is named with it, as the viewer names them
  const IN = {board: ['frame-5000d'], memory: ['frame-5000d', 'board'], processor: ['frame-5000d', 'board']};
  for (const [name, flag] of Object.entries(FLAG)) {
    const needs = IN[name] ?? [];
    assert.deepEqual(stood(only(...needs, name)), [...needs.map(need => FLAG[need]), flag], name);
  }
  // a graphics card by the slot it is drawn in
  assert.deepEqual(Object.values(CARD_DRAWS), ['card-top', 'card-middle', 'card-bottom']);
  for (const card of GPUS) assert.deepEqual(only('frame-5000d', 'board', CARD_DRAWS[card.slot]).cards, [card], card.id);
  assert.deepEqual(only('card-bottom', 'board', 'card-top', 'frame-5000d').cards.map(card => card.id), ['gpu-1', 'gpu-3'], 'top to bottom, whatever the order named');
  // nothing is built on a thing that does not stand: no board without the case, nothing of the board's without the board
  assert.deepEqual(stood(only('board')), []); assert.equal(only('board').bare, true);
  assert.deepEqual(stood(only('frame-5000d', 'memory', 'processor', 'card-top')), ['pc']);
  assert.deepEqual(only('frame-5000d', 'card-top').cards, []);
  assert.deepEqual([stood(only('memory', 'processor', 'card-middle', 'board')), only('board', 'card-middle').cards], [[], []]);
  // the supply is in the case and the rest is on the keyboard: neither is built without it
  assert.equal(only('power-supply').psu, false); assert.equal(only('frame-5000d', 'power-supply').psu, true);
  assert.equal(only('palm-rest').palmRest, false); assert.equal(only('palm-rest').bare, true);
  // the supply's readings are the part's, whatever is drawn
  assert.equal(deskPlan({parts: ['power-supply'], draws: []}).psuReading, true);
  assert.equal(deskPlan({parts: ['power-supply'], draws: []}).bare, true);
  // a name this page does not know is left out and the others stand
  assert.deepEqual(ids(deskPlan({parts: [], draws: ['a-toaster', 'monitor', 7]}).views), ['desk', 'screen']);
  // every name the viewer may say is one this page knows what to do with
  assert.deepEqual([...DRAWS].sort(), [...Object.keys(FLAG), ...Object.values(CARD_DRAWS), 'power-supply', 'palm-rest'].sort());
});

test('a PC whose own hubs the app drives stands in the main place: the first group\'s tabs frame its case, and the FRAME 5000D comes first where both are named', async () => {
  const {MAPPED_PC_BOX, MAIN_PLACE} = await import(new URL('case-second-pc.js', assets));
  const own = deskPlan({parts: ['hubs'], draws: ['own-pc']});
  assert.deepEqual([own.own, own.pc, own.bare, own.home], [true, false, false, 'pc']);
  assert.deepEqual(ids(own.views), ['pc', 'front', 'back', 'desk']);
  // the box those tabs frame is the mapped PC's case, standing where the FRAME 5000D stands when the page draws it
  assert.deepEqual([own.things.pc.min, own.things.pc.max, own.things.pc.position, own.things.pc.rotationY],
    [MAPPED_PC_BOX.min, MAPPED_PC_BOX.max, THINGS.pc.position, THINGS.pc.rotationY]);
  assert.deepEqual([MAIN_PLACE.position, MAIN_PLACE.rotationY], [THINGS.pc.position, THINGS.pc.rotationY]);
  assert.deepEqual([MAPPED_PC_BOX.min, MAPPED_PC_BOX.max], [THINGS.secondPc.min, THINGS.secondPc.max], 'the box the other PC\'s tabs frame it by');
  showsWhole(own, 'this PC in its own case');
  // none of its lights is one the engine's stream paints on a drawing: they come as a mapped PC's do
  assert.deepEqual(own.lights, []);
  assert.equal(own.psuReading, false);
  // what it says to someone who cannot see it: no maker's name, since the page does not know the case yet
  const words = deskWords(own);
  assert.equal(words.label, 'This PC as its own map has it, with what is on its own fan hubs where the map puts it, live. Tap a device for what it is, drag to turn, pinch to zoom.');
  assert.equal(words.hint, 'Tap a device · drag to turn · pinch to zoom');
  assert.doesNotMatch(words.label, /Corsair|FRAME|7000D|twelve|its case/);
  // with a keyboard as well, and with a slave beside it
  assert.deepEqual(ids(deskPlan({parts: ['keyboard', 'hubs'], draws: ['own-pc', 'keyboard']}).views), ['pc', 'front', 'back', 'desk', 'keyboard']);
  const leading = deskPlan({parts: ['hubs'], draws: ['own-pc', 'second-pc']});
  assert.deepEqual([leading.own, leading.second, ids(leading.views)], [true, true, ['pc', 'front', 'back', 'second', 'second-front', 'desk']]);
  showsWhole(leading, 'this PC and its slave');
  // nothing of the FRAME 5000D stands in it, whatever is named
  const odd = deskPlan({parts: ['hubs'], draws: ['own-pc', 'board', 'memory', 'card-top', 'power-supply']});
  assert.deepEqual([odd.own, odd.board, odd.memory, odd.psu, odd.cards], [true, false, false, false, []]);
  // a viewer told of no PC names every drawing: the FRAME 5000D has the main place, and the page is the one without `own-pc`
  const everything = deskPlan(EVERYTHING), first = deskPlan({parts: PARTS, draws: DRAWS.filter(name => name !== 'own-pc')});
  assert.deepEqual([everything.pc, everything.own, everything.things.pc], [true, false, THINGS.pc]);
  assert.deepEqual(JSON.stringify(everything), JSON.stringify(first));
});

test('the tabs are those of what stands, in the tabs\' order, and the page opens on the first', () => {
  const tabs = draws => ids(deskPlan({parts: [], draws}).views);
  assert.deepEqual(tabs(['monitor']), ['desk', 'screen']);
  assert.deepEqual(tabs(['monitor', 'keyboard', 'mouse']), ['desk', 'screen', 'keyboard', 'mouse']);
  assert.deepEqual(tabs(['headset-stand']), ['desk'], 'the stand has no tab of its own: the Desk shows it');
  assert.deepEqual(tabs(['second-pc']), ['second', 'second-front', 'desk']);
  assert.equal(deskPlan({parts: [], draws: ['second-pc']}).home, 'second');
  assert.deepEqual(tabs(['frame-5000d', 'second-pc', 'mouse']), ['pc', 'front', 'back', 'second', 'second-front', 'desk', 'mouse']);
  // the Screen tab takes the keyboard and the mouse in only where they are
  const screen = draws => deskPlan({parts: [], draws}).views.find(view => view.id === 'screen');
  assert.deepEqual(screen(['monitor']).also, []);
  assert.deepEqual(screen(['monitor', 'mouse']).also, ['mouse']);
  assert.deepEqual(screen(['monitor', 'mouse', 'keyboard']).also, ['keyboard', 'mouse']);
  assert.deepEqual(screen(['monitor', 'keyboard']).cost, {keyboard: 1.125});
  // the PC group's Front tab shows the stand and the antenna only where they are
  const front = draws => deskPlan({parts: [], draws}).views.find(view => view.id === 'front');
  assert.deepEqual(front(['frame-5000d', 'antenna']).show, ['pc', 'antenna']);
  for (const draws of [['monitor'], ['monitor', 'keyboard', 'mouse'], ['headset-stand'], ['second-pc'], ['frame-5000d', 'antenna', 'headset-stand'], ['mousepad', 'mouse']])
    showsWhole(deskPlan({parts: [], draws}), draws.join(' + '));
});
