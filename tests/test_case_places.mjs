// Where each light the 3D page draws shows, as the page itself tells a browser that drives it
// (orchestratorgb/page/case-view.js, window.__case; what tools/twin.py map prints): read off each
// drawing as it stands, in the page's own millimetres, for every light the lights' layout
// describes as the page paints it. The page's own script is run here whole, headless
// (tests/case_page.mjs), and sent the stream's events as the viewer sends them.
//
// Each place is held to the drawing it is read from, in that drawing's own frame (its pose,
// as its module stands it): the keyboard's keys left to right and back to front by their
// names, the bar's blocks along its top, the deck's keys row by row and each dial's four
// lights round it as the owner sees the knob; the mouse's front lights ahead of its rear
// ones; the strip's line from its last LED to its first facing the front, its first three
// LEDs on the power button's ring as well; a stick's first light at its top end; the stand's
// ring at its foot and its logo up the post; the pad's rim lights on its rim. And asking
// draws nothing: every part of the scene, every light's picture and the renderer stand as
// they were.
//
// No assertion here is handed a thing of the scene (a mesh, a group, a page): only names,
// numbers and yes or no. tests/case_page.mjs says what that costs.
import assert from 'node:assert/strict';
import test from 'node:test';
import { ranPage, lightingOf, SAVED_FANS } from './case_page.mjs';

const assets = new URL('../orchestratorgb/page/', import.meta.url);
const {DRAWS} = await import(new URL('case-desk.js', assets));
const {KEYBOARD_KEYS, KEYBOARD_POSE, KEYBOARD_BAR} = await import(new URL('case-keyboard.js', assets));
const {MOUSE_POSE} = await import(new URL('case-mouse.js', assets));
const {STAND_POSE, STAND_LEDS} = await import(new URL('case-stand.js', assets));
const {PAD_POSE, PAD_PERIMETER, RIM_STEP} = await import(new URL('case-mousepad.js', assets));
const {SECOND_PC_POSE} = await import(new URL('case-second-pc.js', assets));
const {layoutToCase} = await import(new URL('case-fans.js', assets));

const PARTS = ['twelve-fans', 'galleon-100-sd', 'galleon-100-sd-deck', 'nightsword-rgb', 'it8297-strip', 'trident-z-rgb-ddr4', 'st100-rgb',
  'mm700-rgb', 'x570-aorus-xtreme', 'icue-link-psu', 'card-fans'];
const MEMORY = {modules: [{slot: 'DDR4_A1', model: 'Ripjaws V', part: 'F4-3600C14-16GVKA', lit: false}, {slot: 'DDR4_B1', model: 'Ripjaws V', part: 'F4-3600C14-16GVKA', lit: false},
  {slot: 'DDR4_A2', model: 'Trident Z RGB', part: 'F4-3200C14-16GTZR', lit: true}, {slot: 'DDR4_B2', model: 'Trident Z RGB', part: 'F4-3200C14-16GTZR', lit: true}]};
const MACHINE = {machine: '1', live: true, case: '7000d', key: 'a1b2c3d4', devices: [{name: 'AB12-3', kind: 'lx', lights: 18, place: 'front-2', layer: 'outer', air: 'intake',
  size: 120, at: [204.5, 360, 0], up: [0, 1, 0], lit: [1, 0, 0], out: [1, 0, 0], rings: [[90, 1], [90, 1]], colours: null}]};

