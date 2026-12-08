// A PC whose own fan hubs the app drives (the part `hubs`) stands in the main place of the 3D
// page, drawn as a mapped PC is: the case its own map names, with what is on those hubs where
// the map puts each, lit by the stream's frames for the machine `own`. The page's own script
// (ledlab/case-view.js) is run here whole, headless (tests/case_page.mjs), and told what the
// viewer itself would tell it: each `own` of the `machines` event below is made by the
// viewer's own code (fan_map.Server.own_entry) from a made-up answer of the app.
//
// Four PCs: one in a case nobody has drawn with five placed fans; one in a 7000D with a
// liquid cooler; one whose hub the app does not hold; one that leads a slave as well. And
// the page of a PC with the twelve fans, which takes none of this path.
//
// No assertion here is handed a thing of the scene (a mesh, a group, a page): only names,
// numbers and yes or no. tests/case_page.mjs says what that costs.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { ranPage, lightingOf } from './case_page.mjs';

const root = fileURLToPath(new URL('..', import.meta.url));
const OWN = {parts: ['hubs'], draws: ['own-pc']};
const device = (name, kind, lights, place = null, facing = null, turn = null, layer = null, air = null) => ({name, kind, lights, place, facing, turn, layer, air});
// A hub's devices as the app tells them in GET /v1/own, in the hub's order.
const FIVE = [device('C0DE-1', 'qx', 34, 'front-1', 'out', 135, 'outer', 'intake'), device('C0DE-2', 'qx', 34, 'front-2', 'out', 135, 'outer', 'intake'),
  device('C0DE-3', 'lx', 18, 'top-1', 'in', 0, 'outer', 'exhaust'), device('C0DE-4', 'lx', 18, 'bottom-2', 'out', 0, 'outer'),
  device('C0DE-5', 'rx', 8, 'rear-1', 'out', 0, 'outer', 'exhaust')];
// The made-up PC of the whole-app check (tools/verify/fakes.py, OWN_MAP): four QX, an LX and a cooler in a 7000D.
const COOLED = [device('7A00-1', 'qx', 34, 'front-1', 'out', 0, 'outer'), device('7A00-2', 'qx', 34, 'front-2', 'out', 90, 'outer'),
  device('7A00-3', 'qx', 34, 'front-3', 'in', 180, 'outer'), device('7A00-4', 'qx', 34, 'top-1', 'out', 0, 'outer'),
  device('7A00-5', 'lx', 18, 'rear-1', 'out', 135, 'outer'), device('7A00-13', 'titan', 20, 'cpu', 'out', 0, 'outer')];

