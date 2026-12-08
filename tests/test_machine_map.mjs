// The mapper's page (machine-map.js) run headless: its own code draws the rings and the
// placed devices and takes the clicks. Round it: a page made of plain objects, a renderer
// that draws nothing, and for its GET /api/machines the viewer's own answer to a made-up
// map (fan_map.Server.read_machines, the code that answers it, on a made-up app). A click
// is put where a point of the drawing shows on the screen through the page's own camera,
// and what the page does with it is read off what it sends to POST /api/map. These pin that
// a click takes what is drawn on top where it lands, that both rings of a place with a
// radiator can be clicked from the top, that the names drawn there never print over each
// other, and that a row this page has no words for is offered by its own name; and for a
// PC in a case nobody has drawn (the plain case): that it stands in the plain
// box with a ring at every one of its places, that the same rules hold there, that its
// floor can be looked at from below, that the drawn fan never turns, and that a case
// name nothing knows draws the box and breaks nothing. And for the PC the page runs on:
// where the viewer says `own`, that PC's own hubs' devices are listed and
// mapped by the same clicks and rules, each order naming the machine `own`; with a slave
// as well two buttons say which is mapped; and a PC with no hubs of its own maps its slave alone.
// No browser, network, device or household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {readFileSync} from 'node:fs';
import {registerHooks} from 'node:module';
import {fileURLToPath} from 'node:url';

const ledlab = new URL('../ledlab/', import.meta.url), root = fileURLToPath(new URL('..', import.meta.url));
const threeFile = new URL('vendor/three/three.module.min.js', ledlab).href;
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
  if (specifier === './three/OrbitControls.js') return {url: new URL('vendor/three/OrbitControls.js', ledlab).href, shortCircuit: true};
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

// What a slave's hubs report (tools/map_trial.py), as the app tells a map's devices: none placed.
const FOUND = [['34CD-1', 'qx', 34], ['34CD-2', 'qx', 34], ['34CD-3', 'qx', 34], ['34CD-4', 'qx', 34], ['34CD-13', 'titan', 20],
  ['34CD-14', 'cap', 24], ['AB12-1', 'qx', 34], ['AB12-2', 'rx', 8], ['AB12-3', 'lx', 18], ['AB12-4', 'rx', 8], ['AB12-5', 'lx', 18],
  ['AB12-6', 'lx', 18], ['AB12-7', 'rx', 8], ['AB12-13', 'lx', 18], ['AB12-14', 'lx', 18], ['AB12-15', 'lx', 18], ['AB12-16', 'lx', 18]];
// The top as a real map has it (tools/verify/regress.py, SLAVE_MAP): an RX above
// the radiator and an LX under it, in each of the three places.
const WHOLE_TOP = {'AB12-4': ['top-1', 'in', 45, 'outer'], 'AB12-6': ['top-1', 'out', 240, 'inner'], 'AB12-7': ['top-2', 'in', 45, 'outer'],
  'AB12-5': ['top-2', 'in', 240, 'inner'], 'AB12-2': ['top-3', 'in', 45, 'outer'], 'AB12-3': ['top-3', 'out', 240, 'inner']};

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
from ledlab import fan_map, kinds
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
  const sizes = ['120', '140'].map(size => new Thing({dataset: {size}}));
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
  await import(new URL('machine-map.js', ledlab).href + `?page=${++opened}`);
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

// The top with each of its states once: top-1 both rings free; top-2 an LX under the radiator and
// the place above it free; top-3 an RX above the radiator and the place under it free.
const mixed = viewerAnswer({'AB12-5': WHOLE_TOP['AB12-5'], 'AB12-2': WHOLE_TOP['AB12-2']});

test('seen from the top, a click on a fan under the radiator chooses that fan and puts nothing into the place above it', async () => {
  const page = await openPage(mixed);
  assert.deepEqual(picked(page.choose('AB12-6')), chosen('AB12-6'));
  page.view('top');
  // The LX under the radiator is drawn over the free ring above it: the click chooses it.
  assert.deepEqual(picked(page.click(middleOf(page, 'AB12-5'))), chosen('AB12-5'));
  // Chosen, a click on it again leaves it where it is.
  assert.deepEqual(picked(page.click(middleOf(page, 'AB12-5'))), chosen('AB12-5'));
  // And the RX above the radiator likewise.
  assert.deepEqual(picked(page.click(middleOf(page, 'AB12-2'))), chosen('AB12-2'));
});

