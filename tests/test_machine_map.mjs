// The mapper's page (machine-map.js) run headless: its own code draws the rings and the
// placed devices and takes the clicks. Round it: a page made of plain objects, a renderer
// that draws nothing, and for its GET /api/machines the viewer's own answer to a made-up
// map (fan_map.Server.read_machines, the code that answers it, on a made-up app). A click
// is put where a point of the drawing shows on the screen through the page's own camera,
// and what the page does with it is read off what it sends to POST /api/map. These pin that
// in the plain case a click takes what is drawn on top where it lands; and, where the viewer
// says `own` for the PC the page runs on, that with a slave as well two buttons say which PC
// is mapped and each order names the PC it is for, a click's second order too; that what the
// page shows of that PC's map is what the app says, never what the page sent; and that what
// stands between a person and the map is said in the page's status, a PC with no hubs of its
// own seeing the page as it was. The other PC is a made-up one, in the 7000D or the plain case.
// No browser, network, device or household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {readFileSync} from 'node:fs';
import {registerHooks} from 'node:module';
import {fileURLToPath} from 'node:url';

const orchestratorgb = new URL('../orchestratorgb/page/', import.meta.url), root = fileURLToPath(new URL('..', import.meta.url));
const threeFile = new URL('vendor/three/three.module.min.js', orchestratorgb).href;
const T = await import(threeFile);
// The page's `three` as its import map names it, with a renderer that draws nothing (there is no
// WebGL here): a frame brings every object's place up to date, as a drawn frame does, and that is
// all a click needs.
const three = 'data:text/javascript,' + encodeURIComponent(`export * from ${JSON.stringify(threeFile)};
export class WebGLRenderer {
  constructor() {this.domElement = globalThis.mapperPage.canvas;}
  setPixelRatio() {}
  setSize() {}
  setAnimationLoop(frame) {globalThis.mapperPage.frame = frame;}
  render(scene, camera) {scene.updateMatrixWorld(); camera.updateMatrixWorld();}
}`);
registerHooks({resolve(specifier, context, next) {
  if (specifier === 'three') return {url: three, shortCircuit: true};
  if (specifier === './three/OrbitControls.js') return {url: new URL('vendor/three/OrbitControls.js', orchestratorgb).href, shortCircuit: true};
  return next(specifier, context);
}});

const WIDE = 1280, HIGH = 720;          // the drawing's size on a 1600 by 900 screen, beside the list
class Thing {                           // as much of a page's element as the page uses
  constructor(more = {}) {
    Object.assign(this, {children: [], listeners: {}, attributes: {}, dataset: {}, style: {}, textContent: '', hidden: false, disabled: false}, more);
  }
  addEventListener(type, listener) {(this.listeners[type] ??= []).push(listener);}
  removeEventListener(type, listener) {this.listeners[type] = (this.listeners[type] ?? []).filter(one => one !== listener);}
  dispatch(type, event = {}) {for (const listener of [...(this.listeners[type] ?? [])]) listener({type, preventDefault() {}, ...event});}
  setAttribute(name, value) {this.attributes[name] = String(value);}
  getAttribute(name) {return this.attributes[name] ?? null;}
  replaceChildren(...nodes) {this.children = nodes;}
  append(...nodes) {this.children.push(...nodes);}
  prepend(...nodes) {this.children.unshift(...nodes);}
}

// What a made-up slave's one hub reports, as the app tells a map's devices: none placed. Kinds the project
// ships (kinds.KINDS), arranged like no PC's: a QX, four LX, an RX, and a TITAN cooler with its screen cap.
const FOUND = [['BEEF-1', 'qx', 34], ['BEEF-2', 'lx', 18], ['BEEF-3', 'lx', 18], ['BEEF-4', 'rx', 8], ['BEEF-5', 'lx', 18],
  ['BEEF-6', 'lx', 18], ['BEEF-13', 'titan', 20], ['BEEF-14', 'cap', 24]];