// `own` of the viewer's `machines` event for what the app says of this PC's hubs: its map (`devices` in a kind of
// `kase`, or no map at all), whether it holds them and whose settings light them. Made by the viewer's own code.
function viewerSays(kase, devices, {live = true, follows = 'own', test = '', testDevice = ''} = {}) {
  const map = devices === null ? null : {case: kase, test, test_device: testDevice, age: 0, devices};
  return JSON.parse(execFileSync('python3', ['-c', `
import json, sys, types
from ledlab import fan_map
said = json.loads(sys.argv[1])
told = fan_map.told_of(said['map'], {})
own = {'machine': fan_map.OWN_MACHINE, 'live': said['live'], 'follows': said['follows'], 'map': told, 'drawn': None if told is None else fan_map.drawn_map(told)}
entry, plan = fan_map.Server.own_entry(types.SimpleNamespace(rows_of=lambda number, told: {}), own)
print(json.dumps({'entry': entry, 'lit': plan is not None}))
`, JSON.stringify({map, live, follows})], {cwd: root, encoding: 'utf8'}));
}
// A frame of colours for an entry's devices, as `machine-lighting` carries one: every light in a colour of its own.
function frameFor(entry, key = entry.key) {
  const lights = entry.devices.reduce((sum, d) => sum + d.lights, 0), bytes = new Uint8Array(3 * lights);
  for (let led = 0; led < lights; led++) bytes.set([30 + led % 200, 250 - led % 200, (led * 11) % 256], 3 * led);
  return {machine: 'own', key, rgb: Buffer.from(bytes).toString('base64')};
}
// What stands under a root, by name; the fans by how many; whether a thing stands and shows. Never the things themselves.
const under = (page, name) => (page.scene.getObjectByName(name)?.children ?? []).map(child => child.name).filter(Boolean);
const fans = page => page.scene.getObjectByName('This PC · fans')?.children.length ?? 0;
const seen = (page, name) => {
  let thing = page.scene.getObjectByName(name);
  if (!thing) return false;
  for (; thing; thing = thing.parent) if (!thing.visible) return false;
  return true;
};
const place = (page, name) => page.scene.getObjectByName(name).position.toArray().map(n => Math.round(n * 100) / 100);
// The list under the pill: each row's name, what stands under it, its state in words and whether its swatch has colours.
function listed(page) {
  page.click('status'); page.frame(); page.frame();
  const rows = page.el('light-rows').children.map(row => [row.querySelector('.name').textContent, row.querySelector('.sub').textContent,
    row.querySelector('.value').textContent, String(row.querySelector('.swatch').style.background ?? 'none').startsWith('linear-gradient')]);
  page.click('list-close');
  return rows;
}
const pill = page => [page.el('status').dataset.state, page.el('status-text').innerHTML];
const said = page => ({middle: page.el('nothing-drawn').hidden ? null : page.el('nothing-drawn').textContent, bottom: page.el('caption').textContent});
// The stream as a viewer of such a PC opens it: no light of the engine's, and the app answering.
function open(page) {
  const {layout, frame} = lightingOf([]);
  page.say('lighting-layout', layout); page.say('lighting', frame); page.say('motion', {fans: []});
}
// Everything a person can do to the page, and the stream lost and back: nothing may throw.
async function exercise(page, events) {
  for (let n = 0; n < 3; n++) page.frame();
  await page.wait();
  for (const x of [100, 400, 800, 1200, 1500]) for (const y of [120, 300, 450, 600, 800]) page.tap(x, y);
  for (const view of page.tabs()) {page.press(view); page.frame(); page.tap(800, 450); page.tap(700, 520);}
  page.click('status'); page.frame(); page.click('list-close'); page.key('Escape');
  for (const id of ['card-close', 'device-close']) page.click(id);
  page.say('heartbeat', {colors_age_ms: null}); page.frame();
  page.tick(6000);                                        // five seconds with no word: the stream is opened anew
  open(page);
  for (const [type, value] of events) page.say(type, value);
  page.frame();
  assert.equal(page.failed(), null, 'the page did not fail');
  assert.deepEqual(page.thrown, [], 'no handler of the stream threw');
}

