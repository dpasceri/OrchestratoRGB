// The page's own script (orchestratorgb/page/case-view.js) builds what a PC has and nothing else. It is
// run here whole, headless (tests/case_page.mjs: its own lines and its real modules on a
// made-up page): for every drawing by itself, each page then sent every event of the stream,
// drawn, tapped all over and its tabs pressed, so that a thing that does not stand is never
// reached for; for a drawing named without what it stands in, which builds nothing on
// nothing; and before the viewer has said what the PC has, when nothing is built and the
// page asks again until it does. A handler that throws makes the script give its stream up
// and open another, which fails the test.
//
// No assertion here is handed a thing of the scene (a mesh, a group, a card with its
// `root`): only names, numbers and yes or no. A failing assertion prints what it was
// handed, whole, and a thing of the scene leads to the whole scene, every corner of every
// drawing: tests/case_page.mjs says what that costs.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { openPage, ranPage, lightingOf, FANS, SAVED_FANS } from './case_page.mjs';

const assets = new URL('../orchestratorgb/page/', import.meta.url);
const {DRAWS} = await import(new URL('case-desk.js', assets));
const html = readFileSync(new URL('case-view.html', assets), 'utf8');
const PARTS = ['twelve-fans', 'galleon-100-sd', 'galleon-100-sd-deck', 'nightsword-rgb', 'it8297-strip', 'trident-z-rgb-ddr4', 'st100-rgb',
  'mm700-rgb', 'x570-aorus-xtreme', 'icue-link-psu', 'card-fans'];
const FAN_ROOTS = ['Fan 1 · Rear exhaust', 'Fan 2 · Lower intake · front', 'Fan 3 · Floor · rear / PSU end', 'Fan 4 · Lower intake · middle', 'Fan 5 · Floor · front',
  'Fan 6 · Lower intake · rear', 'Fan 13 · Side · bottom', 'Fan 14 · Front · top', 'Fan 15 · Side · top', 'Fan 16 · Front · middle', 'Fan 17 · Front · bottom', 'Fan 18 · Side · middle'];
// What each drawing puts at the top of the scene, by the name the viewer says it by.
const ROOTS = {
  'frame-5000d': ['FRAME 5000D', ...FAN_ROOTS], 'own-pc': ['This PC'], keyboard: ['GALLEON 100 SD', 'GALLEON 100 SD cable'], mouse: ['129 mm NIGHTSWORD RGB mouse', 'NIGHTSWORD cable'],
  mousepad: ['Corsair MM700 RGB Extended 3XL', 'MM700 cable'], 'headset-stand': ['Corsair ST100 RGB', 'ST100 cable'], board: ['X570 AORUS XTREME', 'RAM'],
  processor: ['AMD Ryzen 9 5900XT'], monitor: ['LG UltraGear evo GX9 39GX950B', 'Monitor cable'], antenna: ['Home Assistant Connect ZWA-2', 'ZWA-2 cable'],
  'light-towers': ['Corsair iCUE LT100 · Tower 1', 'Corsair iCUE LT100 · Tower 2'],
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

test('each drawing stands by its own name alone, and the page it makes takes everything the stream sends', async () => {
  for (const name of DRAWS) {
    // what a drawing stands in stands with it, as the viewer always says them (orchestratorgb/page/drawings.py)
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
      if (name === 'frame-5000d') {
        assert.deepEqual(one.words().slice(0, 3), ['5000 FRAME', 'Front', 'Back']);
        // When the live count wraps, its list must still leave the button free.
        for (const bottom of [102, 54]) {
          one.el('bar').rect.bottom = bottom;
          one.el('bar').resized();
          assert.equal(one.el('fan-list').style['--bar-bottom'], bottom + 'px');
        }
      }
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
    {topology: {...fans, desk: {parts: ['nightsword-rgb'], draws: ['mouse']}}, layout: null}];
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