// A point of the page in a drawing's own frame, by the pose its module stands it at: [x, y, z].
function inFrame({position, rotationY}, [x, y, z]) {
  const a = rotationY * Math.PI / 180, dx = x - position[0], dz = z - position[2];
  return [Math.cos(a) * dx - Math.sin(a) * dz, y - position[1], Math.sin(a) * dx + Math.cos(a) * dz];
}
const mean = spots => [0, 1, 2].map(k => spots.reduce((sum, spot) => sum + spot[k], 0) / spots.length);
const near = (a, b, within = .11) => a.every((v, k) => Math.abs(v - b[k]) <= within);
// What the page has drawn, as numbers: every part's place and every light's picture and colour. Never the things.
function drawn(page) {
  const out = [];
  page.scene.traverse(object => {
    out.push(object.name, ...object.position.toArray(), ...object.quaternion.toArray(), ...object.scale.toArray(), object.visible);
    for (const material of [object.material].flat().filter(Boolean)) {
      out.push(material.emissiveIntensity ?? null, ...(material.color?.toArray() ?? []), ...(material.emissive?.toArray() ?? []));
      for (const map of [material.emissiveMap, material.map]) if (map?.image?.data) out.push(map.image.data.reduce((sum, v) => sum + v, 0));
    }
  });
  return JSON.stringify([out, page.renderer().drawn]);
}
// A page of the PC that has every part and every drawing, sent what its stream sends: the lights' layout and a frame,
// the sticks in their slots, the slave's map.
async function wholePage() {
  const page = await ranPage({desk: {parts: PARTS, draws: DRAWS.filter(name => name !== 'own-pc')}});
  const {layout, frame} = lightingOf(PARTS);
  return {page, layout, send() {
    page.say('lighting-layout', layout); page.say('lighting', frame); page.say('memory', MEMORY); page.say('machines', {machines: [MACHINE]});
    page.say('layout', SAVED_FANS);
    for (let n = 0; n < 3; n++) page.frame();
  }};
}

