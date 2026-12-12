// A PC with devices on a map of its own (here its own fan hubs, the part `icue-link-hub`) stands in the main place of the 3D
// page, drawn as a mapped PC is: the case its own map names, with what is on those hubs where
// the map puts each, lit by the stream's frames for the machine `own`. The page's own script
// (orchestratorgb/page/case-view.js) is run here whole, headless (tests/case_page.mjs), and told what the
// viewer itself would tell it: the `own` of the `machines` event is made by the viewer's own
// code (fan_map.Server.own_entry) from a made-up answer of the app.
//
// One made-up PC, in a case nobody has drawn, with five placed fans: it stands in the plain
// box in the main place, its fans where its map puts them, lit by its own frames.
//
// No assertion here is handed a thing of the scene (a mesh, a group, a page): only names,
// numbers and yes or no. tests/case_page.mjs says what that costs.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import test from 'node:test';
import { fileURLToPath } from 'node:url';
import { ranPage, lightingOf } from './case_page.mjs';

const root = fileURLToPath(new URL('..', import.meta.url));
const OWN = {parts: ['icue-link-hub'], draws: ['own-pc']};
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
from orchestratorgb.page import fan_map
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

test('the first camera tab follows the mapped case and keeps the same view selected', async () => {
  const page = await ranPage({desk: OWN});
  try {
    open(page);
    assert.deepEqual(page.words(), ['Case', 'Front', 'Back', 'Desk']);
    page.press('front');
    for (const [name, label] of [['7000d', '7000D'], ['plain', 'Case'], ['7000d', '7000D']]) {
      page.say('machines', {machines: [], own: viewerSays(name, FIVE).entry});
      assert.equal(page.words()[0], label);
      assert.deepEqual(page.pressed(), ['front']);
    }
    assert.deepEqual(page.thrown, []);
  } finally {page.close();}
});

test('a PC in a case nobody has drawn, five fans placed: the plain box in the main place, its fans in it, lit by its own frames', async () => {
  const {entry, lit} = viewerSays('plain', FIVE);
  assert.equal(lit, true, 'the viewer makes frames for it');
  const page = await ranPage({desk: OWN});
  try {
    // As it opens: this PC's root in the main place and nothing in it, its tabs, and a line that says what the page waits for.
    assert.deepEqual(page.stands(), ['Floor', 'This PC']);
    assert.deepEqual([page.tabs(), page.pressed()], [['pc', 'front', 'back', 'desk'], ['pc']]);
    assert.deepEqual([under(page, 'This PC'), fans(page)], [['This PC · fans'], 0], 'no case and no fan: only the place its fans will stand in');
    assert.deepEqual(said(page), {middle: 'Asking the lighting app what this PC\'s map has…', bottom: ''});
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
    assert.deepEqual(card.slice(3), ['Lit as this PC plays', '5 of the 5 lit devices have a place in its map.']);
    assert.doesNotMatch(card.join(' '), /Corsair|7000D|other PC|Windows/);
    await exercise(page, [['machines', {machines: [], own: entry}], ['machine-lighting', {machines: [frameFor(entry)]}]]);
    assert.deepEqual([under(page, 'This PC'), fans(page), pill(page)], [['This PC · fans', 'A plain case'], 5, ['live', '5/5 <span class="wide">lights live</span>']]);
    assert.deepEqual(page.stands(), ['Floor', 'This PC'], 'nothing the stream says builds a thing that was not named');
    // The stream is lost: unlit, and nothing is known until it says it again; what stands stays.
    page.stream.onerror?.(); page.frame();
    assert.deepEqual([fans(page), said(page).bottom], [5, 'Asking the lighting app what this PC\'s map has…']);
    assert.deepEqual(listed(page), [], 'none of its devices is listed while nothing is known of them');
  } finally {page.close();}
});