test('seen from the top, both rings of a free place can be clicked: the inner one inside the outer one', async () => {
  const page = await openPage(mixed);
  page.choose('AB12-6');
  page.view('top');
  assert.deepEqual(picked(page.click(spot(page, 'top-1', 'inner').toArray())), [entry('AB12-6', 'top-1', 'inner')]);
  assert.deepEqual(picked(page.click(toward(page, 'top-1', 'outer', 'up', 50))), [entry('AB12-6', 'top-1', 'outer')]);
  assert.deepEqual(picked(page.click(toward(page, 'top-1', 'outer', 'side', -50))), [entry('AB12-6', 'top-1', 'outer')]);
  // Under an RX above the radiator, the free ring under it shows round it and takes the click there.
  assert.deepEqual(picked(page.click(toward(page, 'top-3', 'inner', 'up', 35))), [entry('AB12-6', 'top-3', 'inner')]);
  // From the corner, where the two stand apart, each is clicked where it is drawn, as before.
  page.view('corner');
  assert.deepEqual(picked(page.click(spot(page, 'top-1', 'outer').toArray())), [entry('AB12-6', 'top-1', 'outer')]);
  assert.deepEqual(picked(page.click(spot(page, 'top-1', 'inner').toArray())), [entry('AB12-6', 'top-1', 'inner')]);
  assert.deepEqual(picked(page.click(spot(page, 'top-2', 'outer').toArray())), [entry('AB12-6', 'top-2', 'outer')]);
  assert.deepEqual(picked(page.click(middleOf(page, 'AB12-5'))), chosen('AB12-5'));
});

test('seen from the top, the names at a place with a radiator never print over each other; seen from aside each stands in its own middle', async () => {
  for (const answer of [mixed, viewerAnswer(WHOLE_TOP)]) {
    const page = await openPage(answer);
    // A place's two names, each with the middle of what it names: its ring's, or its device's.
    const named = (drawn, name) => {
      const devices = page.machine.map.devices.filter(d => d.place === name);
      const middles = new Map([[name, spot(page, name, 'outer')], [`${name} inner`, spot(page, name, 'inner')],
        ...devices.map(d => [d.name, new T.Vector3(...middleOf(page, d.name))])]);
      const names = drawn.filter(mark => middles.has(mark.text)).map(mark => ({...mark, middle: middles.get(mark.text)}));
      assert.equal(names.length, 2, `${name}: two names, its outer one's and its inner one's (${names.map(mark => mark.text)})`);
      return names;
    };
    page.view('top');
    for (const name of ['top-1', 'top-2', 'top-3']) {
      const names = named(page.labels(), name);
      assert.ok(!overlap(...names), `${name}: ${names.map(mark => mark.text).join(' and ')} print over each other`);
    }
    // From the corner, where the page opens, the two stand apart, and each name in its own middle.
    page.view('corner');
    for (const name of ['top-1', 'top-2', 'top-3']) {
      for (const mark of named(page.labels(), name)) assert.ok(mark.at.distanceTo(mark.middle) < 1e-6, `${name}: ${mark.text} stands in its middle`);
    }
  }
});

test('a whole top, seen from the top: each fan is chosen where it shows', async () => {
  const page = await openPage(viewerAnswer(WHOLE_TOP));
  page.choose('AB12-13');
  page.view('top');
  for (const [outer, inner, name] of [['AB12-4', 'AB12-6', 'top-1'], ['AB12-7', 'AB12-5', 'top-2'], ['AB12-2', 'AB12-3', 'top-3']]) {
    assert.deepEqual(picked(page.click(middleOf(page, outer))), chosen(outer), `${name}: the RX above the radiator, drawn in front`);
    assert.deepEqual(picked(page.click(toward(page, name, 'inner', 'up', 45))), chosen(inner), `${name}: the LX under it, round the RX`);
  }
});

test('a row of places this page has no words for is offered by its own name, and the cooler\'s places by none', async () => {
  const seven = await openPage(mixed);
  assert.deepEqual(seven.byId('deep').children.map(button => [button.textContent, button.getAttribute('aria-pressed')]),
    [['Front', 'false'], ['Top', 'true'], ['Back', 'false'], ['Board side', 'false']]);
  // A new kind of case with a row of its own beside the board (a made-up one, put into kinds.CASES).
  const places = {'side-1': [[0, 400, -90], [0, 0, -1]], 'side-2': [[0, 280, -90], [0, 0, -1]], 'top-1': [[0, 520, 0], [0, 1, 0]],
    cpu: [[-110, 390, -10], [0, 0, 1]], 'cpu-cap': [[-110, 390, 4], [0, 0, 1]]};
  const page = await openPage(viewerAnswer({}, {kind: 'made-up', places}));
  const buttons = page.byId('deep').children;
  assert.deepEqual(buttons.map(button => button.textContent), ['side', 'Top']);
  assert.match(buttons[0].title, /at the side:/);
  const inner = () => page.page.scene.getObjectsByProperty('isMesh', true).filter(o => o.userData.layer === 'inner' && o.geometry.type === 'TorusGeometry')
    .map(o => o.userData.place).sort();
  assert.deepEqual(inner(), ['top-1']);
  buttons[0].dispatch('click');
  assert.deepEqual(inner(), ['side-1', 'side-2', 'top-1']);
  // A case the page has no drawing of stands in the plain box, its rings where its own places are.
  assert.deepEqual(caseDrawn(page), ['A plain case']);
  assert.deepEqual(caseDrawn(seven), ['Corsair 7000D AIRFLOW']);
});

