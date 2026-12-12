// What of the desk stands on a PC's page: the viewer's word, and what the page makes of it
// (orchestratorgb/page/case-desk.js). The viewer's word is read as names, and a viewer that says none is
// told apart from a PC with nothing; a PC with nothing has nothing built and no tab; and each
// thing stands by its own name, and nothing else brings it. The four made-up PCs below (with
// everything, with nothing, with a keyboard and a mouse, with the twelve fans) are the ones
// tests/test_drawings.py holds against the viewer's word.
import assert from 'node:assert/strict';
import test from 'node:test';

const assets = new URL('../orchestratorgb/page/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {DRAWS, CARD_DRAWS, BARE_VIEW, deskSaid, deskPlan, deskWords} = await import(new URL('case-desk.js', assets));
const {VIEWS, GROUPS, THINGS, HOME_VIEW, VIEW_AIR, ORBIT, viewPose, thingCorners} = await import(new URL('case-views.js', assets));
const {GPUS} = await import(new URL('case-gpus.js', assets));
const {createCaseKeyboard, KEYBOARD_POSE} = await import(new URL('case-keyboard.js', assets));
const {createPalmRest} = await import(new URL('case-palm-rest.js', assets));

const PARTS = ['twelve-fans', 'galleon-100-sd', 'galleon-100-sd-deck', 'nightsword-rgb', 'it8297-strip', 'trident-z-rgb-ddr4', 'st100-rgb',
  'mm700-rgb', 'x570-aorus-xtreme', 'icue-link-psu', 'card-fans'];
// The viewer's word for each made-up PC, as fan_map.desk_of gives it (tests/test_drawings.py holds the two together).
const EVERYTHING = {parts: PARTS, draws: [...DRAWS]};
const NOTHING = {parts: [], draws: []};
const KEYS_AND_MOUSE = {parts: ['galleon-100-sd', 'nightsword-rgb'], draws: ['keyboard', 'mouse']};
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
  assert.deepEqual(deskSaid({fans: [], desk: {parts: ['galleon-100-sd'], draws: ['keyboard', 'monitor']}}), {parts: ['galleon-100-sd'], draws: ['keyboard', 'monitor']});
  assert.deepEqual(deskSaid({desk: {parts: [], draws: []}}), {parts: [], draws: []});
  // what is no name is left out, and a field this page does not know is ignored
  assert.deepEqual(deskSaid({desk: {parts: ['nightsword-rgb', 7, null], draws: [{}, 'mouse'], more: true}}), {parts: ['nightsword-rgb'], draws: ['mouse']});
  // an older viewer answers the fans alone; an answer that is not one says nothing either
  for (const none of [{fans: []}, {}, null, undefined, 'desk', {desk: null}, {desk: []}, {desk: {parts: ['nightsword-rgb']}}, {desk: {draws: ['mouse']}}, {desk: {parts: 'nightsword-rgb', draws: []}}])
    assert.equal(deskSaid(none), null, JSON.stringify(none));
});

test('a PC with nothing has nothing built and no tab, and the page says so where the case would stand', () => {
  const plan = deskPlan(NOTHING);
  for (const flag of ['pc', 'psu', 'board', 'memory', 'processor', 'keyboard', 'palmRest', 'mouse', 'pad', 'stand', 'monitor', 'antenna', 'towers', 'second', 'psuReading'])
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

test('each thing stands by its own name and nothing else brings it', () => {
  const only = (...draws) => deskPlan({parts: [], draws});
  const stood = plan => Object.entries(plan).filter(([key, value]) => value === true && key !== 'bare').map(([key]) => key);
  const FLAG = {'frame-5000d': 'pc', 'own-pc': 'own', keyboard: 'keyboard', mouse: 'mouse', mousepad: 'pad', 'headset-stand': 'stand', board: 'board', memory: 'memory',
    processor: 'processor', monitor: 'monitor', antenna: 'antenna', 'light-towers': 'towers', 'second-pc': 'second'};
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
  // the supply's readings are the part's, whatever is drawn; the drawing of the same name is no part
  assert.equal(deskPlan({parts: ['icue-link-psu'], draws: []}).psuReading, true);
  assert.equal(deskPlan({parts: ['icue-link-psu'], draws: []}).bare, true);
  assert.equal(deskPlan({parts: ['power-supply'], draws: ['frame-5000d', 'power-supply']}).psuReading, false);
  // a name this page does not know is left out and the others stand
  assert.deepEqual(ids(deskPlan({parts: [], draws: ['a-toaster', 'monitor', 7]}).views), ['desk', 'screen']);
  // every name the viewer may say is one this page knows what to do with
  assert.deepEqual([...DRAWS].sort(), [...Object.keys(FLAG), ...Object.values(CARD_DRAWS), 'power-supply', 'palm-rest'].sort());
});