// Three of its fans placed in the 7000D (a case the project draws), as no PC has them; nothing on its front.
const OTHER_FANS = {'BEEF-1': ['tray-3', 'in', 45, 'outer'], 'BEEF-4': ['rear-1', 'out', 30, 'outer'], 'BEEF-5': ['tray-1', 'out', 0, 'outer']};

// The viewer's answer to GET /api/machines for one paired slave whose map has these entries.
// `places`: a kind of case of its own, put into kinds.CASES first, as a new one would be.
// `own`: this PC's own hubs as well, as the app tells of them in GET /v1/own ({kind, entries, found: its devices, live}),
// or null for an app that does not say; left out, the viewer is one of a PC without hubs and says no `own` at all.
// `slave` false: no slave is paired.
function viewerAnswer(entries, {kind = '7000d', places = null, own = undefined, slave = true} = {}) {
  const told = (found, placed) => found.map(([name, sort, lights]) => {
    const [place = null, facing = null, turn = null, layer = null] = placed[name] ?? [];
    return {name, kind: sort, lights, place, facing, turn, layer, air: null};
  });
  const mine = own ? {live: own.live ?? true, follows: 'own', standing: null,
    map: own.found === null ? null : {case: own.kind ?? 'plain', test: '', test_device: '', age: 0.0, devices: told(own.found ?? OWN_FOUND, own.entries ?? {})}} : null;
  return JSON.parse(execFileSync('python3', ['-c', `
import json, sys, types
from orchestratorgb.page import fan_map
from orchestratorgb.map import kinds
told = json.loads(sys.argv[1])
if told['places'] is not None:
    kinds.CASES[told['kind']] = {name: kinds.Place(tuple(at), tuple(out)) for name, (at, out) in told['places'].items()}
app = {'/v1/machines': {'machines': [{'machine': '1', 'live': True, 'map': {'case': told['kind'], 'test': '', 'test_device': '', 'age': 0.0, 'devices': told['devices']}}] if told['slave'] else []},
       '/v1/own': {'own': told['own']}}
viewer = types.SimpleNamespace(read_engine=lambda path: app[path], sizes=types.SimpleNamespace(read=lambda: {}), owns=lambda: told['hubs'])
viewer.read_own = lambda: fan_map.Server.read_own(viewer)
print(json.dumps(fan_map.Server.read_machines(viewer)))
`, JSON.stringify({kind, places, devices: told(FOUND, entries), slave, hubs: own !== undefined, own: mine})], {cwd: root, encoding: 'utf8'}));
}
// What a PC's own hub reports (tests/test_own_map.py): three fans, and a cooler with its screen cap.
const OWN_FOUND = [['C0DE-1', 'qx', 34], ['C0DE-2', 'lx', 18], ['C0DE-3', 'rx', 8], ['C0DE-13', 'titan', 20], ['C0DE-14', 'cap', 24]];

