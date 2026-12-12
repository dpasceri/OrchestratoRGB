// The mapper: where each of a slave PC's lit devices sits, said by the person who
// sees them (docs/MULTI_MACHINE.md, "The map over the line").
//
// One device is chosen here
// and shows, on the other PC, one white light on its outer ring with a short
// green tail beside it; the rest go dark. The person clicks the place they see
// it in. The drawn fan never turns: a line straight up, the white light at the
// bottom, the tail on the glass side. "Turn the lights" turns the real fan's
// lights, and the person presses until the real one looks like the drawn one.
// The tail says which way round the fan is: if it is on the wrong side, one
// button moves it across and leaves the white light where it is.
//
// This page decides nothing about where a light is. The slave's map and the
// drawn lights come from GET /api/machines: each light's place is worked out by
// the viewer with the code a look will use (machine.lights). The drawn fan is the
// picture a right entry gives on the real one (machine.split_colour), drawn as a
// sign that no entry changes. What the person does goes out
// as one order at a time (POST /api/map, map_order.py): light this one, this one
// sits there turned so, take this one out. The slave does it and tells its whole
// map back, and only then does the list change: what is shown is what the
// other PC holds, never what this page hoped for. A fan's size is the one word
// that stays on this PC: the viewer keeps it for the 3D view and tells it back.
//
// It works only in a browser on the master itself: the viewer takes an order
// from no one else (fan_map.py, mapper_request). No key press is read but this
// page's own shortcuts while it has the focus (arrows, F), and none is sent.
//
// The PC it runs on, the same way. Where that PC has devices on a map of its
// own, however each is plugged in (its own fan hubs, fans on a plug of its
// board's light chip: a part of parts.MAPPED), GET /api/machines also says
// `own`: its own map, in a slave's shape, as the app reads it from the map's
// file. The page lists those devices and maps them by the same clicks, pictures
// and rules, with the machine `own` in each order; the app does such an order
// on this PC's own map, with the code that does a typed command, and it goes on
// no line. With a slave as well, two buttons say which PC is mapped; a PC with
// no map of its own maps its slave alone.
import * as T from 'three';
import { OrbitControls } from './three/OrbitControls.js';
import { createCase7000D } from './case-7000d.js';
import { createCasePlain } from './case-plain.js';

const $ = id => document.getElementById(id);
// The kinds of case this page has a drawing of. A slave in any other is drawn
// in the plain box (case-plain.js): the `plain` case, which is that box, and a
// case nobody has drawn here, whose rings then stand where the viewer says its
// places are, in or out of the box. A name the viewer has no places for gets
// the box and no rings, and the status line says so.
const CASES = {'7000d': createCase7000D};
const caseMaker = kind => Object.hasOwn(CASES, kind) ? CASES[kind] : createCasePlain;
// This PC's own case is drawn as a case alone, as the 3D page draws it (case-second-pc.js, createOwnPC): its map
// names no power supply, and the cable cover would stand in front of fans beside the board. The other PC's is
// drawn as its case's module makes it by default, with its power supply.
const CASE_ALONE = {supply: false, cableCover: false};
const KINDS = {qx: 'QX fan', lx: 'LX fan', rx: 'RX fan', titan: 'TITAN cooler', cap: "the cooler's screen cap",
  fan120: 'plain fan', fan140: 'plain fan', fan200: 'plain fan', other: 'device'};
// The cooler and its screen cap sit one on the other, and each has the one place it can be in: a
// click on either of the two rings there, or on the other of the pair, puts the chosen one into its own.
const HOME = {titan: 'cpu', cap: 'cpu-cap'};
// How big a place's ring is drawn: a fan's, the cooler's head, and its screen cap inside that. Of
// two fans with a radiator between them the inner one's ring is drawn inside the outer one's, as the
// cap's is inside the cooler's: seen from outside the case the two lie one on the other, and so both
// show and each takes a click inside it.
const ringSize = (place, layer) => place === 'cpu' ? 40 : place === 'cpu-cap' ? 30 : layer === 'inner' ? 40 : 58;
// How far beside its place a name moves when it cannot stand in the middle (standBeside), toward
// the place's side: past the rim of any fan there.
const BESIDE = 84;
const TEST_MINUTES = 10, LOOK_MS = 1000, SOON_MS = 180;
const ERRORS = {refused: 'That was not something the other PC can be told.', busy: 'Too fast: try again in a moment.',
  unavailable: 'The other PC cannot be reached right now.'};
// This PC itself among the machines: what its orders name it by (map_order.py), and the page's words for it.
const OWN = 'own';
const OWN_ERRORS = {refused: 'That is not something this PC\'s map can take.', busy: ERRORS.busy,
  unavailable: 'The lighting app does not light this PC\'s mapped devices right now.'};
const WORDS = {
  other: {heading: 'Map the other PC\'s lights', pc: 'the other PC', has: 'What the other PC has',
    label: 'The other PC\'s case with a ring at every place a fan can sit. Choose a device in the list, then click the ring where it sits.'},
  own: {heading: 'Map this PC\'s lights', pc: 'this PC', has: 'What this PC\'s map has',
    label: 'This PC\'s case with a ring at every place a fan can sit. Choose a device in the list, then click the ring where it sits.'}};