// ---- a PC in a case nobody has drawn: the plain case ------------------------------------------
// The page's three groups, in the order it adds them: the case, the rings, the placed devices.
const groups = page => page.page.scene.children.filter(object => object.isGroup);
const caseDrawn = page => groups(page)[0].children.map(object => object.name);
const ringsDrawn = page => page.page.scene.getObjectsByProperty('isMesh', true).filter(o => o.geometry.type === 'TorusGeometry' && o.userData.place)
  .map(o => `${o.userData.place}${o.userData.layer === 'inner' ? ' inner' : ''}`);
const PLAIN_PLACES = ['front', 'top', 'rear', 'bottom', 'glass', 'tray'].flatMap(row => [1, 2, 3, 4].slice(0, row === 'rear' ? 2 : 4).map(n => `${row}-${n}`));
// A fan on each of four sides, the floor and the glass side among them.
const PLAIN_FANS = {'AB12-3': ['front-2', 'in', 0, 'outer'], 'AB12-5': ['bottom-2', 'in', 0, 'outer'], 'AB12-13': ['glass-2', 'out', 0, 'outer'],
  '34CD-1': ['tray-2', 'in', 135, 'outer']};
// A point in a place's ring a little off its middle (a ring's disc is a fan of triangles about its
// middle, and a click on that very point can fall between them all).
const inRing = (page, place, layer = 'outer') => toward(page, place, layer, 'up', 6);

test('a PC in the plain case stands in the plain box with a ring at every place, and its floor can be looked at from below', async () => {
  const page = await openPage(viewerAnswer({}, {kind: 'plain'}));
  assert.deepEqual(caseDrawn(page), ['A plain case']);
  assert.equal(page.byId('scene-error').textContent, '');
  assert.equal(page.byId('status').textContent, 'The other PC is on the line: 0 of 17 placed.');
  // A ring at each of its twenty-two places for a fan, the cooler's two, and a second one at the top's four, where a radiator most often is.
  assert.deepEqual(ringsDrawn(page).sort(), [...PLAIN_PLACES, 'cpu', 'cpu-cap', 'top-1 inner', 'top-2 inner', 'top-3 inner', 'top-4 inner'].sort());
  assert.deepEqual(page.byId('deep').children.map(button => [button.textContent, button.getAttribute('aria-pressed')]),
    [['Front', 'false'], ['Top', 'true'], ['Back', 'false'], ['Floor', 'false'], ['Glass side', 'false'], ['Board side', 'false']]);
  // Its floor has places: the view from below is offered. The 7000D has none there, and its page offers no view from below.
  assert.equal(page.byId('view-below').hidden, false);
  const seven = await openPage(mixed);
  assert.equal(seven.byId('view-below').hidden, true);
  assert.deepEqual(caseDrawn(seven), ['Corsair 7000D AIRFLOW']);
});

