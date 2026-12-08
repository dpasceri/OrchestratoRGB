// The page's own script (ledlab/case-view.js) builds what this PC has and nothing else. It is
// run here whole, headless (tests/case_page.mjs: its own lines and its real modules on a
// made-up page), for a PC with everything, with nothing, with a keyboard and a mouse only
// and with the twelve fans only, and for every drawing by itself. Each page is then sent
// every event of the stream, drawn, tapped all over and its tabs pressed: a thing that does
// not stand must never be reached for. A handler that throws makes the script give its
// stream up and open another, which fails the test.
//
// No assertion here is handed a thing of the scene (a mesh, a group, a card with its
// `root`): only names, numbers and yes or no. A failing assertion prints what it was
// handed, whole, and a thing of the scene leads to the whole scene, every corner of every
// drawing: tests/case_page.mjs says what that costs.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { openPage, ranPage, lightingOf, FANS, SAVED_FANS } from './case_page.mjs';

const assets = new URL('../ledlab/', import.meta.url);
const {DRAWS} = await import(new URL('case-desk.js', assets));
const html = readFileSync(new URL('case-view.html', assets), 'utf8');
const PARTS = ['twelve-fans', 'keyboard', 'deck', 'mouse', 'case-strip', 'ram', 'headset-stand', 'mousepad', 'board', 'power-supply', 'card-fans'];
const FAN_ROOTS = ['Fan 1 · Rear exhaust', 'Fan 2 · Lower intake · front', 'Fan 3 · Floor · rear / PSU end', 'Fan 4 · Lower intake · middle', 'Fan 5 · Floor · front',
  'Fan 6 · Lower intake · rear', 'Fan 13 · Side · bottom', 'Fan 14 · Front · top', 'Fan 15 · Side · top', 'Fan 16 · Front · middle', 'Fan 17 · Front · bottom', 'Fan 18 · Side · middle'];
// What each drawing puts at the top of the scene, by the name the viewer says it by.
const ROOTS = {
  'frame-5000d': ['FRAME 5000D', ...FAN_ROOTS], 'own-pc': ['This PC'], keyboard: ['GALLEON 100 SD', 'GALLEON 100 SD cable'], mouse: ['129 mm NIGHTSWORD RGB mouse', 'NIGHTSWORD cable'],
  mousepad: ['Corsair MM700 RGB Extended 3XL', 'MM700 cable'], 'headset-stand': ['Corsair ST100 RGB', 'ST100 cable'], board: ['X570 AORUS XTREME', 'RAM'],
  processor: ['AMD Ryzen 9 5900XT'], monitor: ['LG UltraGear evo GX9 39GX950B', 'Monitor cable'], antenna: ['Home Assistant Connect ZWA-2', 'ZWA-2 cable'],
  'second-pc': ['The other PC'],
};
const sorted = names => [...names].sort();
const named = (page, name) => page.scene.getObjectByName(name);         // never into an assertion as it is: see the top
const stands = (page, name) => page.scene.getObjectByName(name) !== undefined;

// Every event of the stream, as the viewer sends them to a page of a PC with the twelve fans, its slave on the line.
const ASUS = {vendor: '1002', device: '7551', subsystem_vendor: '1043', subsystem_device: '0626'}, POWERCOLOR = {...ASUS, subsystem_vendor: '148c', subsystem_device: '2443'};
const MACHINE = {machine: '1', live: true, case: '7000d', key: 'a1b2c3d4', devices: [{name: 'AB12-3', kind: 'lx', lights: 18, place: 'front-2', layer: 'outer', air: 'intake',
  size: 120, at: [204.5, 360, 0], up: [0, 1, 0], lit: [1, 0, 0], out: [1, 0, 0], rings: [[90, 1], [90, 1]], colours: null}]};