test('a PC in a case nobody has drawn, five fans placed: the plain box in the main place, its fans in it, lit by its own frames', async () => {
  const {entry, lit} = viewerSays('plain', FIVE);
  assert.equal(lit, true, 'the viewer makes frames for it');
  const page = await ranPage({desk: OWN});
  try {
    // As it opens: this PC's root in the main place and nothing in it, its tabs, and a line that says what the page waits for.
    assert.deepEqual(page.stands(), ['Floor', 'This PC']);
    assert.deepEqual([page.tabs(), page.pressed()], [['pc', 'front', 'back', 'desk'], ['pc']]);
    assert.deepEqual([under(page, 'This PC'), fans(page)], [['This PC · fans'], 0], 'no case and no fan: only the place its fans will stand in');
    assert.deepEqual(said(page), {middle: 'Asking the lighting app what is on this PC\'s fan hubs…', bottom: ''});
    assert.equal(page.document.title, 'Live lights');
    assert.equal(page.el('hint').textContent, 'Tap a device · drag to turn · pinch to zoom');
    assert.deepEqual(['toggles', 'fans-title', 'fan-rows', 'psu'].map(id => page.el(id).hidden), [true, true, true, true], 'no speeds are known of these fans: nothing of them is offered');
    assert.deepEqual(place(page, 'This PC'), [0, 0, 0]);
    open(page);
    // The stream says its map: the plain box and five fans, each where the map puts it; nothing more is said.
    page.say('machines', {machines: [], own: entry});
    assert.deepEqual(under(page, 'This PC'), ['This PC · fans', 'A plain case']);
    assert.equal(fans(page), 5);
    assert.deepEqual(said(page), {middle: null, bottom: ''});
    assert.deepEqual(entry.devices.map(d => [d.name, place(page, `This PC · ${d.name}`).map(Math.round)]),
      entry.devices.map(d => [d.name, d.at.map(Math.round)]), 'each fan stands at the place the viewer told');
    assert.deepEqual(pill(page), ['live', '5/5 <span class="wide">lights live</span>']);
    // Its own frame of colours lights them; a frame made for other devices paints nothing.
    assert.deepEqual(listed(page).map(row => row.slice(2)), Array(5).fill(['Live', false]), 'held and not lit yet: no frame has come');
    page.say('machine-lighting', {machines: [frameFor(entry, 'ffffffff')]});
    assert.deepEqual(listed(page).map(row => row[3]), Array(5).fill(false), 'a frame for another map\'s devices is not painted');
    page.say('machine-lighting', {machines: [frameFor(entry)]});
    assert.deepEqual(listed(page), [['C0DE-1 · QX fan', '34 LEDs · in the view · front-1', 'Live', true], ['C0DE-2 · QX fan', '34 LEDs · in the view · front-2', 'Live', true],
      ['C0DE-3 · LX fan', '18 LEDs · in the view · top-1', 'Live', true], ['C0DE-4 · LX fan', '18 LEDs · in the view · bottom-2', 'Live', true],
      ['C0DE-5 · RX fan', '8 LEDs · in the view · rear-1', 'Live', true]]);
    // A tap on the case opens its card: what it is in words, and never a maker's case.
    page.tap(800, 450);
    assert.equal(page.el('device-card').hidden, false);
    const card = ['device-model', 'device-kind', 'device-about', 'device-status-text', 'device-where'].map(id => page.el(id).textContent);
    assert.deepEqual(card.slice(0, 2), ['A plain case', 'PC case · not drawn from a real one']);
    assert.match(card[2], /^This PC\. Nobody has drawn its case, so it stands in a plain box/);
    assert.deepEqual(card.slice(3), ['Lit as its hubs are', '5 of the 5 lit devices on its fan hubs have a place in its map.']);
    assert.doesNotMatch(card.join(' '), /Corsair|7000D|other PC|Windows/);
    await exercise(page, [['machines', {machines: [], own: entry}], ['machine-lighting', {machines: [frameFor(entry)]}]]);
    assert.deepEqual([under(page, 'This PC'), fans(page), pill(page)], [['This PC · fans', 'A plain case'], 5, ['live', '5/5 <span class="wide">lights live</span>']]);
    assert.deepEqual(page.stands(), ['Floor', 'This PC'], 'nothing the stream says builds a thing that was not named');
    // The stream is lost: unlit, and nothing is known until it says it again; what stands stays.
    page.stream.onerror?.(); page.frame();
    assert.deepEqual([fans(page), said(page).bottom], [5, 'Asking the lighting app what is on this PC\'s fan hubs…']);
    assert.deepEqual(listed(page), [], 'none of its devices is listed while nothing is known of them');
  } finally {page.close();}
});