test('in the plain case a click takes what is drawn on top: a ring on the side looked at, a placed fan before any ring, the floor from below', async () => {
  const page = await openPage(viewerAnswer(PLAIN_FANS, {kind: 'plain'}));
  assert.equal(page.byId('status').textContent, 'The other PC is on the line: 4 of 17 placed.');
  page.choose('AB12-6');
  // Each side from its own view: the ring there takes the chosen fan.
  for (const [view, place] of [['glass', 'glass-1'], ['glass', 'glass-4'], ['tray', 'tray-1'], ['front', 'front-1'], ['back', 'rear-2'], ['corner', 'top-3']]) {
    page.view(view);
    assert.deepEqual(picked(page.click(inRing(page, place))), [entry('AB12-6', place, 'outer')], `${place} from the ${view}`);
  }
  // A placed fan is drawn over every ring: a click on it chooses it, on the glass side and on the floor alike.
  page.view('glass');
  assert.deepEqual(picked(page.click(middleOf(page, 'AB12-13'))), chosen('AB12-13'));
  page.choose('AB12-6');
  // From the top the top's rings lie over the floor's: a click there is the top's, the inner ring inside the outer one.
  page.view('top');
  assert.deepEqual(picked(page.click(inRing(page, 'top-2', 'inner'))), [entry('AB12-6', 'top-2', 'inner')]);
  assert.deepEqual(picked(page.click(toward(page, 'top-2', 'outer', 'up', 50))), [entry('AB12-6', 'top-2', 'outer')]);
  // From below the floor's rings are on top, each where it shows, and the fan on the floor is chosen where it shows.
  page.view('below');
  for (const place of ['bottom-1', 'bottom-3', 'bottom-4'])
    assert.deepEqual(picked(page.click(inRing(page, place))), [entry('AB12-6', place, 'outer')], `${place} from below`);
  assert.deepEqual(picked(page.click(middleOf(page, 'AB12-5'))), chosen('AB12-5'));
});

test('in the plain case the drawn fan never turns: its sign is the same whatever the turn and the facing of its entry', async () => {
  // Every mesh of the placed devices: what it is, its colour, and every number of where it is, how it
  // is turned and its shape.
  const sign = async entries => {
    const page = await openPage(viewerAnswer(entries, {kind: 'plain'}));
    page.frame();
    const drawn = [];
    groups(page)[2].traverse(object => {
      if (object.isMesh) drawn.push({what: `${object.geometry.type} ${object.material.color.getHexString()}`,
        numbers: [...object.position.toArray(), ...object.quaternion.toArray(), ...object.geometry.attributes.position.array]});
    });
    return drawn;
  };
  // To a hundredth of a millimetre: the viewer tells a light's place to a thousandth, and the sign's rim is
  // drawn a little outside its furthest light, so its size wavers by under a thousandth with the turn.
  const most = (one, other) => one.reduce((far, n, i) => Math.max(far, Math.abs(n - other[i])), 0);
  for (const [device, place] of [['AB12-3', 'bottom-2'], ['AB12-1', 'glass-3'], ['34CD-1', 'tray-1'], ['AB12-2', 'top-4'], ['34CD-13', 'cpu']]) {
    const still = await sign({[device]: [place, 'out', 0, 'outer']});
    assert.ok(still.length >= 5, `${device} in ${place} is drawn as a sign of ${still.length} pieces`);
    for (const [facing, turn] of [['in', 0], ['out', 90], ['in', 215]]) {
      const now = await sign({[device]: [place, facing, turn, 'outer']}), said = `${device} in ${place}, facing ${facing}, turned ${turn}`;
      assert.deepEqual(now.map(piece => [piece.what, piece.numbers.length]), still.map(piece => [piece.what, piece.numbers.length]), said);
      now.forEach((piece, i) => assert.ok(most(piece.numbers, still[i].numbers) < .01, `${said}: its ${piece.what} moved by ${most(piece.numbers, still[i].numbers)}`));
    }
  }
});

test('a case name nothing here knows draws the plain box and no ring, says so, and breaks nothing', async () => {
  const page = await openPage(viewerAnswer({'AB12-3': ['front-2', 'out', 0, 'outer']}, {kind: 'a-case-of-2031'}));
  assert.equal(page.machine.drawn, null);
  assert.deepEqual(caseDrawn(page), ['A plain case']);
  assert.equal(page.byId('scene-error').textContent, '');
  assert.equal(page.byId('status').textContent,
    'The other PC is in a case this PC knows no places of (a-case-of-2031): it is drawn as a plain box, and nothing can be placed in it.');
  assert.equal(page.byId('status').dataset.state, 'bad');
  assert.deepEqual(ringsDrawn(page), []);
  assert.deepEqual(page.byId('deep').children, []);
  assert.equal(page.byId('view-below').hidden, true);
  // Its devices are listed, none with a place; one can still be lit, and a click in the drawing places nothing.
  assert.equal(page.byId('devices').children.length, 17);
  assert.deepEqual(picked(page.choose('AB12-3')), chosen('AB12-3'));
  for (const view of ['corner', 'front', 'top', 'below']) {
    page.view(view);
    assert.deepEqual(page.click([0, 300, 0]), [], `a click in the middle, from the ${view}`);
  }
  // A map that names no case at all: nothing is drawn.
  const none = await openPage(viewerAnswer({}, {kind: ''}));
  assert.deepEqual(caseDrawn(none), []);
  assert.equal(none.byId('status').textContent, 'The map of the other PC does not say which case it is in.');
});