const EVENTS = parts => {
  const {layout, frame} = lightingOf(parts);
  return [
    ['lighting-layout', layout], ['lighting', frame],
    ['lighting-clock', {revision: layout.revision, frame: 7, engine_ms: 1000}], ['lighting', frame],
    ['lighting-state', {revision: layout.revision, devices: {keyboard: {mode: 'onboard', status: 'unavailable', reason: 'onboard lighting selected'}}}],
    ['usb', {devices: [{vendor: '1b1c', product: '1bc9', location: '0x80000206', hubs: [4, 1]}, {vendor: '1b1c', product: '1b5c', location: '0x80000206', hubs: [4, 3]},
      {vendor: '303a', product: '4001', location: '0x80000102', hubs: []}, {vendor: '1b1c', product: '0a36', location: '0x80000101', hubs: []},
      {vendor: '1b1c', product: '2b19', location: '0x80000203', hubs: []}]}],
    ['memory', {modules: [{slot: 'DDR4_A1', model: 'Ripjaws V', part: 'F4-3600C14-16GVKA', lit: false}, {slot: 'DDR4_B1', model: 'Ripjaws V', part: 'F4-3600C14-16GVKA', lit: false},
      {slot: 'DDR4_A2', model: 'Trident Z RGB', part: 'F4-3200C14-16GTZR', lit: true}, {slot: 'DDR4_B2', model: 'Trident Z RGB', part: 'F4-3200C14-16GTZR', lit: true}]}],
    ['gpus', {cards: [ASUS, ASUS, POWERCOLOR]}],
    ['cpu', {model: 'AMD Ryzen 9 5900XT 16-Core Processor', temperature_c: 41}],
    ['screen', {saver: false, scene: 'beads', lit: true}], ['screen', {saver: true, scene: 'ember', lit: true}],
    ['display', {displays: [{connector: 'DP', port: 4, ports: 4, connected: true, width: 5120, height: 2160, card: POWERCOLOR, nth: 1, alike: 1}]}],
    ['display', {displays: [{connector: 'DP', port: 2, ports: 4, connected: false, width: 5120, height: 2160, card: ASUS, nth: 2, alike: 2}]}],
    ['deck', {revision: 'r1', present: true, page: 'main', level: .8, keys: Array.from({length: 12}, (_, key) => key % 2 ? 'AAAA' : null),
      names: [null, null, null, null, null, null, null, null, 'warp:open', 'theme:ember', 'theme:beads', 'theme:firefly'],
      dials: {left: {sets: 'brightness', value: '80 %'}, right: {sets: 'fans', value: '50 %'}}}],
    ['deck-screen', {revision: 'r1', jpeg: 'AAAA', width: 240, height: 128}],
    ['machines', {machines: [MACHINE]}],
    ['machine-lighting', {machines: [{machine: '1', key: MACHINE.key, rgb: Buffer.alloc(54, 200).toString('base64')}]}],
    ['machine-screen-pictures', {themes: []}], ['machine-screen', {machines: []}],
    ['machines', {machines: [{...MACHINE, case: 'plain'}]}], ['machines', {machines: []}], ['machines', {machines: [MACHINE]}],
    ['motion', {fans: [...FANS.map((fan, n) => ({id: fan.id, rpm: 700 + 40 * n, status: 'ok', valid_for_ms: 5000,
      ...(fan.model === 'QX' ? {temperature_c: {value: 27.5, status: 'ok', valid_for_ms: 5000}} : {})})), {id: 'psu', rpm: 640, status: 'ok', valid_for_ms: 5000}]}],
    ['layout', SAVED_FANS], ['layout', {error: 'Saved layout unavailable'}],
    ['heartbeat', {colors_age_ms: 120}],
  ];
};
// The whole of what a person and the stream can do to a page: every event, frames, taps
// all over the 3D view, every tab, the list, the round buttons, a key, the waits that were
// left for later, the lights lost and back. Nothing may throw, the script may not give
// its stream up, and the page may not fail.
async function exercise(page, parts) {
  for (const [type, value] of EVENTS(parts)) page.say(type, value);
  // saved fans that are none: a page with the twelve fans would keep its last arrangement, a page without them has none to miss
  if (!page.tabs().includes('pc')) page.say('layout', {version: 2, fans: {}});
  for (let n = 0; n < 3; n++) page.frame();
  await page.wait();                                  // the bakes of the case's volumes, and the pictures of the deck's keys
  for (let n = 0; n < 2; n++) page.frame();
  for (const x of [100, 400, 800, 1200, 1500]) for (const y of [120, 300, 450, 600, 800]) page.tap(x, y);
  for (const view of page.tabs()) {page.press(view); page.frame(); page.tap(800, 450); page.tap(700, 520);}
  page.click('status'); page.frame(); page.click('list-close'); page.key('Escape');
  for (const id of ['toggle-tags', 'toggle-air', 'toggle-motion', 'card-close', 'device-close']) page.click(id);
  page.say('heartbeat', {colors_age_ms: null}); page.frame();          // the lights are stale: everything goes blank
  page.say('heartbeat', {colors_age_ms: 90}); page.frame();
  page.tick(6000);                                                    // five seconds with no word: the script opens its stream anew (its offline path first)
  for (const [type, value] of EVENTS(parts)) page.say(type, value);    // and everything comes again
  page.stream.onerror?.(); page.frame();                              // the stream is lost: the offline path again
  page.tick(6000);
  for (const [type, value] of EVENTS(parts)) page.say(type, value);
  page.frame();
  assert.equal(page.failed(), null, 'the page did not fail');
  assert.deepEqual(page.thrown, [], 'no handler of the stream threw');
  assert.equal(page.streams, 3, 'the stream was opened anew the two times the test left it silent, and never because a handler threw');
}
const page = async (draws, parts = PARTS, more = {}) => ranPage({desk: {parts, draws}, ...more});