// The page, loaded anew with its first look at the map answered. Its loop then waits before it
// asks again, and that wait is the test's to end: the page's own timer (the one of its loop, known
// by its two lengths) is kept here and never left to a clock, so no page of an earlier test wakes
// up in a later one, and a test that wants a later look answers it by hand (page.look).
const LOOP_WAITS = new Set([1000, 180]);        // machine-map.js: LOOK_MS, SOON_MS
const clockTimeout = globalThis.setTimeout;
let opened = 0, wake = null;
globalThis.setTimeout = (done, ms, ...more) => {
  if (!LOOP_WAITS.has(ms)) return clockTimeout(done, ms, ...more);
  wake = done;
  return 0;
};
async function openPage(answer) {
  const ids = new Map(), doc = new Thing();
  const byId = id => {if (!ids.has(id)) ids.set(id, new Thing({id})); return ids.get(id);};
  byId('viewport').clientWidth = WIDE; byId('viewport').clientHeight = HIGH;
  const views = ['corner', 'front', 'glass', 'top', 'back', 'tray', 'below'].map(view => new Thing({dataset: {view}}));
  ids.set('view-below', views.at(-1));            // the one view button the page shows and hides by itself
  const sizes = ['120', '140', '200'].map(size => new Thing({dataset: {size}}));
  Object.assign(doc, {
    getElementById: byId,
    querySelectorAll: selector => ({'[data-view]': views, '[data-size]': sizes})[selector] ?? [],
    createElement: tag => {
      if (tag !== 'canvas') return new Thing({tag});
      const canvas = new Thing({tag, text: null});      // a label: the text it was given is kept
      canvas.getContext = () => ({fillText: text => {canvas.text = text;}});
      return canvas;
    },
  });
  const canvas = new Thing({clientWidth: WIDE, clientHeight: HIGH, ownerDocument: doc, getRootNode: () => doc, getBoundingClientRect: () => ({left: 0, top: 0, width: WIDE, height: HIGH}),
    setPointerCapture() {}, releasePointerCapture() {}, hasPointerCapture: () => false, focus() {}});
  const sent = [], later = [];
  let asked = false;
  wake = null;
  Object.assign(globalThis, {document: doc, devicePixelRatio: 1, addEventListener() {}, mapperPage: {canvas, frame: null},
    ResizeObserver: class {observe() {}}});
  globalThis.fetch = async (url, options = {}) => {
    if (url === '/api/map') {
      sent.push(JSON.parse(options.body));
      return {json: async () => ({ok: true})};
    }
    assert.equal(url, '/api/machines');
    if (asked && !later.length) return new Promise(() => {});
    const said = asked ? later.shift() : answer;
    asked = true;
    return {json: async () => said};
  };
  await import(new URL('machine-map.js', orchestratorgb).href + `?page=${++opened}`);
  await new Promise(done => setImmediate(done));          // its first look, answered: shown
  const page = globalThis.__map, frame = globalThis.mapperPage.frame;
  const view = name => {views.find(button => button.dataset.view === name).dispatch('click'); frame();};
  const list = () => byId('devices').children.map(item => item.children[0]);
  const choose = name => {
    list().find(button => button.children[0].textContent.startsWith(`${name} `)).dispatch('click');
    return sent.splice(0);
  };
  const toScreen = point => {
    const seen = new T.Vector3(...point).project(page.camera);
    return [(seen.x + 1) / 2 * WIDE, (1 - seen.y) / 2 * HIGH];
  };
  // A click that does not drag, where `point` shows: what the page sent for it.
  const click = point => {
    frame();
    const [clientX, clientY] = toScreen(point), event = {clientX, clientY, pointerId: 1, pointerType: 'mouse', button: 0, isPrimary: true};
    canvas.dispatch('pointerdown', event);
    canvas.dispatch('pointerup', event);
    doc.dispatch('pointerup', event);
    return sent.splice(0);
  };
  // Every name drawn in the scene, with the box it covers on the screen.
  const labels = () => {
    frame();
    const marks = [];
    page.scene.traverse(object => {
      if (!object.isSprite || !object.visible) return;
      const at = object.getWorldPosition(new T.Vector3()), [x, y] = toScreen(at.toArray());
      const deep = -at.clone().applyMatrix4(page.camera.matrixWorldInverse).z, pixels = HIGH / 2 / (deep * Math.tan(page.camera.fov * Math.PI / 360));
      marks.push({text: object.material.map.image.text, at, box: [x - object.scale.x * pixels / 2, y - object.scale.y * pixels / 2, x + object.scale.x * pixels / 2, y + object.scale.y * pixels / 2]});
    });
    return marks;
  };
  // The page's next look, answered with `next`: its wait is ended here, and this returns when the page has shown
  // the answer and waits again (the page's own word that it is done, no clock).
  const look = async next => {
    assert.ok(wake, 'the page waits between two looks');
    const go = wake;
    wake = null; later.push(next); go();
    for (let turn = 0; !wake; turn++) {
      assert.ok(turn < 1000, 'the page never came back from its look');
      await new Promise(done => setImmediate(done));
    }
  };
  // (the machine it opens on: this PC's own where the viewer says one, else its first slave)
  return {page, frame, view, choose, click, labels, byId, sent, answer, doc, look, machine: answer.own ?? answer.machines[0]};
}