// ---- the PC the page runs on: its own hubs ----------------------------------------------------
// Two of its fans placed, as its own map has them.
const OWN_FANS = {'C0DE-1': ['front-2', 'out', 135, 'outer'], 'C0DE-2': ['top-1', 'in', 0, 'outer']};
// Every order the page sent is one the contract takes as it is (map_order.parse, as the viewer reads it).
const contractTakes = orders => JSON.parse(execFileSync('python3', ['-c', `
import json, sys
from ledlab import map_order
print(json.dumps([map_order.parse(json.dumps(order).encode(), own=True) == order for order in json.loads(sys.argv[1])]))
`, JSON.stringify(orders)], {cwd: root, encoding: 'utf8'}));
const press = (page, id) => {page.byId(id).dispatch('click'); return page.sent.splice(0);};

test('a PC on its own with hubs: its own devices are listed alone and mapped by the same clicks, every order for the machine own', async () => {
  const page = await openPage(viewerAnswer({}, {own: {kind: 'plain'}, slave: false})), all = [];
  assert.deepEqual([Object.keys(page.answer).sort(), page.answer.machines, page.answer.own.machine], [['machines', 'own'], [], 'own']);
  // The page says which PC it maps, in every place it named the other one, and offers no choice where there is one PC.
  assert.deepEqual(['heading', 'steps-pc', 'has'].map(id => page.byId(id).textContent), ['Map this PC\'s lights', 'this PC', 'What is on this PC\'s fan hubs']);
  assert.equal(page.doc.title, 'Map this PC\'s lights');
  assert.deepEqual([page.byId('machines').hidden, page.byId('machines').children.length], [true, 0]);
  assert.deepEqual([page.byId('status').textContent, page.byId('status').dataset.state], ['This PC\'s fan hub is held: 0 of 5 placed.', 'ok']);
  assert.deepEqual(caseDrawn(page), ['A plain case']);
  assert.equal(page.byId('devices').children.length, 5);
  // A click on a row lights that device alone on this PC; a click on a ring puts it there, turned as one screwed on upright.
  const chose = page.choose('C0DE-1'); all.push(...chose);
  assert.deepEqual(chose, [{machine: 'own', order: 'test', picture: 'split', device: 'C0DE-1', minutes: 10}]);
  assert.equal(page.byId('match').textContent, 'It is lit on this PC now. Click the ring where you see it.');
  page.view('front');
  const put = page.click(inRing(page, 'front-2')); all.push(...put);
  assert.deepEqual(put, [{machine: 'own', order: 'entry', device: 'C0DE-1', place: 'front-2', facing: page.machine.drawn.places['front-2'].clockwise, turn: 135, layer: 'outer'}]);
  // The same rules: of a place's two rings the inner one is inside the outer one; the cooler and its cap each go to the one place they have.
  page.view('top');
  assert.deepEqual(picked(page.click(inRing(page, 'top-2', 'inner'))), [{machine: 'own', order: 'entry', device: 'C0DE-1', place: 'top-2', layer: 'inner'}]);
  assert.deepEqual(picked(page.click(toward(page, 'top-2', 'outer', 'up', 50))), [{machine: 'own', order: 'entry', device: 'C0DE-1', place: 'top-2', layer: 'outer'}]);
  all.push(...page.choose('C0DE-14'));
  page.view('glass');
  const capped = page.click(inRing(page, 'cpu')); all.push(...capped);
  assert.deepEqual(picked(capped), [{machine: 'own', order: 'entry', device: 'C0DE-14', place: 'cpu-cap', layer: 'outer'}], 'a click on the cooler\'s ring with its cap chosen puts the cap into the cap\'s own place');
  // Every fan lit, and back to the theme: this PC's own, both.
  const [on] = press(page, 'all-on'), [off] = press(page, 'all-off'); all.push(on, off);
  assert.deepEqual([on, off], [{machine: 'own', order: 'test', picture: 'split', device: '', minutes: 10}, {machine: 'own', order: 'test', picture: 'off', device: '', minutes: 1}]);
  assert.deepEqual(contractTakes(all), all.map(() => true));
  assert.ok(all.every(order => order.machine === 'own'), 'no order of this page names a slave');
});