test('a PC with everything: the page builds all of it, as it always did', async () => {
  const all = await page([...DRAWS]);
  try {
    assert.deepEqual(all.stands(), ['Floor', 'FRAME 5000D with HX1500i SHIFT', 'X570 AORUS XTREME', 'Corsair MM700 RGB Extended 3XL', 'MM700 cable',
      '129 mm NIGHTSWORD RGB mouse', 'NIGHTSWORD cable', 'LG UltraGear evo GX9 39GX950B', 'Monitor cable', 'GALLEON 100 SD', 'GALLEON 100 SD cable',
      'Home Assistant Connect ZWA-2', 'ZWA-2 cable', 'Corsair ST100 RGB', 'ST100 cable', 'RAM', 'Radeon AI PRO R9700 ×3', 'AMD Ryzen 9 5900XT', 'The other PC', ...FAN_ROOTS],
    'the same things at the scene\'s top, in the order they were always added');
    assert.deepEqual(all.tabs(), ['pc', 'front', 'back', 'second', 'second-front', 'desk', 'screen', 'keyboard', 'mouse']);
    assert.deepEqual(all.pressed(), ['pc']);
    // Its groups of tabs called as the sample build names the two PCs, and the other PC's first tab by the case that stands in it.
    assert.deepEqual(all.groups(), ['This PC', 'The other PC', 'The desk']);
    assert.deepEqual(all.words(), ['PC', 'Front', 'Back', '7000D', 'Front', 'Desk', 'Screen', 'Keyboard', 'Mouse']);
    assert.equal(all.document.title, 'FRAME 5000D · Live fans');
    assert.equal(all.el('hint').textContent, 'Tap a fan · drag to turn · pinch to zoom');
    assert.deepEqual(['nothing-drawn', 'toggles', 'fans-title', 'fan-rows', 'psu'].map(id => all.el(id).hidden), [true, false, false, false, false]);
    assert.equal(all.el('fan-rows').children.length, 12);
    for (const cable of ['MM700 cable', 'NIGHTSWORD cable', 'Monitor cable', 'GALLEON 100 SD cable', 'ZWA-2 cable', 'ST100 cable']) assert.equal(named(all, cable).visible, true, cable);
    assert.ok(named(all, 'GALLEON 100 SD').children.some(child => /palm rest/i.test(child.name)), 'the palm rest lies at the keyboard');
    await exercise(all, PARTS);
    assert.equal(all.el('status-text').innerHTML, '12/12 <span class="wide">fans live</span>');
    assert.equal(named(all, 'RAM').children.length, 4, 'a stick in each slot the board lists one in');
    assert.equal(all.el('psu').textContent, 'PSU fan 640 rpm');
    assert.equal(all.el('caption').textContent, 'Saved positions unavailable · showing the last arrangement');
    assert.deepEqual(all.stands().slice(0, 19), ['Floor', 'FRAME 5000D with HX1500i SHIFT', 'X570 AORUS XTREME', 'Corsair MM700 RGB Extended 3XL', 'MM700 cable',
      '129 mm NIGHTSWORD RGB mouse', 'NIGHTSWORD cable', 'LG UltraGear evo GX9 39GX950B', 'Monitor cable', 'GALLEON 100 SD', 'GALLEON 100 SD cable',
      'Home Assistant Connect ZWA-2', 'ZWA-2 cable', 'Corsair ST100 RGB', 'ST100 cable', 'RAM', 'Radeon AI PRO R9700 ×3', 'AMD Ryzen 9 5900XT', 'The other PC']);
  } finally {all.close();}
});