const spot = (page, name, layer = 'outer') => {
  const place = page.machine.drawn.places[name], at = new T.Vector3(...place.at);
  return layer === 'inner' ? at.addScaledVector(new T.Vector3(...place.out), -page.machine.drawn.stack) : at;
};
const toward = (page, name, layer, along, mm) => spot(page, name, layer).addScaledVector(new T.Vector3(...page.machine.drawn.places[name][along]), mm).toArray();
const middleOf = (page, device) => page.machine.drawn.devices[device].pose.at;
const entry = (device, place, layer) => ({machine: '1', order: 'entry', device, place, layer});
const picked = orders => orders.map(({machine, order, device, place, layer}) => order === 'entry' ? {machine, order, device, place, layer} : {machine, order, device});
const chosen = device => [{machine: '1', order: 'test', device}];
const overlap = (a, b) => a.box[0] < b.box[2] && b.box[0] < a.box[2] && a.box[1] < b.box[3] && b.box[1] < a.box[3];


// ---- a PC in a case nobody has drawn: the plain case ------------------------------------------
// The page's three groups, in the order it adds them: the case, the rings, the placed devices.
const groups = page => page.page.scene.children.filter(object => object.isGroup);
const caseDrawn = page => groups(page)[0].children.map(object => object.name);
const ringsDrawn = page => page.page.scene.getObjectsByProperty('isMesh', true).filter(o => o.geometry.type === 'TorusGeometry' && o.userData.place)
  .map(o => `${o.userData.place}${o.userData.layer === 'inner' ? ' inner' : ''}`);
const PLAIN_PLACES = ['front', 'top', 'rear', 'bottom', 'glass', 'tray'].flatMap(row => [1, 2, 3, 4].slice(0, row === 'rear' ? 2 : 4).map(n => `${row}-${n}`));
// A fan on each of four sides, the floor and the glass side among them.
const PLAIN_FANS = {'BEEF-2': ['front-2', 'in', 0, 'outer'], 'BEEF-3': ['bottom-2', 'in', 0, 'outer'], 'BEEF-5': ['glass-2', 'out', 0, 'outer'],
  'BEEF-1': ['tray-2', 'in', 135, 'outer']};
// A point in a place's ring a little off its middle (a ring's disc is a fan of triangles about its
// middle, and a click on that very point can fall between them all).
const inRing = (page, place, layer = 'outer') => toward(page, place, layer, 'up', 6);

test('in the plain case a click takes what is drawn on top: a ring on the side looked at, a placed fan before any ring, the floor from below', async () => {
  const page = await openPage(viewerAnswer(PLAIN_FANS, {kind: 'plain'}));
  assert.equal(page.byId('status').textContent, 'The other PC is on the line: 4 of 8 placed.');
  page.choose('BEEF-6');
  // Each side from its own view: the ring there takes the chosen fan.
  for (const [view, place] of [['glass', 'glass-1'], ['glass', 'glass-4'], ['tray', 'tray-1'], ['front', 'front-1'], ['back', 'rear-2'], ['corner', 'top-3']]) {
    page.view(view);
    assert.deepEqual(picked(page.click(inRing(page, place))), [entry('BEEF-6', place, 'outer')], `${place} from the ${view}`);
  }
  // A placed fan is drawn over every ring: a click on it chooses it, on the glass side and on the floor alike.
  page.view('glass');
  assert.deepEqual(picked(page.click(middleOf(page, 'BEEF-5'))), chosen('BEEF-5'));
  page.choose('BEEF-6');
  // From the top the top's rings lie over the floor's: a click there is the top's, the inner ring inside the outer one.
  page.view('top');
  assert.deepEqual(picked(page.click(inRing(page, 'top-2', 'inner'))), [entry('BEEF-6', 'top-2', 'inner')]);
  assert.deepEqual(picked(page.click(toward(page, 'top-2', 'outer', 'up', 50))), [entry('BEEF-6', 'top-2', 'outer')]);
  // From below the floor's rings are on top, each where it shows, and the fan on the floor is chosen where it shows.
  page.view('below');
  for (const place of ['bottom-1', 'bottom-3', 'bottom-4'])
    assert.deepEqual(picked(page.click(inRing(page, place))), [entry('BEEF-6', place, 'outer')], `${place} from below`);
  assert.deepEqual(picked(page.click(middleOf(page, 'BEEF-3'))), chosen('BEEF-3'));
});