test('a placed device of this PC is turned, turned over, said and taken out by the page\'s buttons, and the drawn fan never turns', async () => {
  const page = await openPage(viewerAnswer({}, {own: {kind: 'plain', entries: OWN_FANS}, slave: false})), all = [];
  assert.equal(page.byId('status').textContent, 'This PC\'s fan hub is held: 2 of 5 placed.');
  page.view('front');
  // A click on the drawn fan chooses it, as a click on its row does.
  const chose = page.click(middleOf(page, 'C0DE-1')); all.push(...chose);
  assert.deepEqual(chose, [{machine: 'own', order: 'test', picture: 'split', device: 'C0DE-1', minutes: 10}]);
  const entry = {machine: 'own', order: 'entry', device: 'C0DE-1', place: 'front-2', facing: 'out', turn: 135, layer: 'outer'};
  // Turn: one light on, the entry's turn alone; the other button the other way; the tail's button the other facing and the turn as it is.
  const [right] = press(page, 'turn-right'), [left] = press(page, 'turn-left'), [flipped] = press(page, 'flip'); all.push(right, left, flipped);
  assert.deepEqual([{...right, turn: 0}, {...left, turn: 0}], [{...entry, turn: 0}, {...entry, turn: 0}]);
  assert.deepEqual([right.turn, left.turn].sort((a, b) => a - b), [105, 165], 'a QX\'s ring has twelve lights: thirty degrees a light, either way');
  assert.deepEqual(flipped, {...entry, facing: 'in'});
  // Its owner's words: which way it blows, how big it is; the other layer; and out of its place.
  const blows = press(page, 'intake'), [layer] = press(page, 'layer'), [gone] = press(page, 'forget'); all.push(...blows, layer, gone);
  assert.deepEqual(blows, [{machine: 'own', order: 'air', device: 'C0DE-1', air: 'intake'}]);
  assert.deepEqual([layer, gone], [{...entry, layer: 'inner'}, {machine: 'own', order: 'forget', device: 'C0DE-1'}]);
  page.doc.querySelectorAll('[data-size]').find(button => button.dataset.size === '140').dispatch('click');
  const [size] = page.sent.splice(0); all.push(size);
  assert.deepEqual(size, {machine: 'own', order: 'size', device: 'C0DE-1', size: 140});
  assert.deepEqual(contractTakes(all), all.map(() => true));
  // The drawn fan is a sign that stands still: the same pieces at the same places whatever its entry's turn and facing.
  const sign = async entries => {
    const other = await openPage(viewerAnswer({}, {own: {kind: 'plain', entries}, slave: false}));
    other.frame();
    const drawn = [];
    groups(other)[2].traverse(object => {
      if (object.isMesh) drawn.push({what: `${object.geometry.type} ${object.material.color.getHexString()}`, numbers: [...object.position.toArray(), ...object.quaternion.toArray(), ...object.geometry.attributes.position.array]});
    });
    return drawn;
  };
  const still = await sign({'C0DE-1': ['front-2', 'out', 135, 'outer']}), turned = await sign({'C0DE-1': ['front-2', 'in', 15, 'outer']});
  assert.deepEqual(turned.map(piece => [piece.what, piece.numbers.length]), still.map(piece => [piece.what, piece.numbers.length]));
  assert.ok(turned.every((piece, i) => piece.numbers.every((n, k) => Math.abs(n - still[i].numbers[k]) < .01)), 'no piece of the sign moved');
});