test('a PC with nothing: the floor, the list of whatever is lit, and a line that says so where the case would stand', async () => {
  const bare = await page([], []);
  try {
    assert.deepEqual(bare.stands(), ['Floor']);
    assert.deepEqual([bare.tabs(), bare.pressed()], [[], []]);
    assert.equal(bare.el('nothing-drawn').hidden, false);
    assert.deepEqual(['toggles', 'fans-title', 'fan-rows', 'psu'].map(id => bare.el(id).hidden), [true, true, true, true]);
    assert.equal(bare.el('hint').textContent, 'Drag to turn · pinch to zoom');
    assert.equal(bare.document.title, 'Live lights');
    assert.equal(bare.el('fan-rows').children.length, 0);
    // The line is the page's own, hidden until then, and says how to learn what the PC can name.
    const line = html.match(/<p id="nothing-drawn"[^>]*hidden>(.*?)<\/p>/)?.[1] ?? '';
    assert.match(line, /this PC's config names nothing/);
    assert.match(line, /<code>python3 -m ledlab\.found<\/code>/);
    await exercise(bare, []);
    assert.deepEqual(bare.stands(), ['Floor'], 'nothing the stream says builds a thing that was not named');
    assert.deepEqual([bare.el('status').dataset.state, bare.el('status-text').innerHTML], ['live', 'No lights']);
    assert.equal(bare.el('caption').textContent, '', 'no saved fans are missed where there are no fans');
    assert.equal(bare.asked.filter(([, path]) => path === '/api/topology').length, 1);
  } finally {bare.close();}
  // A PC that draws nothing and lights everything: every light is in the list, none is dropped, none is drawn.
  const lit = await page([], PARTS);
  try {
    await exercise(lit, PARTS);
    assert.deepEqual(lit.stands(), ['Floor']);
    assert.equal(lit.el('light-rows').children.length, lightingOf(PARTS).layout.devices.length, 'the fans too: no fan is drawn, so each is a light of the list');
    assert.equal(lit.el('status-text').innerHTML, '22/22 <span class="wide">lights live</span>', 'every light but the deck\'s screen, which reports no colours');
  } finally {lit.close();}
});

test('a PC with a keyboard and a mouse and nothing else: those two where they stand, and no cable to a case that is not there', async () => {
  const two = await page(['keyboard', 'mouse'], ['keyboard', 'mouse']);
  try {
    assert.deepEqual(two.stands(), ['Floor', '129 mm NIGHTSWORD RGB mouse', 'NIGHTSWORD cable', 'GALLEON 100 SD', 'GALLEON 100 SD cable']);
    assert.deepEqual([two.tabs(), two.pressed()], [['desk', 'keyboard', 'mouse'], ['desk']]);
    assert.deepEqual(['nothing-drawn', 'toggles', 'fans-title', 'psu'].map(id => two.el(id).hidden), [true, true, true, true]);
    assert.equal(two.el('hint').textContent, 'Tap a device · drag to turn · pinch to zoom');
    assert.ok(!named(two, 'GALLEON 100 SD').children.some(child => /palm rest/i.test(child.name)), 'no palm rest was named');
    for (const cable of ['NIGHTSWORD cable', 'GALLEON 100 SD cable']) assert.equal(named(two, cable).visible, false, `${cable}: no socket and no case to run under`);
    // where they stand: the very places the page with everything has them at
    const all = await page([...DRAWS]);
    try {
      for (const name of ['129 mm NIGHTSWORD RGB mouse', 'GALLEON 100 SD'])
        assert.deepEqual([named(two, name).position.toArray(), named(two, name).quaternion.toArray()], [named(all, name).position.toArray(), named(all, name).quaternion.toArray()], name);
    } finally {all.close();}
    await exercise(two, ['keyboard', 'mouse']);
    assert.deepEqual(two.stands(), ['Floor', '129 mm NIGHTSWORD RGB mouse', 'NIGHTSWORD cable', 'GALLEON 100 SD', 'GALLEON 100 SD cable']);
    // the stream named the pad's hub and the board's socket: neither stands here, so the cables stay away
    for (const cable of ['NIGHTSWORD cable', 'GALLEON 100 SD cable']) assert.equal(named(two, cable).visible, false, cable);
    assert.equal(two.el('status-text').innerHTML, '2/2 <span class="wide">lights live</span>');
  } finally {two.close();}
  // With the pad drawn too, the mouse's cable runs to the pad's own hub, which the stream names.
  const padded = await page(['keyboard', 'mouse', 'mousepad'], ['keyboard', 'mouse', 'mousepad']);
  try {
    assert.equal(named(padded, 'NIGHTSWORD cable').visible, false);
    await exercise(padded, ['keyboard', 'mouse', 'mousepad']);
    assert.deepEqual(['NIGHTSWORD cable', 'MM700 cable', 'GALLEON 100 SD cable'].map(cable => named(padded, cable).visible), [true, false, false]);
  } finally {padded.close();}
});

test('a PC with the twelve fans and nothing else: the case with its fans, empty inside', async () => {
  const fans = await page(['frame-5000d'], ['twelve-fans']);
  try {
    assert.deepEqual(fans.stands(), ['Floor', 'FRAME 5000D', ...FAN_ROOTS]);
    assert.deepEqual([fans.tabs(), fans.pressed()], [['pc', 'front', 'back', 'desk'], ['pc']]);
    assert.deepEqual(['nothing-drawn', 'toggles', 'fans-title', 'fan-rows', 'psu'].map(id => fans.el(id).hidden), [true, false, false, false, true]);
    assert.equal(fans.el('fan-rows').children.length, 12);
    assert.equal(fans.document.title, 'FRAME 5000D · Live fans');
    await exercise(fans, ['twelve-fans']);
    assert.deepEqual(fans.stands(), ['Floor', 'FRAME 5000D', ...FAN_ROOTS], 'no board, stick, card or supply came with the stream');
    assert.equal(fans.el('status-text').innerHTML, '12/12 <span class="wide">fans live</span>');
  } finally {fans.close();}
  // The lit sticks stand in the drawn board's slots: with the board and no memory drawn, the two the lights name and no other.
  const sticks = await page(['frame-5000d', 'board'], ['twelve-fans', 'ram']);
  try {
    await exercise(sticks, ['twelve-fans', 'ram']);
    assert.deepEqual(named(sticks, 'RAM').children.map(stick => stick.name).sort(), ['Trident Z RGB · DDR4_A2', 'Trident Z RGB · DDR4_B2']);
  } finally {sticks.close();}
});

test('each drawing stands by its own name alone, and the page it makes takes everything the stream sends', async () => {
  for (const name of DRAWS) {
    // what a drawing stands in stands with it, as the viewer always says them (ledlab/drawings.py)
    const needs = {board: ['frame-5000d'], memory: ['frame-5000d', 'board'], processor: ['frame-5000d', 'board'], 'card-top': ['frame-5000d', 'board'],
      'card-middle': ['frame-5000d', 'board'], 'card-bottom': ['frame-5000d', 'board'], 'power-supply': ['frame-5000d'], 'palm-rest': ['keyboard']}[name] ?? [];
    const one = await page([...needs, name], PARTS);
    try {
      const expected = [...needs, name].flatMap(drawn => ROOTS[drawn] ?? []);
      if (name === 'power-supply') expected[0] = 'FRAME 5000D with HX1500i SHIFT';
      if (name.startsWith('card-')) expected.push('Radeon AI PRO R9700 ×1');
      assert.deepEqual(sorted(one.stands()), sorted(['Floor', ...expected]), name);
      // (a PC that stands in the main place by its own map is empty until the stream has told that map, and says in that
      // line what it waits for: tests/test_case_view_own.mjs)
      assert.equal(one.el('nothing-drawn').hidden, name !== 'own-pc', name);
      if (name === 'own-pc') assert.match(one.el('nothing-drawn').textContent, /^Asking the lighting app/);
      assert.ok(one.tabs().length > 0 && one.pressed().length === 1 && one.pressed()[0] === one.tabs()[0], `${name}: the page opens on its first tab`);
      await exercise(one, PARTS);
      assert.deepEqual(sorted(one.stands()), sorted(['Floor', ...expected]), `${name}, after everything the stream sent`);
    } finally {one.close();}
  }
});

test('the viewer says a drawing without what it stands in: nothing is built on nothing, and nothing throws', async () => {
  for (const draws of [['board'], ['memory', 'processor', 'card-top'], ['power-supply'], ['palm-rest'], ['a-thing-of-2031', 'monitor'], ['board', 'second-pc']]) {
    const odd = await page(draws);
    try {
      for (const name of ['X570 AORUS XTREME', 'RAM', 'AMD Ryzen 9 5900XT', 'Radeon AI PRO R9700 ×1', 'FRAME 5000D', 'FRAME 5000D with HX1500i SHIFT'])
        assert.equal(stands(odd, name), false, `${draws}: ${name}`);
      await exercise(odd, PARTS);
    } finally {odd.close();}
  }
});

test('nothing is built before the viewer has said what this PC has, and the page asks again until it does', async () => {
  const down = new Error('no answer'), fans = {fans: structuredClone(FANS)};
  const answers = [{topology: down, layout: down}, {topology: fans, layout: SAVED_FANS}, {topology: {...fans, desk: null}, layout: SAVED_FANS},
    {topology: {...fans, desk: {parts: ['mouse'], draws: ['mouse']}}, layout: null}];
  const waiting = await openPage({answers: asking => answers[Math.min(asking, answers.length - 1)]});
  try {
    const settle = () => new Promise(resolve => setImmediate(() => setImmediate(resolve)));
    await settle();
    // the viewer is silent: only the floor, the loader says what it waits for, and the page is not ready
    assert.equal(waiting.done, false);
    assert.deepEqual(waiting.stands(), ['Floor']);
    assert.equal(waiting.el('loader-step').textContent, 'The PC viewer does not answer. Asking again…');
    assert.equal(waiting.document.documentElement.classList.contains('ready'), false);
    assert.equal(waiting.later.length, 1, 'one wait is left: the three seconds before it asks again');
    // a viewer that answers the fans alone (one started before it could say more, or one that cannot read this PC's config): never a PC that has everything
    await waiting.wait(); await settle();
    assert.equal(waiting.done, false);
    assert.deepEqual(waiting.stands(), ['Floor']);
    assert.match(waiting.el('loader-step').textContent, /^The PC viewer cannot say what this PC has/);
    await waiting.wait(); await settle();
    assert.equal(waiting.done, false);
    assert.deepEqual(waiting.stands(), ['Floor']);
    // it says: the page builds what it named, and nothing else
    await waiting.wait();
    await waiting.running;
    assert.equal(waiting.error, null);
    assert.deepEqual(waiting.stands(), ['Floor', '129 mm NIGHTSWORD RGB mouse', 'NIGHTSWORD cable']);
    assert.equal(waiting.document.documentElement.classList.contains('ready'), true);
    assert.equal(waiting.asked.filter(([, path]) => path === '/api/topology').length, 4);
    assert.equal(waiting.failed(), null);
  } finally {waiting.close();}
});

test('a PC with the twelve fans waits for its saved fans too; one without them needs none', async () => {
  const topology = {fans: structuredClone(FANS), desk: {parts: ['twelve-fans'], draws: ['frame-5000d']}};
  const answers = [{topology, layout: new Error('503')}, {topology, layout: SAVED_FANS}];
  const fans = await openPage({answers: asking => answers[Math.min(asking, 1)]});
  try {
    await new Promise(resolve => setImmediate(() => setImmediate(resolve)));
    assert.equal(fans.done, false);
    assert.equal(fans.el('loader-step').textContent, 'The saved fans cannot be read. Asking again…');
    assert.deepEqual(fans.stands(), ['Floor']);
    await fans.wait(); await fans.running;
    assert.equal(fans.error, null);
    assert.deepEqual(fans.stands(), ['Floor', 'FRAME 5000D', ...FAN_ROOTS]);
  } finally {fans.close();}
  // A map that reads and is not whole is the page's own failure.
  const incomplete = await openPage({desk: {parts: ['twelve-fans'], draws: ['frame-5000d']}, layout: null});
  await incomplete.running; incomplete.close();
  assert.match(String(incomplete.error), /saved fan map/);
  assert.equal(incomplete.failed(), 'The saved fan map is incomplete.');
  // No fans, no map: the read may fail and the page stands.
  const fanless = await ranPage({desk: {parts: ['keyboard'], draws: ['keyboard']}, layout: new Error('503')});
  try {assert.equal(fanless.failed(), null); assert.deepEqual(fanless.tabs(), ['desk', 'keyboard']);} finally {fanless.close();}
});

test('the page names no desk before its script has run', () => {
  assert.doesNotMatch(html.match(/<title>(.*?)<\/title>/)[1] + html.match(/<meta name="description" content="([^"]*)">/)[1], /FRAME|5000D|AORUS|GALLEON|NIGHTSWORD|39GX950B|7000D/);
  // its tabs and round buttons cannot be reached until what stands is built (a tab pressed before would reach for fans that are not there yet)
  assert.match(html, /html:not\(\.ready\) #bar,html:not\(\.ready\) #dock\{opacity:0;visibility:hidden\}/);
});

test('with one of two cards alike drawn, the monitor\'s cable goes into it only when it is the card the monitor is on', async () => {
  const T = await import(new URL('vendor/three/three.module.min.js', assets));
  const {createCaseGpus, displayPlace, gpuStatus, fittedCovers, GPUS, FITTED_COVERS} = await import(new URL('case-gpus.js', assets));
  const on = (card, nth, alike, port = 1) => ({displays: [{connector: 'DP', port, ports: 4, connected: true, width: 5120, height: 2160, card, nth, alike}]});
  const top = createCaseGpus(T, GPUS.slice(0, 1)).cards, middle = createCaseGpus(T, GPUS.slice(1, 2)).cards, all = createCaseGpus(T).cards;
  // (a place by its card's id and whether it has a socket: a card holds its drawing, which no assertion is handed)
  const place = (reading, cards) => {const {card, socket, where} = displayPlace(reading, cards); return {card: card?.id ?? null, socket: socket !== null, where};};
  // the PC has two ASUS cards and the page draws the top one: a monitor on the second is on a card that is not drawn
  assert.deepEqual(place(on(ASUS, 2, 2), top), {card: null, socket: false, where: 'In a graphics card that is not drawn'});
  assert.deepEqual([place(on(ASUS, 1, 2), top).card, place(on(ASUS, 1, 2), top).socket], ['gpu-1', true]);
  assert.equal(place(on(ASUS, 2, 2), middle).card, 'gpu-2');
  assert.deepEqual(place(on(ASUS, 1, 2), middle), {card: null, socket: false, where: 'In a graphics card that is not drawn'});
  // one card of its kind on the PC and one drawn: it is that one, as ever
  assert.equal(place(on(ASUS, 1, 1), top).card, 'gpu-1');
  // with every card drawn nothing changed: the same card and socket by the same reading
  assert.deepEqual([place(on(ASUS, 2, 2, 3), all).card, place(on(ASUS, 2, 2, 3), all).socket], ['gpu-2', true]);
  assert.equal(place(on(POWERCOLOR, 1, 1, 4), all).card, 'gpu-3');
  assert.equal(place(on(ASUS, 1, 1), all).card, null, 'two drawn and the PC sees one: neither is named, as before');
  // a card's own status counts the cards that stand, and the covers left off are those of the cards that stand
  const seen = {cards: [ASUS, ASUS, POWERCOLOR]};
  assert.equal(gpuStatus(seen, top[0], top).state, 'connected');
  assert.equal(gpuStatus({cards: [ASUS]}, all[0]).state, 'unknown');
  assert.equal(gpuStatus({cards: [ASUS]}, top[0], top).state, 'connected');
  assert.deepEqual([...FITTED_COVERS], [1, 4]);
  assert.deepEqual([[...fittedCovers(GPUS)], [...fittedCovers([])], [...fittedCovers(GPUS.slice(0, 1))], [...fittedCovers(GPUS.slice(2))]],
    [[1, 4], [1, 2, 3, 4, 5, 6, 7, 8], [1, 4, 5, 6, 7, 8], [1, 2, 3, 4, 5, 6]]);
});