// ---- the PC the page runs on: its own hubs ----------------------------------------------------
// Two of its fans placed, as its own map has them.
const OWN_FANS = {'C0DE-1': ['front-2', 'out', 135, 'outer'], 'C0DE-2': ['top-1', 'in', 0, 'outer']};
// Every order the page sent is one the contract takes as it is (map_order.parse, as the viewer reads it).
const contractTakes = orders => JSON.parse(execFileSync('python3', ['-c', `
import json, sys
from orchestratorgb.link import map_order
print(json.dumps([map_order.parse(json.dumps(order).encode(), own=True) == order for order in json.loads(sys.argv[1])]))
`, JSON.stringify(orders)], {cwd: root, encoding: 'utf8'}));
const press = (page, id) => {page.byId(id).dispatch('click'); return page.sent.splice(0);};

test('a master with hubs of its own and a slave maps either: two buttons say which, and each order names the PC it is for', async () => {
  const page = await openPage(viewerAnswer(OTHER_FANS, {own: {kind: 'plain', entries: OWN_FANS}}));
  const buttons = () => page.byId('machines').children.map(button => [button.textContent, button.getAttribute('aria-pressed')]);
  // It opens on the PC it runs on.
  assert.deepEqual([page.byId('machines').hidden, buttons()], [false, [['This PC', 'true'], ['The other PC', 'false']]]);
  assert.deepEqual([page.byId('heading').textContent, caseDrawn(page), page.byId('devices').children.length], ['Map this PC\'s lights', ['A plain case'], 5]);
  assert.deepEqual(page.choose('C0DE-2'), [{machine: 'own', order: 'test', picture: 'split', device: 'C0DE-2', minutes: 10}]);
  // The other PC: its own case, its own devices, and orders for its number, as where there is no choice.
  page.byId('machines').children[1].dispatch('click');
  assert.deepEqual(buttons(), [['This PC', 'false'], ['The other PC', 'true']]);
  assert.deepEqual(['heading', 'steps-pc', 'has', 'status'].map(id => page.byId(id).textContent),
    ['Map the other PC\'s lights', 'the other PC', 'What the other PC has', 'The other PC is on the line: 3 of 8 placed.']);
  assert.deepEqual([caseDrawn(page), page.byId('devices').children.length, page.byId('chosen').textContent], [['Corsair 7000D AIRFLOW'], 8, 'None yet: click one below.']);
  assert.deepEqual(page.choose('BEEF-2'), [{machine: '1', order: 'test', picture: 'split', device: 'BEEF-2', minutes: 10}]);
  page.view('front');
  const slave = page.answer.machines[0], at = new T.Vector3(...slave.drawn.places['front-1'].at).addScaledVector(new T.Vector3(...slave.drawn.places['front-1'].up), 6).toArray();
  assert.deepEqual(picked(page.click(at)), [{machine: '1', order: 'entry', device: 'BEEF-2', place: 'front-1', layer: 'outer'}]);
  assert.equal(page.byId('match').textContent, 'It is lit on the other PC now. Click the ring where you see it.');
  // And back: nothing of the other PC's choice comes along.
  page.byId('machines').children[0].dispatch('click');
  assert.deepEqual([buttons()[0][1], page.byId('heading').textContent, caseDrawn(page), page.byId('chosen').textContent], ['true', 'Map this PC\'s lights', ['A plain case'], 'None yet: click one below.']);
  assert.deepEqual(press(page, 'all-off'), [{machine: 'own', order: 'test', picture: 'off', device: '', minutes: 1}]);
});