test('a master with hubs of its own and a slave maps either: two buttons say which, and each order names the PC it is for', async () => {
  const page = await openPage(viewerAnswer(WHOLE_TOP, {own: {kind: 'plain', entries: OWN_FANS}}));
  const buttons = () => page.byId('machines').children.map(button => [button.textContent, button.getAttribute('aria-pressed')]);
  // It opens on the PC it runs on.
  assert.deepEqual([page.byId('machines').hidden, buttons()], [false, [['This PC', 'true'], ['The other PC', 'false']]]);
  assert.deepEqual([page.byId('heading').textContent, caseDrawn(page), page.byId('devices').children.length], ['Map this PC\'s lights', ['A plain case'], 5]);
  assert.deepEqual(page.choose('C0DE-2'), [{machine: 'own', order: 'test', picture: 'split', device: 'C0DE-2', minutes: 10}]);
  // The other PC: its own case, its own devices, and orders for its number, as where there is no choice.
  page.byId('machines').children[1].dispatch('click');
  assert.deepEqual(buttons(), [['This PC', 'false'], ['The other PC', 'true']]);
  assert.deepEqual(['heading', 'steps-pc', 'has', 'status'].map(id => page.byId(id).textContent),
    ['Map the other PC\'s lights', 'the other PC', 'What the other PC has', 'The other PC is on the line: 6 of 17 placed.']);
  assert.deepEqual([caseDrawn(page), page.byId('devices').children.length, page.byId('chosen').textContent], [['Corsair 7000D AIRFLOW'], 17, 'None yet: click one below.']);
  assert.deepEqual(page.choose('AB12-13'), [{machine: '1', order: 'test', picture: 'split', device: 'AB12-13', minutes: 10}]);
  page.view('front');
  const slave = page.answer.machines[0], at = new T.Vector3(...slave.drawn.places['front-1'].at).addScaledVector(new T.Vector3(...slave.drawn.places['front-1'].up), 6).toArray();
  assert.deepEqual(picked(page.click(at)), [{machine: '1', order: 'entry', device: 'AB12-13', place: 'front-1', layer: 'outer'}]);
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
  assert.deepEqual(shown(), ['not placed yet', 'not placed yet', 'This PC\'s fan hub is held: 0 of 5 placed.', []]);
  // The app's next word is another one than the click's (a typed command got there first, and placed a second fan): that is what shows.
  await page.look(viewerAnswer({}, {own: {kind: 'plain', entries: {'C0DE-1': ['top-1', 'in', 90, 'outer'], 'C0DE-2': ['rear-1', 'out', 0, 'outer']}}, slave: false}));
  assert.deepEqual(shown(), ['top-1, 90°, intake or exhaust: not said, 120 mm', 'rear-1, 0°, intake or exhaust: not said, 120 mm', 'This PC\'s fan hub is held: 2 of 5 placed.', ['C0DE-1', 'C0DE-2']]);
  // The app says the map is empty again: so does the page, whatever it once sent and once showed.
  await page.look(viewerAnswer({}, {own: {kind: 'plain'}, slave: false}));
  assert.deepEqual(shown(), ['not placed yet', 'not placed yet', 'This PC\'s fan hub is held: 0 of 5 placed.', []]);
  // The app lets its hub go, and then says nothing: the page says each, and keeps no device of its own memory.
  await page.look(viewerAnswer({}, {own: {kind: 'plain', live: false}, slave: false}));
  assert.deepEqual([page.byId('status').textContent, page.byId('devices').children.length], ['The lighting app does not hold this PC\'s fan hub right now.', 5]);
  await page.look(viewerAnswer({}, {own: null, slave: false}));
  assert.deepEqual([page.byId('heading').textContent, page.byId('status').dataset.state, page.byId('devices').children.length, names()], ['Map this PC\'s lights', 'bad', 0, []]);
  assert.deepEqual(page.sent.splice(0), [], 'a look sends no order');
});

test('a click\'s second order goes to the PC the click was for, though the other PC is chosen before the first is answered', async () => {
  const page = await openPage(viewerAnswer(WHOLE_TOP, {own: {kind: 'plain', entries: OWN_FANS}}));
  page.view('front');
  page.click(middleOf(page, 'C0DE-1'));
  // Exhaust, for a fan that faces out: its owner's word first and, once that is answered, its facing for the lights.
  assert.deepEqual(press(page, 'exhaust'), [{machine: 'own', order: 'air', device: 'C0DE-1', air: 'exhaust'}]);
  page.byId('machines').children[1].dispatch('click');            // the other PC is chosen before the answer is back
  assert.equal(page.byId('heading').textContent, 'Map the other PC\'s lights');
  for (let turn = 0; turn < 5; turn++) await new Promise(done => setImmediate(done));
  assert.deepEqual(page.sent.splice(0), [{machine: 'own', order: 'entry', device: 'C0DE-1', place: 'front-2', facing: 'in', turn: 135, layer: 'outer'}]);
  // ... and the other PC's page is as it was: no order of its own, its own status.
  assert.equal(page.byId('status').textContent, 'The other PC is on the line: 6 of 17 placed.');
  assert.deepEqual(page.choose('AB12-13'), [{machine: '1', order: 'test', picture: 'split', device: 'AB12-13', minutes: 10}]);
  // The buttons show the PC as the newest look has it: after a look that placed a fan of this PC's, choosing this PC shows it placed.
  await page.look(viewerAnswer(WHOLE_TOP, {own: {kind: 'plain', entries: {...OWN_FANS, 'C0DE-3': ['rear-1', 'out', 0, 'outer']}}}));
  page.byId('machines').children[0].dispatch('click');
  assert.deepEqual([page.byId('heading').textContent, page.byId('status').textContent], ['Map this PC\'s lights', 'This PC\'s fan hub is held: 3 of 5 placed.']);
});