test('the page says where each light it draws shows, read off each drawing, and asking draws nothing', async () => {
  const {page, layout, send} = await wholePage();
  try {
    const before = page.window.__case.places();
    assert.equal(before.layout, false, 'before the lights\' layout has come the page says so');
    assert.deepEqual(before.lights, {});
    send();
    const still = drawn(page), said = page.window.__case.places(), again = page.window.__case.places();
    assert.equal(drawn(page), still, 'asking changed nothing the page draws, and drew nothing');
    assert.equal(JSON.stringify(again), JSON.stringify(said), 'the page says the same each time it is asked');
    assert.equal(said.layout, true);
    // Each light the page draws, in the layout's order; the fans of the twelve, the deck's screen and the board's own lights are not of them.
    assert.deepEqual(Object.keys(said.lights), ['keyboard', 'deck-keys', 'deck-rings', 'mouse', 'case-strip', 'ram-0', 'ram-1', 'headset-stand', 'mousepad']);
    for (const device of layout.devices.filter(d => d.id in said.lights)) {
      assert.equal(said.lights[device.id].length, device.led_count, `${device.id}: a list for each of its single lights`);
      assert.ok(said.lights[device.id].flat().every(spot => spot.length === 3 && spot.every(Number.isFinite)), `${device.id}: every spot is a point`);
    }

    // The keyboard: one spot for each key the layout names that is drawn, one for each block of the bar, none for a slot of neither.
    const kb = layout.devices.find(d => d.id === 'keyboard'), lights = said.lights.keyboard;
    const slotOf = name => kb.keys.lastIndexOf(name), key = name => inFrame(KEYBOARD_POSE, lights[slotOf(name)][0]);
    lights.forEach((spots, slot) => assert.equal(spots.length, (KEYBOARD_KEYS.includes(kb.keys[slot]) ? 1 : 0) + (kb.bar.includes(slot) ? 1 : 0), `slot ${slot}`));
    assert.equal(lights.flat().length, KEYBOARD_KEYS.length + KEYBOARD_BAR);
    // its own frame: +X the owner's right, +Z toward the owner
    assert.ok(key('Esc')[0] < key('F12')[0] && key('Left')[0] < key('Right')[0] && key('A')[0] < key('L')[0], 'keys run left to right');
    assert.ok(key('Esc')[2] < key('`')[2] && key('`')[2] < key('Q')[2] && key('Q')[2] < key('A')[2] && key('A')[2] < key('Z')[2] && key('Z')[2] < key('Space')[2],
      'rows run from the back to the front');
    for (const spot of lights.flat().map(p => inFrame(KEYBOARD_POSE, p)))
      assert.ok(Math.abs(spot[0]) < 224 && Math.abs(spot[2]) < 80 && spot[1] > 0 && spot[1] < 42, 'every key and block on the keyboard');
    const bar = kb.bar.map(slot => inFrame(KEYBOARD_POSE, lights[slot][0]));
    assert.ok(bar.every((block, j) => j === 0 || block[0] > bar[j - 1][0]), 'the bar\'s blocks run left to right');
    assert.ok(bar.every(block => block[2] < key('Esc')[2]), 'the bar is behind the keys');
    // The deck's keys, row by row from the back-left; each dial's lights top, left, bottom, right as the owner sees the knob.
    const deck = said.lights['deck-keys'].map(spots => inFrame(KEYBOARD_POSE, spots[0]));
    assert.ok(deck[0][0] < deck[1][0] && deck[1][0] < deck[2][0] && deck[0][2] < deck[3][2] && deck[3][2] < deck[9][2], 'deck keys row by row from the back-left');
    assert.ok(deck.every(spot => spot[0] > key('Right')[0]), 'the deck is right of the keys');
    for (let dial = 0; dial < 2; dial++) {
      const [top, left, bottom, right] = said.lights['deck-rings'].slice(4 * dial, 4 * dial + 4).map(spots => inFrame(KEYBOARD_POSE, spots[0]));
      const middle = mean([top, left, bottom, right]);
      assert.ok(top[2] < middle[2] - 8 && bottom[2] > middle[2] + 8 && left[0] < middle[0] - 8 && right[0] > middle[0] + 8, `dial ${dial}: its four lights round it`);
    }

    // The mouse: its front windows ahead of its rear ones (its own +X is its nose), the logo on the palm above them.
    const [front, wheel, logo, rear] = said.lights.mouse.map(spots => spots.map(spot => inFrame(MOUSE_POSE, spot)));
    assert.deepEqual([front.length, wheel.length, logo.length, rear.length], [3, 2, 1, 3]);
    assert.ok(Math.min(...front.map(s => s[0])) > Math.max(...rear.map(s => s[0])), 'the front lights are ahead of the rear ones');
    assert.ok(logo[0][1] > Math.max(...front.map(s => s[1]), ...rear.map(s => s[1])), 'the logo is on top');

    // The strip: on the line the right end facing the front (-Z) is its first LED, then the rest to its thirteenth, then the
    // two after the strip at the left end; its first three on the button's ring too; nothing past them.
    const strip = said.lights['case-strip'];
    assert.deepEqual(strip.map(spots => spots.length), [2, 2, 2, ...Array(12).fill(1), ...Array(49).fill(0)]);
    const line = strip.slice(0, 15).map(spots => spots[0]);
    assert.ok(line.every(spot => near(spot, [line[0][0], line[0][1], spot[2]])), 'the line is straight across the front');
    assert.ok(line.every((spot, led) => led === 0 || spot[2] > line[led - 1][2]), 'from its first LED at the right end to the left end');
    const [tenThirty, oneThirty, fourThirty] = strip.slice(0, 3).map(spots => spots[1]);
    assert.ok(Math.abs(tenThirty[0] - oneThirty[0]) < .5 && Math.abs(oneThirty[0] - fourThirty[0]) < .5, 'on a ring facing the front');
    assert.ok(Math.abs(tenThirty[1] - oneThirty[1]) < .2 && tenThirty[2] - oneThirty[2] > 8, 'half past ten left of half past one, as high');
    assert.ok(Math.abs(oneThirty[2] - fourThirty[2]) < .2 && oneThirty[1] - fourThirty[1] > 8, 'half past four under half past one');
    assert.ok(mean([tenThirty, oneThirty, fourThirty])[1] < line[0][1], 'the button is under the line');

    // The sticks: from the first light at the top end down the bar, each stick in a slot of its own.
    for (const id of ['ram-0', 'ram-1']) {
      const bar = said.lights[id].map(spots => spots[0]);
      assert.ok(bar.every((spot, led) => led === 0 || (spot[1] < bar[led - 1][1] && near(spot, [bar[0][0], spot[1], bar[0][2]]))), `${id}: down its bar from the top`);
    }
    assert.ok(Math.abs(said.lights['ram-0'][0][0][0] - said.lights['ram-1'][0][0][0]) > 5, 'two slots');

    // The stand: its eight round the foot from the back middle, clockwise seen from above, the logo up the post.
    const stand = said.lights['headset-stand'].map(spots => inFrame(STAND_POSE, spots[0]));
    const logoAt = STAND_LEDS.findIndex(led => led.s === null);
    stand.forEach((spot, led) => assert.ok(led === logoAt ? spot[1] > 150 : spot[1] < 5 && Math.hypot(spot[0], spot[2]) > 55, `stand light ${led}`));
    // (its own -Z is its back: the angle from there, clockwise seen from above, is atan2(x, -z))
    const round = stand.filter((_, led) => led !== logoAt).map(([x, , z]) => (Math.atan2(x, -z) * 180 / Math.PI + 360) % 360);
    const on = round.map(a => ((a - round[0]) % 360 + 360) % 360);
    assert.ok(Math.min(round[0], 360 - round[0]) < 1 && on.every((a, i) => i === 0 || a > on[i - 1]), 'from the back middle, clockwise from above');

    // The pad: its rim's two lights along the rim a spot a step, the long run the first's; the logo on the box at its back.
    const [run, end, mark] = said.lights.mousepad.map(spots => spots.map(spot => inFrame(PAD_POSE, spot)));
    assert.equal(run.length + end.length, Math.round(PAD_PERIMETER / RIM_STEP));
    assert.ok(run.length > end.length && end.length > 0 && mark.length === 1);
    assert.ok([...run, ...end].every(([x, y, z]) => y > 1 && y < 4 && (Math.abs(Math.abs(x) - 610) < 32 || Math.abs(Math.abs(z) - 305) < 32)), 'on the rim');
    assert.ok(mean(end)[0] > 400 && mean(end)[2] > 0, 'the second at the front-right corner');
    assert.ok(mark[0][1] > 15 && mark[0][2] < -280, 'the logo on top of the box at the back');

    // The twelve fans' middles, where the saved layout stands them; the other PC's case where its module stands it.
    for (const [id, pose] of Object.entries(SAVED_FANS.fans)) assert.ok(near(said.fans[id], layoutToCase(pose.position)), id);
    const m = said.cases.second;
    assert.ok(near([m[12], m[13], m[14]], SECOND_PC_POSE.position, 1e-6) && near([m[0], m[8]], [Math.cos(SECOND_PC_POSE.rotationY * Math.PI / 180),
      Math.sin(SECOND_PC_POSE.rotationY * Math.PI / 180)], 1e-9), 'the other PC\'s case where the page stands it');
    assert.equal(said.cases.own, undefined);
  } finally {page.close();}
});

test('a PC in its own map\'s case stands in the main place, and a light the layout does not describe as drawn has no place', async () => {
  const page = await ranPage({desk: {parts: ['icue-link-hub', 'galleon-100-sd', 'nightsword-rgb'], draws: ['own-pc', 'keyboard', 'mouse']}});
  try {
    const {layout} = lightingOf(['galleon-100-sd', 'nightsword-rgb']);
    layout.devices.find(d => d.id === 'mouse').led_count = 5;
    let next = 0;
    for (const device of layout.devices) {device.first_led = next; next += device.led_count;}
    layout.led_total = next;
    page.say('lighting-layout', layout);
    for (let n = 0; n < 2; n++) page.frame();
    const said = page.window.__case.places();
    assert.deepEqual(Object.keys(said.lights), ['keyboard'], 'a mouse said to have five lights is not the drawn one');
    assert.deepEqual(said.fans, {});
    assert.deepEqual(Object.keys(said.cases), ['own']);
    assert.deepEqual(said.cases.own, [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1], 'its case\'s millimetres are the page\'s');
  } finally {page.close();}
});