test('a device nobody has placed is lit, listed and counted, and drawn nowhere; with none placed the case stands empty and a line says so', async () => {
  const some = viewerSays('plain', [...FIVE.slice(0, 2), device('C0DE-3', 'lx', 18), device('C0DE-4', 'other', 0), device('C0DE-9', 'lx', 18)]).entry;
  const page = await ranPage({desk: OWN});
  try {
    open(page);
    page.say('machines', {machines: [], own: some});
    assert.equal(fans(page), 2);
    assert.deepEqual(some.devices.map(d => [d.name, d.place]), [['C0DE-1', 'front-1'], ['C0DE-2', 'front-2'], ['C0DE-3', null], ['C0DE-9', null]], 'a device with no lights is not in it');
    assert.deepEqual(said(page), {middle: null,
      bottom: '2 of the 4 lit devices on its fan hubs have no place in its map yet and are not drawn. A place is given on the mapper\'s page: /map, in a browser on this PC.'});
    assert.deepEqual(pill(page), ['live', '4/4 <span class="wide">lights live</span>']);
    page.say('machine-lighting', {machines: [frameFor(some)]});
    assert.deepEqual(listed(page).map(row => [row[1], row[3]]), [['34 LEDs · in the view · front-1', true], ['34 LEDs · in the view · front-2', true],
      ['18 LEDs · not placed yet', true], ['18 LEDs · not placed yet', true]]);
    // None placed: the case its map names stands, empty.
    const none = viewerSays('plain', FIVE.map(d => device(d.name, d.kind, d.lights))).entry;
    page.say('machines', {machines: [], own: none});
    assert.deepEqual([under(page, 'This PC'), fans(page)], [['This PC · fans', 'A plain case'], 0]);
    assert.equal(said(page).bottom, 'Its map gives none of the 5 lit devices on its fan hubs a place yet, so none is drawn. A place is given on the mapper\'s page: /map, in a browser on this PC.');
    assert.deepEqual(pill(page), ['live', '5/5 <span class="wide">lights live</span>']);
    // A device of a kind the map does not know, placed: it has a place and no drawing. It is not called unplaced, nobody is
    // told to place it, and its lights are listed.
    const strange = viewerSays('plain', [...FIVE, device('C0DE-7', 'other', 9, 'bottom-1', 'out', 0, 'outer')]).entry;
    assert.deepEqual(strange.devices.at(-1), {name: 'C0DE-7', kind: 'other', lights: 9, place: 'bottom-1', layer: 'outer', air: null, size: null,
      at: null, up: null, lit: null, out: null, rings: null, colours: null});
    page.say('machines', {machines: [], own: strange}); page.say('machine-lighting', {machines: [frameFor(strange)]});
    assert.equal(fans(page), 5);
    assert.equal(said(page).bottom, '1 of the 6 lit devices has a place and no drawing here: lit all the same, and listed at the top right.');
    assert.deepEqual(listed(page).at(-1), ['C0DE-7 · device', '9 LEDs · bottom-1 · not drawn', 'Live', true]);
    // A frame that does not fit the devices told, and devices that are not devices: nothing is painted and nothing throws.
    page.say('machine-lighting', {machines: [{machine: 'own', key: strange.key, rgb: 'AAAA'}]});
    page.say('machines', {machines: [], own: {...strange, devices: [null, 7, {name: 'C0DE-1'}, ...strange.devices]}});
    page.say('machine-lighting', {machines: [frameFor(strange)]});
    page.click('status'); page.frame(); page.frame(); page.click('list-close');
    for (const own of ['own', 7, [], {}, {machine: 'own', devices: 'none'}]) page.say('machines', {machines: [], own});
    await exercise(page, [['machines', {machines: [], own: none}], ['machine-lighting', {machines: [frameFor(none)]}]]);
  } finally {page.close();}
});