test('this PC\'s own 7000D is drawn as a case alone, with no power supply its map does not name; the other PC\'s is drawn as it was', async () => {
  // (the power supply is the one part of the case's drawing with a name of its own: counted by that name)
  const supplies = page => groups(page)[0].children.reduce((count, drawn) => count + drawn.children.filter(part => part.name === 'Corsair HX1200i SHIFT').length, 0);
  const page = await openPage(viewerAnswer(WHOLE_TOP, {own: {kind: '7000d', entries: OWN_FANS}}));
  assert.deepEqual([page.byId('heading').textContent, caseDrawn(page), supplies(page)], ['Map this PC\'s lights', ['Corsair 7000D AIRFLOW'], 0]);
  page.byId('machines').children[1].dispatch('click');
  assert.deepEqual([page.byId('heading').textContent, caseDrawn(page), supplies(page)], ['Map the other PC\'s lights', ['Corsair 7000D AIRFLOW'], 1]);
  page.byId('machines').children[0].dispatch('click');
  assert.deepEqual([caseDrawn(page), supplies(page)], [['Corsair 7000D AIRFLOW'], 0]);
  // A master with no hubs of its own draws its slave's case with its power supply.
  const plain = await openPage(viewerAnswer(WHOLE_TOP));
  assert.deepEqual([caseDrawn(plain), supplies(plain)], [['Corsair 7000D AIRFLOW'], 1]);
});

test('what stands between a person and this PC\'s map is said in the page\'s status, and a PC with no hubs of its own sees the page as it was', async () => {
  const status = async answer => {const page = await openPage(answer); return [page.byId('heading').textContent, page.byId('status').textContent, page.byId('status').dataset.state, page.byId('devices').children.length];};
  // The app does not say (it is down, or was started before the config named hubs), and no slave is paired.
  assert.deepEqual(await status(viewerAnswer({}, {own: null, slave: false})), ['Map this PC\'s lights',
    'The lighting app does not say what is on this PC\'s fan hubs. Is it running, and was it started after this PC\'s config named hubs?', 'bad', 0]);
  // It has looked at no hub yet; it does not hold the hub; its map names no case.
  assert.deepEqual((await status(viewerAnswer({}, {own: {found: null, live: false}, slave: false}))).slice(1),
    ['The lighting app has not looked at a fan hub of this PC yet: none is plugged in, or another program has it.', 'bad', 0]);
  assert.deepEqual((await status(viewerAnswer({}, {own: {kind: 'plain', live: false}, slave: false}))).slice(1), ['The lighting app does not hold this PC\'s fan hub right now.', 'bad', 5]);
  const caseless = await openPage(viewerAnswer({}, {own: {kind: ''}, slave: false}));
  assert.deepEqual([caseless.byId('status').textContent, caseDrawn(caseless), caseless.byId('devices').children.length],
    ['This PC\'s map does not say which case it is in. Say it on this PC first: python3 -m ledlab.machine case NAME.', [], 5]);
  assert.deepEqual(caseless.choose('C0DE-1'), [{machine: 'own', order: 'test', picture: 'split', device: 'C0DE-1', minutes: 10}], 'a device can still be lit alone');
  // The app does not say, and a slave is paired: the slave is mapped, as on any master.
  assert.deepEqual((await status(viewerAnswer({}, {own: null}))).slice(0, 2), ['Map the other PC\'s lights', 'The other PC is on the line: 0 of 17 placed.']);
  // A PC with no hubs of its own: the viewer says no `own`, and the page speaks of the other PC alone, word for word.
  const plain = await openPage(viewerAnswer({}));
  assert.deepEqual([Object.keys(plain.answer), plain.byId('machines').hidden, plain.byId('machines').children.length], [['machines'], true, 0]);
  assert.deepEqual(['heading', 'steps-pc', 'has', 'status'].map(id => plain.byId(id).textContent),
    ['Map the other PC\'s lights', 'the other PC', 'What the other PC has', 'The other PC is on the line: 0 of 17 placed.']);
  assert.equal(plain.doc.title, 'Map the other PC\'s lights');
  assert.deepEqual(plain.choose('AB12-3'), [{machine: '1', order: 'test', picture: 'split', device: 'AB12-3', minutes: 10}]);
  // ... and those words are the ones the page's own file has, so a page whose script has not run yet says the same.
  const html = readFileSync(new URL('machine-map.html', ledlab), 'utf8');
  for (const words of ['<h1 id="heading">Map the other PC\'s lights</h1>', '<span id="steps-pc">the other PC</span>', '<h2 id="has">What the other PC has</h2>',
    '<title>Map the other PC\'s lights</title>', '<span id="machines" class="group" hidden']) assert.ok(html.includes(words), words);
  const none = await openPage({machines: []});
  assert.equal(none.byId('status').textContent, 'No other PC is paired with this one, or the lighting app is not running.');
});