// A word on a kind's lights, said under what to look for while the chosen one is in a place: `bottom`
// is where its white light goes, in the place's words (bottomWords). A QX screwed on square has no
// light there: the two nearest stand 15° either side of the line (kinds.py: its first light at 135°,
// one every 30°), and the white one is the one of the two on its tail's side (machine.split_colour).
const TIPS = {qx: bottom => `On a QX no light is exactly ${bottom}: the white one should be the one just off the line, on the green tail's side.`};

// ---- the scene --------------------------------------------------------------------
const viewport = $('viewport');
let renderer;
try {
  renderer = new T.WebGLRenderer({antialias: true});
} catch (error) {
  $('scene-error').textContent = 'This browser could not start the 3D view.';
  throw error;
}
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.outputColorSpace = T.SRGBColorSpace;
const canvas = renderer.domElement; canvas.tabIndex = 0;
canvas.setAttribute('aria-label', WORDS.other.label);
viewport.prepend(canvas);
const scene = new T.Scene(); scene.background = new T.Color(0x000000);
const camera = new T.PerspectiveCamera(36, 1, 10, 20000);
const controls = new OrbitControls(camera, canvas);
Object.assign(controls, {enableDamping: true, dampingFactor: .12, minDistance: 250, maxDistance: 5000});
scene.add(new T.HemisphereLight(0xdfe8f0, 0x20242a, 1.6));
const key = new T.DirectionalLight(0xffffff, 2.2); key.position.set(700, 1200, 900); scene.add(key);
const fill = new T.DirectionalLight(0xbfd4e6, 1.1); fill.position.set(-900, 500, -700); scene.add(fill);
// What is drawn: the case (its own drawing, or the plain box), a ring at every place, the placed devices.
const caseRoot = new T.Group(), ringRoot = new T.Group(), deviceRoot = new T.Group();
scene.add(caseRoot, ringRoot, deviceRoot);
let dirty = true;
const redraw = () => {dirty = true;};
controls.addEventListener('change', redraw);
// (`below` looks up at the floor: its button shows only for a case that has places there, showRows.)
const VIEWS = {corner: [.62, .34, .7], front: [1, .12, 0], glass: [0, .12, 1], top: [.02, 1, .12], back: [-1, .12, 0], tray: [0, .12, -1], below: [.02, -1, .12]};
const MIDDLE = new T.Vector3(0, 300, 0);
function setView(name) {
  const from = new T.Vector3(...VIEWS[name]).normalize();
  controls.target.copy(MIDDLE); camera.position.copy(MIDDLE).addScaledVector(from, 1320); controls.update();
  document.querySelectorAll('[data-view]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.view === name)));
  redraw();
}
document.querySelectorAll('[data-view]').forEach(b => b.addEventListener('click', () => setView(b.dataset.view)));
controls.addEventListener('start', () => document.querySelectorAll('[data-view]').forEach(b => b.setAttribute('aria-pressed', 'false')));
$('case-toggle').addEventListener('click', () => {
  caseRoot.visible = !caseRoot.visible; $('case-toggle').setAttribute('aria-pressed', String(caseRoot.visible)); redraw();
});
function resize() {
  const w = viewport.clientWidth, h = viewport.clientHeight;
  if (!w || !h) return;
  camera.aspect = w / h; camera.updateProjectionMatrix(); renderer.setSize(w, h, false); redraw();
}
new ResizeObserver(resize).observe(viewport);
// A free place that looks away from where the camera stands is drawn faint, so
// the places on the side being looked at stand out; turn the case and they swap.
const toCamera = new T.Vector3();
function fadeFarSides() {
  for (const mark of ringRoot.children) {
    const {at, out, rest} = mark.userData;
    if (!out) continue;
    const near = toCamera.copy(camera.position).sub(at).normalize().dot(out) > .12;
    mark.traverse(o => {if (o.material) o.material.opacity = (o.userData.rest ?? rest) * (near ? 1 : .22);});
  }
}
// Where a place shows two, one behind the other, the name of the one whose name does not stand in
// the middle (showScene) moves beside the place as the place is seen along its way out, as the top's
// are from the top: there the two names would print over each other. Seen from aside the two stand
// apart, and so do their names, each in its own middle.
let besides = [];
function standBeside() {
  for (const text of besides) {
    const {middle, out, side} = text.userData.beside;
    const along = Math.abs(toCamera.copy(camera.position).sub(middle).normalize().dot(out));
    text.position.copy(middle).addScaledVector(side, BESIDE * Math.min(1, Math.max(0, (along - .75) / .2)));
  }
}
renderer.setAnimationLoop(() => {
  controls.update();
  if (dirty) {dirty = false; fadeFarSides(); standBeside(); renderer.render(scene, camera);}
});

// ---- small drawing helpers ----------------------------------------------------------
// Everything of the map is drawn over the case, never hidden by it: a place
// behind the steel is as plain to see and to click as one behind the glass.
const over = material => Object.assign(material, {depthTest: false, depthWrite: false, transparent: true});
const UP = new T.Vector3(0, 0, 1);
const facing = (object, out) => object.quaternion.setFromUnitVectors(UP, new T.Vector3(...out).normalize());
function label(text, colour = '#9aa4ad') {
  const c = document.createElement('canvas'); c.width = 256; c.height = 64;
  const ctx = c.getContext('2d'); ctx.font = '600 34px ui-monospace, Consolas, monospace'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  ctx.fillStyle = colour; ctx.fillText(text, 128, 34);
  const texture = new T.CanvasTexture(c); texture.colorSpace = T.SRGBColorSpace;
  const sprite = new T.Sprite(over(new T.SpriteMaterial({map: texture})));
  sprite.scale.set(92, 23, 1); sprite.renderOrder = 6; sprite.raycast = () => {};
  return sprite;
}
// Turned so that its own x is the place's side, its y the place's up, and it lies in the fan's plane.
function upright(object, place) {
  const side = new T.Vector3(...place.side), up = new T.Vector3(...place.up);
  object.quaternion.setFromRotationMatrix(new T.Matrix4().makeBasis(side, up, new T.Vector3().crossVectors(side, up)));
  return object;
}
// The words for where a place's bottom and side are, for someone who looks at the real case.
const bottomWords = place => place.up[1] ? 'at the bottom' : 'toward the back of the case';
const sideWords = place => place.side[2] ? 'on the glass side' : 'toward the front of the case';
// What the person is to look for. A fan and the cooler's cap: the white light at the bottom, its
// tail on the place's side. The cooler: its lights shine through its side wall and run together,
// so its side is half green and half white, and the two are to meet half way up. The viewer says
// which (`mark`, `meet`).
const lookFor = (d, place) => sortOf(d).meet
  ? `Press Turn until the real one's side ${sideWords(place).replace('on the glass side', 'toward the glass')} glows green in its upper half and white in its lower half, the two meeting half way up, as on the drawn one.`
  : `Press Turn until the real one's white light is ${bottomWords(place)}. Its green tail should then be ${sideWords(place)}, as on the drawn one.`;
function empty(group) {
  for (const child of [...group.children]) {
    group.remove(child);
    child.traverse(o => {o.geometry?.dispose(); if (o.material) {o.material.map?.dispose(); o.material.dispose();}});
  }
}

// ---- what the other PC told ---------------------------------------------------------
let machine = null, chosen = null, drawnCase = null, drawnKey = '', soonUntil = 0, lastError = '';
// The PCs that can be mapped from here: this one, where it has devices on a map of its own (`ownHere`: the viewer says
// `own`, even while the app does not say what they are), and the first of its slaves. One is mapped at a time:
// `picked` is the one the person chose, and `machine` the one that shows.
let machines = [], picked = null, ownHere = false;
const mine = () => machine?.machine === OWN;
// Whether the page speaks of this PC: it shows, or nothing shows on a PC that has a map of its own and the person
// did not choose the other PC (while the viewer does not answer, the words stay those of the PC they chose).
const ownMeant = () => mine() || (!machine && ownHere && (picked ?? OWN) === OWN);
const words = () => WORDS[ownMeant() ? 'own' : 'other'];
// The rows of places where two fans sit one behind the other with a radiator between them:
// only there is a second ring drawn at each place: a second ring behind every placed fan would
// show a radiator where there is none. A radiator is most often at the top, so that row
// starts chosen; the buttons say otherwise. This is only which rings the page offers: where
// a fan is (its layer) is in its entry, on the other PC.
const deep = new Set(['top']);
// The rows in words (the 7000D has the first four, the plain case all six); a row of a case that
// has none here goes by its own name. The cooler's two places hold one device each and have no
// inner one (the map refuses it): no row.
const ROWS = {front: 'Front', top: 'Top', rear: 'Back', tray: 'Board side', bottom: 'Floor', glass: 'Glass side'};
const rowOf = place => place.split('-')[0];
const ALONE = new Set(Object.values(HOME));
function showRows(places) {
  const rows = [...new Set(Object.keys(places ?? {}).filter(name => !ALONE.has(name)).map(rowOf))];
  $('deep').replaceChildren(...rows.map(row => {
    const button = document.createElement('button'), words = ROWS[row] ?? row;
    button.type = 'button'; button.textContent = words; button.setAttribute('aria-pressed', String(deep.has(row)));
    button.title = `A radiator with fans on both its sides is at the ${words.toLowerCase()}: draw a second ring at each place there`;
    button.addEventListener('click', () => {
      if (!deep.delete(row)) deep.add(row);
      button.setAttribute('aria-pressed', String(deep.has(row))); show();
    });
    return button;
  }));
  $('deep-label').hidden = !rows.length;
  // A case with places on its floor can be looked at from below: from every other side its top's or its
  // sides' rings lie over the floor's.
  $('view-below').hidden = !rows.includes('bottom');
}
const devicesOf = () => machine?.map?.devices ?? [];
const deviceBy = name => devicesOf().find(d => d.name === name) ?? null;
const placeOf = d => d.place && machine?.drawn?.places?.[d.place] ? d.place : null;     // a place this page can draw
// Where it sits, how it is turned, and for a fan which way it blows: intake or exhaust, as the
// owner said it with the two buttons, and nothing when they have not. That word is never worked
// out here, not even from the facing (which face each ring is said to be on and which way a
// normal fan's blades push): it is theirs to say, as in the twelve fans' editor (fan-map.html).
// A plain fan (kinds.PLAIN: one on a plug of a board's light chip) is a fan like any other.
const FANS = new Set(['qx', 'lx', 'rx', 'fan120', 'fan140', 'fan200']);
// And for a fan how big it is, as the viewer keeps it (the owner's word, 120 until they say otherwise). A
// plain fan's size is its kind's, said where it is plugged in (the config's chain): it has no buttons here.
const SIZED = new Set(['qx', 'lx', 'rx']);
const sizeWords = d => Number.isInteger(d.size) ? `, ${d.size} mm` : '';
const where = d => placeOf(d) ? `${d.place}${d.layer === 'inner' ? ' (inner)' : ''}, ${d.turn}°${FANS.has(d.kind) ? `, ${d.air ?? 'intake or exhaust: not said'}${sizeWords(d)}` : ''}` : 'not placed yet';
const sizeButtons = [...document.querySelectorAll('[data-size]')];

async function look() {
  try {
    const response = await fetch('/api/machines', {cache: 'no-store', signal: AbortSignal.timeout(3000)});
    const value = await response.json();
    ownHere = Boolean(value) && Object.hasOwn(value, 'own');
    machines = [value.own, value.machines?.[0]].filter(one => one && typeof one === 'object');
    machine = machines.find(one => one.machine === picked) ?? machines[0] ?? null;
  } catch (_) {
    machines = []; machine = null;
  }
  show();
}
// An order is for the PC that shows at the click (`to`). A click that sends two (say(): which way a fan blows,
// then its facing) hands the second the first's PC, so that choosing the other PC between the two cannot send it
// there; and an answer is said only while the PC it is of still shows.
async function order(fields, to = machine?.machine) {
  if (!to) return false;
  let answer;
  try {
    const response = await fetch('/api/map', {method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({machine: to, ...fields}), signal: AbortSignal.timeout(5000)});
    answer = await response.json();
  } catch (_) {
    answer = {ok: false, error: 'unavailable'};
  }
  soonUntil = performance.now() + 2500;       // look often for a moment: this PC does the order on its own copy of the map as it goes out
  if (machine && machine.machine !== to) return answer.ok === true;      // the other PC shows by now: its status is not this answer's
  const errors = to === OWN ? OWN_ERRORS : ERRORS;
  lastError = answer.ok === true ? '' : (errors[answer.error] ?? errors.unavailable);
  showStatus();
  return answer.ok === true;
}
(async function loop() {
  for (;;) {            // the other PC is never asked: what shows is this PC's own copy of its map
    await look();
    await new Promise(done => setTimeout(done, performance.now() < soonUntil ? SOON_MS : LOOK_MS));
  }
})();

// ---- showing it ---------------------------------------------------------------------
function showStatus() {
  const status = $('status');
  let text, state = 'bad';
  if (mine()) [text, state] = ownStatus();
  else if (!machine) text = ownMeant() ? 'The lighting app does not say what this PC\'s map has. Is it running, and was it started after this PC\'s config named what brings devices onto it (icue-link-hub for its own hubs, it8297-fans for fans on its board\'s plug)?'
    : 'No other PC is paired with this one, or the lighting app is not running.';
  else if (!machine.live) text = 'No line to the other PC right now. Is it on?';
  else if (!machine.map) text = 'This PC holds no map of the other PC yet.';
  else if (!machine.map.case) text = 'The map of the other PC does not say which case it is in.';
  else if (!machine.drawn) text = `The other PC is in a case this PC knows no places of (${machine.map.case}): it is drawn as a plain box, and nothing can be placed in it.`;
  else if (!machine.map.devices.length) text = 'The map of the other PC has no devices in it.';
  else {
    const placed = devicesOf().filter(d => d.lights && placeOf(d)).length, lit = devicesOf().filter(d => d.lights).length;
    text = `The other PC is on the line: ${placed} of ${lit} placed.`; state = 'ok';
  }
  if (lastError) {text = lastError; state = 'bad';}
  status.textContent = text; status.dataset.state = state;
}
// The same for this PC's own map: what stands between the person and a map, from what the app says of it.
function ownStatus() {
  if (!machine.map) return ['The lighting app has not said what is plugged into this PC yet: a hub it would take is not plugged in, or another program has it.', 'bad'];
  if (!machine.live) return ['The lighting app does not light this PC\'s mapped devices right now.', 'bad'];
  if (!machine.map.case) return ['This PC\'s map does not say which case it is in. Say it on this PC first: python3 -m orchestratorgb.map.machine case NAME.', 'bad'];
  if (!machine.drawn) return [`This PC's map names a case this page knows no places of (${machine.map.case}): nothing can be placed in it.`, 'bad'];
  if (!machine.map.devices.length) return ['Nothing of this PC\'s map is plugged in.', 'bad'];
  const placed = devicesOf().filter(d => d.lights && placeOf(d)).length, lit = devicesOf().filter(d => d.lights).length;
  return [`This PC's mapped devices are lit: ${placed} of ${lit} placed.`, 'ok'];
}
// Which PC is mapped, in the page's words; and, where there are two, the two buttons that say which.
function showWho() {
  const said = words(), group = $('machines'), shown = `${said.heading}|${machines.map(one => one.machine)}|${machine?.machine}`;
  if (group.dataset.shown === shown) return;
  group.dataset.shown = shown;
  $('heading').textContent = document.title = said.heading; $('steps-pc').textContent = said.pc; $('has').textContent = said.has;
  canvas.setAttribute('aria-label', said.label);
  group.hidden = machines.length < 2;
  group.replaceChildren(...(machines.length < 2 ? [] : machines.map(one => {
    const button = document.createElement('button');
    button.type = 'button'; button.textContent = one.machine === OWN ? 'This PC' : 'The other PC';
    button.setAttribute('aria-pressed', String(one.machine === machine?.machine));
    // (the PC as the newest look has it, not as it was when these buttons were made)
    button.addEventListener('click', () => {picked = one.machine; machine = machines.find(now => now.machine === picked) ?? machine; chosen = null; lastError = ''; show();});
    return button;
  })));
}
function showList() {
  const list = $('devices'), lit = devicesOf().filter(d => d.lights);
  const wanted = JSON.stringify([lit.map(d => [d.name, d.kind, where(d)]), chosen, machine?.map?.test, machine?.map?.test_device]);
  if (list.dataset.shown === wanted) return;
  list.dataset.shown = wanted;
  list.replaceChildren(...lit.map(d => {
    const item = document.createElement('li'), button = document.createElement('button'), name = document.createElement('span'),
      mark = document.createElement('span'), place = document.createElement('span');
    button.type = 'button'; button.setAttribute('aria-pressed', String(d.name === chosen));
    name.textContent = `${d.name} · ${KINDS[d.kind] ?? KINDS.other}`;
    const test = machine.map.test, alight = test && (test === 'all' || !machine.map.test_device || machine.map.test_device === d.name);
    mark.className = 'lit'; mark.textContent = alight ? 'lit' : '';
    place.className = 'where'; place.textContent = where(d);
    button.append(name, mark, place); button.addEventListener('click', () => choose(d.name));
    item.append(button);
    return item;
  }));
  const dark = devicesOf().length - lit.length;
  $('count').textContent = devicesOf().length ? `${lit.length} with lights${dark ? `, ${dark} without (not shown)` : ''}.` : '';
}
function showChosen() {
  const d = chosen && deviceBy(chosen), placed = Boolean(d && placeOf(d));
  $('chosen').textContent = d ? `${d.name} · ${KINDS[d.kind] ?? KINDS.other} · ${d.lights} lights · ${where(d)}` : 'None yet: click one below.';
  for (const id of ['turn-left', 'turn-right', 'flip', 'forget']) $(id).disabled = !placed;
  const fan = placed && FANS.has(d.kind);
  $('air-row').hidden = !fan;
  for (const [id, word] of [['intake', 'intake'], ['exhaust', 'exhaust']]) $(id).setAttribute('aria-pressed', String(fan && d.air === word));
  const sized = fan && SIZED.has(d.kind);
  $('size-row').hidden = !sized;
  for (const button of sizeButtons) button.setAttribute('aria-pressed', String(sized && d.size === Number(button.dataset.size)));
  $('layer').disabled = !placed || d.place.startsWith('cpu');
  const place = placed ? machine.drawn.places[d.place] : null;
  $('match').textContent = !d ? '' : !placed ? `It is lit on ${words().pc} now. Click the ring where you see it.`
    : lookFor(d, place);
  const tip = placed && Object.hasOwn(TIPS, d.kind) ? TIPS[d.kind](bottomWords(place)) : '';
  $('tip').textContent = tip; $('tip').hidden = !tip;
}
// The case, once for each kind; the rings and the devices whenever what was told changes.
function showScene() {
  const kind = typeof machine?.map?.case === 'string' && machine.map.case ? machine.map.case : null;
  const drawnAs = kind && mine() ? `this PC's ${kind}` : kind;       // (no kind's name has a space in it: never another's)
  if (drawnAs !== drawnCase) {
    drawnCase = drawnAs; empty(caseRoot); $('scene-error').textContent = '';
    if (kind) {
      try {caseRoot.add((mine() ? caseMaker(kind)(T, CASE_ALONE) : caseMaker(kind)(T)).root);} catch (error) {$('scene-error').textContent = 'The case could not be drawn; its places still can.';}
    }
    showRows(machine?.drawn?.places); redraw();
  }
  const told = JSON.stringify([machine?.drawn ?? null, devicesOf(), chosen, [...deep]]);
  if (told === drawnKey) return;
  drawnKey = told; empty(ringRoot); empty(deviceRoot); besides = [];
  const drawn = machine?.drawn;
  if (!drawn) {redraw(); return;}
  const taken = {};                                       // {place: {outer: name, inner: name}}
  for (const d of devicesOf()) if (placeOf(d)) (taken[d.place] ??= {})[d.layer] = d.name;
  // Where two are drawn one behind the other (in a row with a radiator, or where a fan was put further
  // in), only one name can stand in the middle seen from outside the case: that of what a click there
  // takes. That is the outer device, else the inner device (a device is drawn over every ring), else
  // the inner ring (drawn inside the outer one). The other one's name moves beside (standBeside).
  const aside = (name, layer) => (deep.has(rowOf(name)) || Boolean(taken[name]?.inner)) && layer !== (taken[name]?.outer ? 'outer' : 'inner');
  const nameAt = (text, name, layer, middle) => {
    text.position.copy(middle);
    if (!aside(name, layer)) return;
    const place = drawn.places[name];
    text.userData.beside = {middle: middle.clone(), out: new T.Vector3(...place.out), side: new T.Vector3(...place.side)};
    besides.push(text);
  };
  for (const [name, place] of Object.entries(drawn.places)) {
    // A ring at the place; in a row with a radiator a second one further in, where the fan on its other side sits.
    for (const layer of deep.has(rowOf(name)) ? ['outer', 'inner'] : ['outer']) {
      if (taken[name]?.[layer]) continue;
      const ring = new T.Mesh(new T.TorusGeometry(ringSize(name, layer), 2.4, 8, 48), over(new T.MeshBasicMaterial({color: 0x7f9bad, opacity: .85})));
      const out = new T.Vector3(...place.out), at = new T.Vector3(...place.at).addScaledVector(out, layer === 'inner' ? -drawn.stack : 0);
      ring.position.copy(at); facing(ring, place.out); ring.renderOrder = 3; ring.userData = {place: name, layer, at, out, rest: .85};
      // A flat disc inside it to take the click anywhere in the ring.
      const pad = new T.Mesh(new T.CircleGeometry(ringSize(name, layer), 32), over(new T.MeshBasicMaterial({color: 0x7f9bad, opacity: .09, side: T.DoubleSide})));
      pad.userData = {place: name, layer, rest: .09}; ring.add(pad);
      const text = label(layer === 'inner' ? `${name} inner` : name === 'cpu-cap' ? 'cap' : name);
      text.userData = {at, out, rest: 1}; nameAt(text, name, layer, at);
      if (name === 'cpu') text.position.y += 52; if (name === 'cpu-cap') text.position.y -= 4; ringRoot.add(text);
      ringRoot.add(ring);
    }
  }
  for (const d of devicesOf()) {
    if (!placeOf(d)) continue;
    // A device of a kind whose rings are not known here has a place and no drawn lights: a plain disc with its name.
    const lights = drawn.devices[d.name] ?? {rings: [], faces: []};
    const place = drawn.places[d.place], out = new T.Vector3(...place.out);
    const group = new T.Group(); group.userData = {device: d.name};
    const all = lights.rings.flat(), middle = new T.Vector3(...place.at).addScaledVector(out, d.layer === 'inner' ? -drawn.stack : 0);
    const reach = all.length ? Math.max(...all.map(p => new T.Vector3(...p).distanceTo(middle))) + 7 : 40;
    const body = upright(new T.Mesh(new T.CircleGeometry(reach, 40), over(new T.MeshBasicMaterial({color: d.name === chosen ? 0x2c3a45 : 0x1a2229, opacity: .92, side: T.DoubleSide}))), place);
    body.position.copy(middle); body.renderOrder = 4; body.userData = group.userData; group.add(body);
    // Its rim: white for the chosen one.
    const edge = new T.Mesh(new T.TorusGeometry(reach, d.name === chosen ? 2.4 : 1.4, 8, 56), over(new T.MeshBasicMaterial({color: d.name === chosen ? 0xffffff : 0x56656f})));
    edge.position.copy(middle); facing(edge, place.out); edge.renderOrder = 5; edge.raycast = () => {}; group.add(edge);
    if (all.length) {
      // What the real one is to look like, the same for every device and for every turn: a line
      // straight up, a white light at the bottom, its short tail on the place's side. Nothing of
      // it is drawn from the entry's turn or facing, so no press moves it: only the real lights
      // turn. (A dot drawn at every light where the entry puts it would move with each press, as
      // the real lights do, so the real fan and the drawn one could never be lined up.)
      const line = upright(new T.Mesh(new T.PlaneGeometry(1.6, 2 * reach), over(new T.MeshBasicMaterial({color: 0xffffff, opacity: .5, side: T.DoubleSide}))), place);
      line.position.copy(middle); line.renderOrder = 5; line.raycast = () => {}; group.add(line);
      // One band for each size of ring that is lit: dark all round, the tail from just beside the bottom up the side.
      const lit = lights.rings.filter((_, r) => lights.lit?.[r] ?? true);
      const sizes = [...new Set(lit.map(ring => Math.round(new T.Vector3(...ring[0]).distanceTo(middle) * 10) / 10))];
      const up = new T.Vector3(...place.up), side = new T.Vector3(...place.side);
      // The mark: where the picture is read, clockwise from up toward the side. A fan: the white light
      // there as a ball, its tail the sixth of a turn before it. The cooler (`meet`): two glows of the
      // same length that meet there, green before it and white after it, as its side wall shows them.
      const sort = sortOf(d), mark = (sort.mark ?? 180) * Math.PI / 180;
      for (const size of sizes) {
        const tube = size > 30 ? 4.4 : 3.2;
        const dark = upright(new T.Mesh(new T.TorusGeometry(size, tube * .7, 8, 56), over(new T.MeshBasicMaterial({color: 0x4a545c, opacity: .8}))), place);
        dark.position.copy(middle); dark.renderOrder = 6; dark.raycast = () => {}; group.add(dark);
        const band = (from, colour, wide) => {
          const mesh = upright(new T.Mesh(new T.TorusGeometry(size, wide, 8, 20, Math.PI / 3).rotateZ(Math.PI / 2 - mark + from), over(new T.MeshBasicMaterial({color: colour}))), place);
          mesh.position.copy(middle); mesh.renderOrder = 6; mesh.raycast = () => {}; group.add(mesh);
        };
        if (sort.meet) {
          band(0, 0x1fd655, tube * 1.5); band(-Math.PI / 3, 0xffffff, tube * 1.5);
          continue;
        }
        band(Math.PI / 12, 0x1fd655, tube);
        const white = new T.Mesh(new T.SphereGeometry(size > 30 ? 7.5 : 6, 16, 12), over(new T.MeshBasicMaterial({color: 0xffffff})));
        white.position.copy(middle).addScaledVector(up, size * Math.cos(mark)).addScaledVector(side, size * Math.sin(mark));
        white.renderOrder = 7; white.raycast = () => {}; group.add(white);
      }
    }
    // Its name in its middle (or beside, where the other one's stands there); the cooler's above it and
    // its cap's below, since the two sit one on the other.
    const text = label(d.name, d.name === chosen ? '#ffffff' : '#c3ccd4'); nameAt(text, d.place, d.layer, middle);
    if (d.place === 'cpu') text.position.y += 58; else if (d.place === 'cpu-cap') text.position.y -= 52;
    group.add(text);
    deviceRoot.add(group);
  }
  redraw();
}
function show() {
  if (chosen && !deviceBy(chosen)) chosen = null;
  showWho(); showStatus(); showList(); showChosen(); showScene();
}

// ---- what the person does -----------------------------------------------------------
// Choosing one lights it on the other PC, alone.
function choose(name) {
  chosen = name; lastError = '';
  order({order: 'test', picture: 'split', device: name, minutes: TEST_MINUTES});
  show();
}
// What the viewer says of a kind of device: the turn of one that is screwed on upright, and the
// degrees that move its picture by one light.
const sortOf = d => machine.drawn.kinds?.[d.kind] ?? {turn: 0, step: 30, mark: 180, meet: false};
// Putting the chosen one into a place never changes what the real one shows: the slave lights a
// device by its turn and by which way its lit face looks for someone with the place's side on
// their right (`way`; a device that has no place is lit as one screwed on upright, way 1). So it
// is given the facing that keeps its way in the new place, and keeps its turn.
function put(place, layer) {
  const d = chosen && deviceBy(chosen);
  if (!d) {lastError = `Choose one in the list first: it lights up on ${words().pc}.`; showStatus(); return;}
  const clockwise = machine.drawn.places[place].clockwise, way = placeOf(d) ? machine.drawn.devices[d.name]?.way ?? 1 : 1;
  order({order: 'entry', device: d.name, place, facing: way === 1 ? clockwise : clockwise === 'out' ? 'in' : 'out',
    turn: placeOf(d) ? d.turn : sortOf(d).turn, layer});
}
function change(make) {
  const d = chosen && deviceBy(chosen);
  if (!d || !placeOf(d)) return;
  order({order: 'entry', device: d.name, place: d.place, facing: d.facing, turn: d.turn, layer: d.layer, ...make(d)});
}
const wrap = degrees => (Math.round(degrees) % 360 + 360) % 360;
// Turning the real lights by one light: the entry's turn changes, the slave draws its picture
// from the entry, and so the picture moves round the real fan while the drawn one stands
// still. `way` is 1 for clockwise as the drawn fan is seen on this page right now: a turn
// that grows moves the picture against the way the lights run (fan_map.py, `way`), and from
// behind a fan clockwise is the other way. With the facing still wrong the real one goes
// round the other way, which is why the buttons carry no promise of a direction.
function turnLights(way) {
  change(d => {
    const lights = machine.drawn.devices[d.name], place = machine.drawn.places[d.place];
    const side = new T.Vector3(...place.side), up = new T.Vector3(...place.up), toward = new T.Vector3().crossVectors(side, up);
    const seen = toCamera.copy(camera.position).sub(new T.Vector3(...place.at)).dot(toward) >= 0 ? 1 : -1;
    // One light on, counted from the kind's upright turn (turned). A plain fan has as many
    // lights as it has, so the viewer says its own step (fan_map.drawn_map).
    const sort = sortOf(d), step = lights?.step ?? sort.step, grows = -way * seen * (lights?.way ?? 1);
    return {turn: turned(d.turn, sort.turn, step, grows > 0 ? 1 : -1, lights?.way ?? 1)};
  });
}
// The turn one light on (machine.turned, the same rule): counted in exact steps from the kind's
// upright turn, so that a whole round comes back to where it began whatever the count of lights
// (a step of 22.5 for sixteen); rounded to whole degrees only as it is sent, down where the lit
// face looks the place's way (`faces` 1) and up where it looks the other, so that each press
// moves the picture by one light. A turn off that row of lights (by hand, or by an older page)
// comes onto it at the first press.
function turned(turn, upright, step, grows, faces = 1) {
  const lights = (turn - upright) / step, near = Math.round(lights);
  const on = Math.abs(upright + near * step - turn) < 1 ? near + grows : grows > 0 ? Math.floor(lights) + 1 : Math.ceil(lights) - 1;
  const exact = upright + on * step;
  return wrap(faces >= 0 ? Math.floor(exact + 1e-9) : Math.ceil(exact - 1e-9));
}
// The other way round: the fan's other face is the lit one. On the real fan the white light
// stays at the bottom (the one on the line; one of a pair either side of it changes for the
// other) and its tail goes to the other side: the picture in a mirror that stands upright. The
// turn is not touched. (Adding half a turn instead would keep a lit half in place and send the
// white light to the far end, which says nothing of which way round the fan is.)
const flipped = d => ({facing: d.facing === 'out' ? 'in' : 'out'});
// Which way a fan blows: the owner's word, sent as it is. Saying it also turns the fan round for
// the lights, as turning a real fan round does: a normal fan's lit face is where its air goes in,
// so an intake's looks out of the case. If the tail was put right by its own button (a fan whose
// lights run the other way), that stays so. Pressing the one that is pressed takes the word back.
const litFace = air => air === 'intake' ? 'out' : 'in';
async function say(air) {
  const d = chosen && deviceBy(chosen);
  if (!d || !placeOf(d) || !FANS.has(d.kind)) return;
  if (d.air === air) {order({order: 'air', device: d.name, air: ''}); return;}
  const other = d.air ? d.facing !== litFace(d.air) : false, plain = litFace(air);
  const facing = other ? (plain === 'out' ? 'in' : 'out') : plain, to = machine.machine;      // the PC of this click, for both its orders
  if (await order({order: 'air', device: d.name, air}) && facing !== d.facing)
    order({order: 'entry', device: d.name, place: d.place, facing, turn: d.turn, layer: d.layer}, to);
}
// How big a fan is: the owner's word, 120, 140 or 200 as its three buttons say, which the viewer keeps
// for drawing and sends nowhere else (map_order's `size`). Nothing is worked out for it: a fan is
// a 120 until they say otherwise, and what the buttons show is what the viewer tells back.
function sayFanSize(size) {
  const d = chosen && deviceBy(chosen);
  if (!d || !placeOf(d) || !SIZED.has(d.kind) || d.size === size) return;
  order({order: 'size', device: d.name, size});
}
$('intake').addEventListener('click', () => say('intake'));
$('exhaust').addEventListener('click', () => say('exhaust'));
for (const button of sizeButtons) button.addEventListener('click', () => sayFanSize(Number(button.dataset.size)));
$('turn-left').addEventListener('click', () => turnLights(-1));
$('turn-right').addEventListener('click', () => turnLights(1));
$('flip').addEventListener('click', () => change(flipped));
$('layer').addEventListener('click', () => change(d => ({layer: d.layer === 'outer' ? 'inner' : 'outer'})));
$('forget').addEventListener('click', () => {if (chosen) order({order: 'forget', device: chosen});});
$('all-on').addEventListener('click', () => order({order: 'test', picture: 'split', device: '', minutes: TEST_MINUTES}));
$('all-off').addEventListener('click', () => order({order: 'test', picture: 'off', device: '', minutes: 1}));
// This page's own shortcuts, only while the drawing or one of its buttons has the focus.
addEventListener('keydown', event => {
  if (event.ctrlKey || event.metaKey || event.altKey || !chosen) return;
  if (event.key === 'ArrowLeft' || event.key === 'ArrowRight') {
    turnLights(event.key === 'ArrowLeft' ? -1 : 1); event.preventDefault();
  } else if (event.key === 'f' || event.key === 'F') {
    change(flipped); event.preventDefault();
  }
});
// A click that did not drag takes what is drawn on top where it lands: a placed device is drawn over
// every ring, so a click on one chooses it, whichever is nearer; else a free ring takes the chosen one.
// (Were the nearer ring to win, then seen from the top the free ring above a fan under the radiator
// would lie over it, and a click on that fan would put the chosen one, or the fan itself, into the
// ring above.) Of a
// place's two rings the inner one is drawn inside the outer one, so where both are under the pointer
// it is in the inner one.
const raycaster = new T.Raycaster(), pointer = new T.Vector2(); let press = null;
canvas.addEventListener('pointerdown', event => {press = [event.clientX, event.clientY];});
canvas.addEventListener('pointerup', event => {
  if (!press || Math.hypot(event.clientX - press[0], event.clientY - press[1]) > 5) {press = null; return;}
  press = null;
  const box = canvas.getBoundingClientRect();
  pointer.set((event.clientX - box.left) / box.width * 2 - 1, -(event.clientY - box.top) / box.height * 2 + 1);
  raycaster.setFromCamera(pointer, camera);
  const device = raycaster.intersectObjects(deviceRoot.children, true)[0], rings = raycaster.intersectObjects(ringRoot.children, true);
  const ring = rings.find(hit => hit.object.userData.layer === 'inner' && hit.object.userData.place === rings[0].object.userData.place) ?? rings[0];
  const mine = chosen && deviceBy(chosen), home = mine && HOME[mine.kind], under = device && deviceBy(device.object.userData.device);
  if (home && mine.place !== home && (ring?.object.userData.place in {cpu: 1, 'cpu-cap': 1} || (under && under !== mine && under.place in {cpu: 1, 'cpu-cap': 1}))) put(home, 'outer');
  else if (device) choose(device.object.userData.device);
  else if (ring) put(ring.object.userData.place, ring.object.userData.layer);
});

setView('corner'); resize(); show();
globalThis.__map = {T, scene, camera, controls, renderer, turned, state: () => ({machine, chosen})};       // for checks from a test browser; nothing reads it