test('what the page shows of this PC\'s map is what the app says at its next look, never what the page sent', async () => {
  const page = await openPage(viewerAnswer({}, {own: {kind: 'plain'}, slave: false}));
  const row = name => page.byId('devices').children.map(item => item.children[0]).find(button => button.children[0].textContent.startsWith(`${name} `)).children[2].textContent;
  const names = () => page.labels().map(label => label.text).filter(text => text.startsWith('C0DE-')).sort();
  const shown = () => [row('C0DE-1'), row('C0DE-2'), page.byId('status').textContent, names()];
  page.choose('C0DE-1'); page.view('front');
  assert.deepEqual(picked(page.click(inRing(page, 'front-2'))), [{machine: 'own', order: 'entry', device: 'C0DE-1', place: 'front-2', layer: 'outer'}]);
  // The order was answered ok. Nothing of it is drawn or said: the list, the count and the drawing are the last look's.
  assert.deepEqual(shown(), ['not placed yet', 'not placed yet', 'This PC\'s mapped devices are lit: 0 of 5 placed.', []]);
  // The app's next word is another one than the click's (a typed command got there first, and placed a second fan): that is what shows.
  await page.look(viewerAnswer({}, {own: {kind: 'plain', entries: {'C0DE-1': ['top-1', 'in', 90, 'outer'], 'C0DE-2': ['rear-1', 'out', 0, 'outer']}}, slave: false}));
  assert.deepEqual(shown(), ['top-1, 90°, intake or exhaust: not said, 120 mm', 'rear-1, 0°, intake or exhaust: not said, 120 mm', 'This PC\'s mapped devices are lit: 2 of 5 placed.', ['C0DE-1', 'C0DE-2']]);
  // The app says the map is empty again: so does the page, whatever it once sent and once showed.
  await page.look(viewerAnswer({}, {own: {kind: 'plain'}, slave: false}));
  assert.deepEqual(shown(), ['not placed yet', 'not placed yet', 'This PC\'s mapped devices are lit: 0 of 5 placed.', []]);
  // The app lets its hub go, and then says nothing: the page says each, and keeps no device of its own memory.
  await page.look(viewerAnswer({}, {own: {kind: 'plain', live: false}, slave: false}));
  assert.deepEqual([page.byId('status').textContent, page.byId('devices').children.length], ['The lighting app does not light this PC\'s mapped devices right now.', 5]);
  await page.look(viewerAnswer({}, {own: null, slave: false}));
  assert.deepEqual([page.byId('heading').textContent, page.byId('status').dataset.state, page.byId('devices').children.length, names()], ['Map this PC\'s lights', 'bad', 0, []]);
  assert.deepEqual(page.sent.splice(0), [], 'a look sends no order');
});

test('a click\'s second order goes to the PC the click was for, though the other PC is chosen before the first is answered', async () => {
  const page = await openPage(viewerAnswer(OTHER_FANS, {own: {kind: 'plain', entries: OWN_FANS}}));
  page.view('front');
  page.click(middleOf(page, 'C0DE-1'));
  // Exhaust, for a fan that faces out: its owner's word first and, once that is answered, its facing for the lights.
  assert.deepEqual(press(page, 'exhaust'), [{machine: 'own', order: 'air', device: 'C0DE-1', air: 'exhaust'}]);
  page.byId('machines').children[1].dispatch('click');            // the other PC is chosen before the answer is back
  assert.equal(page.byId('heading').textContent, 'Map the other PC\'s lights');
  for (let turn = 0; turn < 5; turn++) await new Promise(done => setImmediate(done));
  assert.deepEqual(page.sent.splice(0), [{machine: 'own', order: 'entry', device: 'C0DE-1', place: 'front-2', facing: 'in', turn: 135, layer: 'outer'}]);
  // ... and the other PC's page is as it was: no order of its own, its own status.
  assert.equal(page.byId('status').textContent, 'The other PC is on the line: 3 of 8 placed.');
  assert.deepEqual(page.choose('BEEF-2'), [{machine: '1', order: 'test', picture: 'split', device: 'BEEF-2', minutes: 10}]);
  // The buttons show the PC as the newest look has it: after a look that placed a fan of this PC's, choosing this PC shows it placed.
  await page.look(viewerAnswer(OTHER_FANS, {own: {kind: 'plain', entries: {...OWN_FANS, 'C0DE-3': ['rear-1', 'out', 0, 'outer']}}}));
  page.byId('machines').children[0].dispatch('click');
  assert.deepEqual([page.byId('heading').textContent, page.byId('status').textContent], ['Map this PC\'s lights', 'This PC\'s mapped devices are lit: 3 of 5 placed.']);
});