test('a PC in a 7000D with a liquid cooler: the case as a case alone, the cooler\'s head where the map places it, lit; nothing of another PC\'s', async () => {
  const {entry} = viewerSays('7000d', COOLED);
  const page = await ranPage({desk: OWN});
  try {
    open(page);
    page.say('machines', {machines: [], own: entry});
    // The 7000D and the head, and none of the other PC's parts: no board, memory, graphics card or power supply.
    assert.deepEqual(under(page, 'This PC'), ['This PC · fans', 'Corsair 7000D AIRFLOW', 'iCUE LINK TITAN 360 pump']);
    assert.equal(fans(page), 5);
    for (const name of ['The other PC', 'The other PC · TITAN 360 cooler', 'Corsair HX1200i SHIFT']) assert.equal(page.scene.getObjectByName(name) === undefined, true, name);
    assert.equal(seen(page, 'iCUE LINK TITAN 360 pump'), true);
    // The middle of its lit side is at the map's place for a cooler, the head turned out of the case toward the glass.
    const cooler = entry.devices.find(d => d.kind === 'titan'), head = page.scene.getObjectByName('iCUE LINK TITAN 360 pump');
    head.updateWorldMatrix(true, true);
    const lit = page.scene.getObjectByName('TITAN · Cap side light');
    lit.geometry.computeBoundingBox();
    const middle = lit.localToWorld(lit.geometry.boundingBox.getCenter(lit.position.clone())).toArray().map(n => Math.round(n * 100) / 100);
    assert.deepEqual(middle, cooler.at.map(n => Math.round(n * 100) / 100));
    assert.deepEqual(head.localToWorld(head.position.clone().set(0, 1, 0)).sub(head.getWorldPosition(head.position.clone())).toArray().map(n => Math.round(n * 1000) / 1000), [0, 0, 1]);
    // Its lights are painted on the head by the frame, as the other PC's cooler's are.
    const glow = () => {const strip = lit.material.emissiveMap?.image?.data; return strip ? Array.from(strip).filter((v, i) => i % 4 !== 3 && v > 0).length : 0;};
    assert.equal(glow(), 0);
    page.say('machine-lighting', {machines: [frameFor(entry)]});
    assert.ok(glow() > 100, `the head's lit side shows the frame's colours (${glow()} lit values)`);
    assert.deepEqual(listed(page).at(-1), ['7A00-13 · TITAN cooler', '20 LEDs · in the view · cpu', 'Live', true]);
    assert.deepEqual(pill(page), ['live', '6/6 <span class="wide">lights live</span>']);
    // Its card names the case the map names, and nothing else.
    page.tap(800, 450);
    assert.deepEqual(['device-model', 'device-kind'].map(id => page.el(id).textContent), ['Corsair 7000D AIRFLOW', 'PC case · Corsair']);
    assert.doesNotMatch(page.el('device-about').textContent, /other PC|Windows|HX1200i|power supply/);
    // A "split" test picture stands on the cooler: the page says so, and no frame of the theme is made for it.
    const testing = viewerSays('7000d', COOLED, {test: 'split', testDevice: '7A00-13'});
    assert.equal(testing.lit, false);
    page.say('machines', {machines: [], own: testing.entry}); page.say('machine-lighting', {machines: []});
    assert.equal(said(page).bottom, 'A test picture for the map stands on this PC\'s fan hubs. The theme is back when it ends.');
    assert.deepEqual([listed(page).at(-1).slice(2), pill(page)[1]], [['Test picture', false], '6/6 <span class="wide">lights live</span>']);
    // The cooler is taken out of the map: its head is put away, and the fans stand.
    const without = viewerSays('7000d', COOLED.map(d => d.kind === 'titan' ? device(d.name, d.kind, d.lights) : d)).entry;
    page.say('machines', {machines: [], own: without});
    assert.deepEqual([seen(page, 'iCUE LINK TITAN 360 pump'), fans(page)], [false, 5]);
    page.say('machines', {machines: [], own: entry});
    assert.equal(seen(page, 'iCUE LINK TITAN 360 pump'), true);
    await exercise(page, [['machines', {machines: [], own: entry}], ['machine-lighting', {machines: [frameFor(entry)]}]]);
    assert.deepEqual(under(page, 'This PC'), ['This PC · fans', 'Corsair 7000D AIRFLOW', 'iCUE LINK TITAN 360 pump'], 'each built once');
  } finally {page.close();}
});