test('what stands between a person and this PC\'s map is said in the page\'s status, and a PC with no hubs of its own sees the page as it was', async () => {
  const status = async answer => {const page = await openPage(answer); return [page.byId('heading').textContent, page.byId('status').textContent, page.byId('status').dataset.state, page.byId('devices').children.length];};
  // The app does not say (it is down, or was started before the config named a part of parts.MAPPED), and no slave is paired.
  assert.deepEqual(await status(viewerAnswer({}, {own: null, slave: false})), ['Map this PC\'s lights',
    'The lighting app does not say what this PC\'s map has. Is it running, and was it started after this PC\'s config named what brings devices onto it (icue-link-hub for its own hubs, it8297-fans for fans on its board\'s plug)?', 'bad', 0]);
  // It has looked at no hub yet; it does not hold the hub; its map names no case.
  assert.deepEqual((await status(viewerAnswer({}, {own: {found: null, live: false}, slave: false}))).slice(1),
    ['The lighting app has not said what is plugged into this PC yet: a hub it would take is not plugged in, or another program has it.', 'bad', 0]);
  assert.deepEqual((await status(viewerAnswer({}, {own: {kind: 'plain', live: false}, slave: false}))).slice(1), ['The lighting app does not light this PC\'s mapped devices right now.', 'bad', 5]);
  const caseless = await openPage(viewerAnswer({}, {own: {kind: ''}, slave: false}));
  assert.deepEqual([caseless.byId('status').textContent, caseDrawn(caseless), caseless.byId('devices').children.length],
    ['This PC\'s map does not say which case it is in. Say it on this PC first: python3 -m orchestratorgb.map.machine case NAME.', [], 5]);
  assert.deepEqual(caseless.choose('C0DE-1'), [{machine: 'own', order: 'test', picture: 'split', device: 'C0DE-1', minutes: 10}], 'a device can still be lit alone');
  // The app does not say, and a slave is paired: the slave is mapped, as on any master.
  assert.deepEqual((await status(viewerAnswer({}, {own: null}))).slice(0, 2), ['Map the other PC\'s lights', 'The other PC is on the line: 0 of 8 placed.']);
  // A PC with no hubs of its own: the viewer says no `own`, and the page speaks of the other PC alone, word for word.
  const plain = await openPage(viewerAnswer({}));
  assert.deepEqual([Object.keys(plain.answer), plain.byId('machines').hidden, plain.byId('machines').children.length], [['machines'], true, 0]);
  assert.deepEqual(['heading', 'steps-pc', 'has', 'status'].map(id => plain.byId(id).textContent),
    ['Map the other PC\'s lights', 'the other PC', 'What the other PC has', 'The other PC is on the line: 0 of 8 placed.']);
  assert.equal(plain.doc.title, 'Map the other PC\'s lights');
  assert.deepEqual(plain.choose('BEEF-3'), [{machine: '1', order: 'test', picture: 'split', device: 'BEEF-3', minutes: 10}]);
  // ... and those words are the ones the page's own file has, so a page whose script has not run yet says the same.
  const html = readFileSync(new URL('machine-map.html', orchestratorgb), 'utf8');
  for (const words of ['<h1 id="heading">Map the other PC\'s lights</h1>', '<span id="steps-pc">the other PC</span>', '<h2 id="has">What the other PC has</h2>',
    '<title>Map the other PC\'s lights</title>', '<span id="machines" class="group" hidden']) assert.ok(html.includes(words), words);
  const none = await openPage({machines: []});
  assert.equal(none.byId('status').textContent, 'No other PC is paired with this one, or the lighting app is not running.');
});