test('a hub the app does not hold, or the still colour: the drawing stands unlit and a line of plain words says why', async () => {
  const page = await ranPage({desk: OWN});
  try {
    open(page);
    // The app does not say (it is down, or was started before the config named hubs).
    page.say('machines', {machines: [], own: null});
    assert.deepEqual([under(page, 'This PC'), said(page)], [['This PC · fans'], {bottom: '',
      middle: 'The lighting app does not say what is on this PC\'s fan hubs. Is it running, and was it started after this PC\'s config named hubs?'}]);
    assert.deepEqual(pill(page), ['live', 'No lights']);
    // It has looked at no hub yet: none is plugged in, or another program has it.
    page.say('machines', {machines: [], own: viewerSays('', null, {live: false, follows: null}).entry});
    assert.equal(said(page).middle, 'The lighting app holds no fan hub of this PC: none is plugged in, or another program has it. keeper.log in this PC\'s own folder says which.');
    // A hub and no word of the case: nothing can stand yet, and the page says how the case is said.
    const caseless = viewerSays('', FIVE.map(d => device(d.name, d.kind, d.lights))).entry;
    page.say('machines', {machines: [], own: caseless});
    assert.match(said(page).middle, /^This PC's map does not say which case it is in, so nothing can stand here yet\. Say it on this PC: python3 -m ledlab\.machine case NAME/);
    assert.deepEqual([under(page, 'This PC'), pill(page)], [['This PC · fans'], ['live', '5/5 <span class="wide">lights live</span>']], 'its devices are lit and counted all the same');
    // The line stands in the middle only while the page looks at the main place.
    page.press('desk');
    assert.deepEqual([said(page).middle, said(page).bottom.slice(0, 44)], [null, 'This PC\'s map does not say which case it is ']);
    page.press('pc');
    assert.equal(said(page).bottom, '');
    // Mapped, and the hub lost: what was drawn stands, unlit.
    const held = viewerSays('plain', FIVE).entry, lost = viewerSays('plain', FIVE, {live: false, follows: null});
    page.say('machines', {machines: [], own: held}); page.say('machine-lighting', {machines: [frameFor(held)]});
    assert.deepEqual(listed(page).map(row => row[3]), Array(5).fill(true));
    assert.equal(lost.lit, false, 'the viewer makes no frame for a hub that is not held');
    page.say('machines', {machines: [], own: lost.entry}); page.say('machine-lighting', {machines: []});
    assert.deepEqual([under(page, 'This PC'), fans(page)], [['This PC · fans', 'A plain case'], 5]);
    assert.deepEqual(said(page), {middle: null, bottom: 'The lighting app does not hold this PC\'s fan hub right now, so what is drawn is unlit. '
      + 'keeper.log in this PC\'s own folder says why.'});
    assert.deepEqual(listed(page).map(row => row.slice(2)), Array(5).fill(['Not held', false]));
    assert.deepEqual(pill(page), ['offline', 'Lights offline']);
    // Held, and no settings known: the still colour.
    const still = viewerSays('plain', FIVE, {follows: null});
    assert.equal(still.lit, false);
    page.say('machines', {machines: [], own: still.entry});
    assert.match(said(page).bottom, /^This PC's fan hubs show their one still colour, not a theme, so what is drawn is unlit/);
    assert.deepEqual([listed(page).map(row => row.slice(2)), pill(page)[1]], [Array(5).fill(['Still colour', false]), '5/5 <span class="wide">lights live</span>']);
    page.tap(800, 450);
    assert.deepEqual(['device-status-text', 'device-status'].map((id, n) => n ? page.el(id).dataset.state : page.el(id).textContent), ['Shows its still colour', 'unknown']);
    // As a slave of another PC it is lit by its master's settings, and says so.
    page.say('machines', {machines: [], own: viewerSays('plain', FIVE, {follows: 'master'}).entry});
    assert.deepEqual([said(page).bottom, page.el('device-status-text').textContent], ['', 'Lit as its master plays']);
    await exercise(page, [['machines', {machines: [], own: lost.entry}]]);
  } finally {page.close();}
});

test('a PC that drives its own hubs and leads a slave shows both: its own in the main place, the slave beside it as ever', async () => {
  const {entry} = viewerSays('plain', FIVE);
  const SLAVE = {machine: '1', live: true, case: '7000d', key: 'a1b2c3d4', devices: [{name: 'AB12-3', kind: 'lx', lights: 18, place: 'front-2', layer: 'outer', air: 'intake',
    size: 120, at: [204.5, 360, 0], up: [0, 1, 0], lit: [1, 0, 0], out: [1, 0, 0], rings: [[90, 1], [90, 1]], colours: null}]};
  const page = await ranPage({desk: {parts: ['hubs'], draws: ['own-pc', 'second-pc']}});
  try {
    assert.deepEqual(page.stands(), ['Floor', 'This PC', 'The other PC']);
    assert.deepEqual([page.tabs(), page.pressed()], [['pc', 'front', 'back', 'second', 'second-front', 'desk'], ['pc']]);
    open(page);
    page.say('machines', {machines: [SLAVE], own: entry});
    assert.deepEqual([fans(page), page.scene.getObjectByName('The other PC · fans').children.length], [5, 1]);
    assert.deepEqual(under(page, 'This PC'), ['This PC · fans', 'A plain case']);
    // One event carries both PCs' colours, each by its own name and key; neither takes the other's.
    page.say('machine-lighting', {machines: [{machine: '1', key: SLAVE.key, rgb: Buffer.alloc(54, 200).toString('base64')}, frameFor(entry)]});
    assert.deepEqual(listed(page).map(row => row[3]), Array(5).fill(true));
    page.say('machine-lighting', {machines: [{machine: '1', key: SLAVE.key, rgb: Buffer.alloc(54, 90).toString('base64')}]});
    assert.deepEqual(listed(page).map(row => row[3]), Array(5).fill(false), 'no frame for this PC: its fans are unlit, whatever the slave shows');
    // The slave's case follows its own map, this PC's its own.
    page.say('machines', {machines: [{...SLAVE, case: 'plain'}], own: viewerSays('7000d', COOLED).entry});
    assert.deepEqual(under(page, 'This PC').filter(name => /case|7000D/.test(name)).map(name => [name, seen(page, name)]), [['A plain case', false], ['Corsair 7000D AIRFLOW', true]]);
    assert.equal(page.tabs().includes('second'), true);
    // The tabs of the two: each group called as the build names its PC, the slave's first tab by the case that now stands in it.
    assert.deepEqual([page.groups(), page.words().slice(0, 5)], [['This PC', 'The other PC', 'The desk'], ['PC', 'Front', 'Back', 'Case', 'Front']]);
    await exercise(page, [['machines', {machines: [SLAVE], own: entry}], ['machine-lighting', {machines: [frameFor(entry)]}]]);
  } finally {page.close();}
});

test('a page with the twelve fans takes none of this: told `own` or not, nothing of it is built, counted or said', async () => {
  const {entry} = viewerSays('plain', FIVE);
  const first = await ranPage({desk: {parts: ['twelve-fans'], draws: ['frame-5000d']}}), told = await ranPage({desk: {parts: ['twelve-fans', 'hubs'], draws: ['frame-5000d', 'own-pc']}});
  try {
    for (const page of [first, told]) {
      const {layout, frame} = lightingOf(['twelve-fans']);
      page.say('lighting-layout', layout); page.say('lighting', frame);
      page.say('machines', {machines: [], own: entry}); page.say('machine-lighting', {machines: [frameFor(entry)]});
      page.frame();
      assert.deepEqual([page.scene.getObjectByName('This PC') === undefined, page.el('nothing-drawn').hidden, page.el('caption').textContent], [true, true, '']);
      assert.equal(page.el('status-text').innerHTML, '12/12 <span class="wide">fans live</span>');
      assert.deepEqual(page.thrown, []);
    }
    assert.deepEqual(told.stands(), first.stands());
    assert.deepEqual([told.tabs(), told.document.title], [first.tabs(), 'FRAME 5000D · Live fans']);
  } finally {first.close(); told.close();}
});