test('under what to look for, a QX in a place is told that none of its lights is exactly where its white one goes', async () => {
  // The other PC's QX on the board's side, standing up; beside it an LX, an RX and a cooler, which are told nothing more.
  const page = await openPage(viewerAnswer(OTHER_FANS));
  const tip = shown => [shown.byId('tip').hidden, shown.byId('tip').textContent];
  assert.deepEqual(tip(page), [true, '']);
  page.choose('BEEF-1');
  assert.deepEqual([page.byId('match').textContent, ...tip(page)], [
    'Press Turn until the real one\'s white light is at the bottom. Its green tail should then be toward the front of the case, as on the drawn one.',
    false, 'On a QX no light is exactly at the bottom: the white one should be the one just off the line, on the green tail\'s side.']);
  for (const other of ['BEEF-5', 'BEEF-4', 'BEEF-13']) {
    page.choose(other);
    assert.deepEqual(tip(page), [true, ''], other);
  }
  // This PC's own QX: nothing more is said until it is in a place, and lying flat in the top its white light goes toward the back.
  const own = await openPage(viewerAnswer({}, {own: {kind: 'plain'}, slave: false}));
  own.choose('C0DE-1');
  assert.deepEqual([own.byId('match').textContent, ...tip(own)], ['It is lit on this PC now. Click the ring where you see it.', true, '']);
  await own.look(viewerAnswer({}, {own: {kind: 'plain', entries: {'C0DE-1': ['top-2', 'in', 135, 'outer']}}, slave: false}));
  assert.deepEqual(tip(own), [false,
    'On a QX no light is exactly toward the back of the case: the white one should be the one just off the line, on the green tail\'s side.']);
  // The page's own file has the note under what to look for, hidden and empty until then.
  const html = readFileSync(new URL('machine-map.html', orchestratorgb), 'utf8');
  assert.ok(html.includes('<p class="note" id="match"></p>\n    <p class="note" id="tip" hidden></p>'));
});

test('a placed fan is said to be a 120, a 140 or a 200 by its own button, each sent as an order the contract takes', async () => {
  const page = await openPage(viewerAnswer(OTHER_FANS));
  page.choose('BEEF-1');
  const sent = [];
  for (const size of ['200', '140']) {
    page.doc.querySelectorAll('[data-size]').find(button => button.dataset.size === size).dispatch('click');
    sent.push(...page.sent.splice(0));
  }
  assert.deepEqual(sent, [{machine: '1', order: 'size', device: 'BEEF-1', size: 200}, {machine: '1', order: 'size', device: 'BEEF-1', size: 140}]);
  assert.deepEqual(contractTakes(sent), [true, true]);
  // A fan already that size is sent nothing: a fan not said is a 120.
  page.doc.querySelectorAll('[data-size]').find(button => button.dataset.size === '120').dispatch('click');
  assert.deepEqual(page.sent.splice(0), []);
});

test('a plain fan of sixteen or twenty-four lights is turned by exact steps, as machine.turned turns it, and comes round whole', async () => {
  const page = await openPage(viewerAnswer(OTHER_FANS));
  const cases = [];
  for (const [count, step] of [[16, 22.5], [24, 15]])
    for (const faces of [1, -1])
      for (const grows of [1, -1]) cases.push({count, step, faces, grows});
  // machine.py's own turns, a whole round of presses each, and the page's by its own function
  const python = JSON.parse(execFileSync('python3', ['-c', `
import json, sys
from orchestratorgb.map import machine
out = []
for one in json.loads(sys.argv[1]):
    turns = [0]
    for _ in range(one['count']):
        turns.append(machine.turned(turns[-1], 0, one['step'], one['grows'], one['faces']))
    out.append(turns)
print(json.dumps(out))
`, JSON.stringify(cases)], {cwd: root, encoding: 'utf8'}));
  cases.forEach((one, at) => {
    const turns = [0];
    for (let press = 0; press < one.count; press++) turns.push(page.page.turned(turns.at(-1), 0, one.step, one.grows, one.faces));
    assert.deepEqual(turns, python[at], JSON.stringify(one));
    assert.equal(turns.at(-1), 0, 'a whole round comes back to where it began');
    assert.equal(new Set(turns.slice(0, -1)).size, one.count, 'each light once on the way');
  });
  assert.deepEqual([page.page.turned(352, 0, 22.5, 1), page.page.turned(0, 0, 22.5, -1)], [0, 337]);
});
