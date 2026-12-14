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
// ring at its foot and its logo up the post; the pad's rim lights on its rim. And where each
// screen the page shows a picture on stands: the monitor's picture along its curve, the
// deck's screen and each key's picture, the round screen on the other PC's cooler, each
// from its top left as it is seen upright. And asking draws nothing: every part of the
// scene, every light's picture and the renderer stand as they were.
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
const {MONITOR_POSE, MONITOR_SCREEN} = await import(new URL('case-monitor.js', assets));
const {TITAN_SCREEN} = await import(new URL('case-titan.js', assets));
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
const apart = (a, b) => Math.hypot(...a.map((v, k) => v - b[k]));
const KEY_NAMES = Array.from({length: 12}, (_, k) => `deck-key-${k}`);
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

    // The screens: the monitor's picture, the deck's screen and keys, the other PC's cooler's, and nothing else.
    assert.deepEqual(Object.keys(said.screens), ['monitor', 'deck-screen', ...KEY_NAMES, 'second-cooler']);
    assert.deepEqual(Object.keys(before.screens), Object.keys(said.screens), 'where the screens stand does not wait for the lights\' layout');
    for (const [name, screen] of Object.entries(said.screens)) {
      assert.deepEqual(Object.keys(screen), ['grid', 'round', 'pixels'], name);
      assert.ok(screen.grid.length >= 2 && screen.grid.every(row => row.length === screen.grid[0].length && row.every(p => p.length === 3 && p.every(Number.isFinite))), `${name}: rows of points`);
    }
    // The monitor's, in its own frame (+X the owner's right, +Y up, +Z toward the owner): a point at each step of its curve,
    // the top row first, each row from the owner's left; every point on the round the glass is bent on.
    const glass = said.screens.monitor, rows = glass.grid.map(row => row.map(p => inFrame(MONITOR_POSE, p)));
    assert.deepEqual([glass.round, glass.pixels, rows.length, rows[0].length], [false, [5120, 2160], 2, MONITOR_SCREEN.segments + 1]);
    rows.forEach((row, j) => row.forEach(([x, y, z], i) => {
      assert.ok(Math.abs(y - (j === 0 ? MONITOR_SCREEN.top : MONITOR_SCREEN.bottom)) < .11, 'the top row at the picture\'s top, the bottom at its bottom');
      assert.ok(i === 0 || x > row[i - 1][0], 'from the owner\'s left to their right');
      assert.ok(Math.abs(Math.hypot(x, z - MONITOR_SCREEN.radius) - MONITOR_SCREEN.radius) < .2, 'on the round');
    }));
    assert.ok(rows[0][0][2] > rows[0][MONITOR_SCREEN.segments / 2][2] + 60, 'its ends stand in front of its middle');
    const along = rows[0].slice(1).reduce((sum, p, i) => sum + apart(p, rows[0][i]), 0);
    assert.ok(Math.abs(along - MONITOR_SCREEN.width) < .5 && Math.abs(along / (MONITOR_SCREEN.top - MONITOR_SCREEN.bottom) - 5120 / 2160) < .01, 'as wide along its curve as the picture, in the picture\'s shape');
    // The deck's, in the keyboard's frame: each a flat picture's four corners, its top toward the dials (the back).
    const corners = name => said.screens[name].grid.map(row => row.map(p => inFrame(KEYBOARD_POSE, p)));
    for (const name of ['deck-screen', ...KEY_NAMES]) {
      const [[topLeft, topRight], [bottomLeft, bottomRight]] = corners(name);
      assert.deepEqual([said.screens[name].round, said.screens[name].pixels, said.screens[name].grid.length, said.screens[name].grid[0].length], [false, null, 2, 2], name);
      assert.ok(topLeft[0] < topRight[0] && bottomLeft[0] < bottomRight[0] && topLeft[2] < bottomLeft[2] && topRight[2] < bottomRight[2], `${name}: upright as the owner sees it`);
      assert.ok(Math.abs(topLeft[0] - bottomLeft[0]) < .11 && Math.abs(topLeft[2] - topRight[2]) < .11, `${name}: square to the keyboard`);
    }
    const [[stripLeft, stripRight], [stripFoot]] = corners('deck-screen');
    assert.ok(Math.abs(apart(stripLeft, stripRight) / apart(stripLeft, stripFoot) - 720 / 384) < .02, 'the screen in its picture\'s shape');
    assert.ok(stripFoot[2] < Math.min(...KEY_NAMES.map(name => corners(name)[0][0][2])), 'the screen behind the keys');
    KEY_NAMES.forEach((name, k) => {
      const [[topLeft, topRight], [bottomLeft]] = corners(name), all = said.screens[name].grid.flat();
      assert.ok(Math.abs(apart(topLeft, topRight) - apart(topLeft, bottomLeft)) < .2 && apart(topLeft, topRight) > 15 && apart(topLeft, topRight) < 18, `${name}: a square the size of its cushion`);
      assert.ok(near(mean(all), said.lights['deck-keys'][k][0], .16), `${name}: where that key's light is`);
    });
    // The cooler's, in the other PC's case: the square its round picture fills, upright, facing the glass side.
    const cooler = said.screens['second-cooler'], [[coolLeft, coolRight], [coolFoot, coolFar]] = cooler.grid.map(row => row.map(p => inFrame(SECOND_PC_POSE, p)));
    assert.deepEqual([cooler.round, cooler.pixels], [true, [480, 480]]);
    assert.ok(Math.abs(apart(coolLeft, coolRight) - TITAN_SCREEN.visibleDiameter) < .2 && Math.abs(apart(coolLeft, coolFoot) - TITAN_SCREEN.visibleDiameter) < .2, 'as wide and as high as the picture');
    assert.ok(Math.abs(coolLeft[1] - coolFoot[1] - TITAN_SCREEN.visibleDiameter) < .2 && Math.abs(coolLeft[1] - coolRight[1]) < .11 && near([coolFoot[0], coolFoot[2]], [coolLeft[0], coolLeft[2]]), 'upright: its top straight above its bottom');
    // (to someone facing it, right x up is the way it faces: the case's own +Z, its glass side)
    const right = coolRight.map((v, k) => v - coolLeft[k]), up = coolLeft.map((v, k) => v - coolFoot[k]);
    const out = [right[1] * up[2] - right[2] * up[1], right[2] * up[0] - right[0] * up[2], right[0] * up[1] - right[1] * up[0]];
    assert.ok(out[2] > .99 * Math.hypot(...out), 'not mirrored: it faces the glass side');
    assert.ok(near(mean([coolLeft, coolRight, coolFoot, coolFar]), mean([coolLeft, coolFar])), 'a flat square');
  } finally {page.close();}
});

test('a screen is said only while its drawing stands: the other PC\'s cooler goes with the case it is drawn in', async () => {
  const seen = async caseName => {
    const {page, layout} = await wholePage();
    try {
      page.say('lighting-layout', layout); page.say('machines', {machines: [{...MACHINE, case: caseName}]});
      for (let n = 0; n < 3; n++) page.frame();
      const said = page.window.__case.places();
      return {screens: Object.keys(said.screens).filter(name => !name.startsWith('deck-')), cases: Object.keys(said.cases)};
    } finally {page.close();}
  };
  assert.deepEqual(await seen('7000d'), {screens: ['monitor', 'second-cooler'], cases: ['second']});
  // a map that names a case the page has no drawing of: the plain box stands there, and the furnished case is put away with its cooler
  assert.deepEqual(await seen('plain'), {screens: ['monitor'], cases: ['second']});
});

test('each screen\'s grid lies on its picture as its drawing maps the picture', async () => {
  const T = await import(new URL('vendor/three/three.module.min.js', assets));
  const {createCaseMonitor, monitorScreenGrid} = await import(new URL('case-monitor.js', assets));
  const {createCaseKeyboard, keyboardScreens} = await import(new URL('case-keyboard.js', assets));
  const {createSecondCooler, coolerScreenGrid} = await import(new URL('case-second-cooler.js', assets));
  const attr = (geometry, name) => {const a = geometry.attributes[name]; return Array.from({length: a.count}, (_, i) => Array.from({length: a.itemSize}, (__, c) => a.getComponent(i, c)));};
  // a number of the picture (u or v) as a flat function of where on the drawing it is, fitted to the drawing's own points
  function fit(points, values) {
    const n = 4, A = Array.from({length: n}, () => Array(n + 1).fill(0));
    points.forEach((p, k) => {const row = [1, ...p]; for (let i = 0; i < n; i++) {for (let j = 0; j < n; j++) A[i][j] += row[i] * row[j]; A[i][n] += row[i] * values[k];}});
    for (let i = 0; i < n; i++) A[i][i] += 1e-9;
    for (let k = 0; k < n; k++) {
      let best = k; for (let r = k + 1; r < n; r++) if (Math.abs(A[r][k]) > Math.abs(A[best][k])) best = r;
      [A[k], A[best]] = [A[best], A[k]];
      for (let r = 0; r < n; r++) if (r !== k) {const by = A[r][k] / A[k][k]; for (let c = 0; c <= n; c++) A[r][c] -= by * A[k][c];}
    }
    const x = A.map((row, k) => row[n] / row[k]);
    return p => x[0] + x[1] * p[0] + x[2] * p[1] + x[3] * p[2];
  }
  const corners = ([[topLeft, topRight], [bottomLeft, bottomRight]]) => [topLeft, topRight, bottomLeft, bottomRight];
  const WANT = [[0, 1], [1, 1], [0, 0], [1, 0]];          // a picture's own (u, v up) at its top left, top right, bottom left, bottom right
  const lies = (got, what) => got.forEach((uv, k) => assert.ok(near(uv, WANT[k], 2e-3), `${what}: corner ${k} shows the picture's ${uv.map(v => v.toFixed(3))}`));

  // the monitor: every point of the grid is a point of the picture's own mesh, with that point's u (0 at the left) and v (1 on top)
  {
    const view = createCaseMonitor(T), said = monitorScreenGrid(view), at = attr(view.screen.geometry, 'position'), uv = attr(view.screen.geometry, 'uv');
    assert.equal(said.of === view.screen, true);
    said.grid.forEach((row, j) => row.forEach((p, i) => {
      const k = at.reduce((best, q, n) => apart(q, p) < apart(at[best], p) ? n : best, 0);
      assert.ok(apart(at[k], p) < 1e-3 && near(uv[k], [i / (row.length - 1), j === 0 ? 1 : 0], 1e-6), `monitor ${j}, ${i}`);
    }));
  }
  // the deck: the screen's strip by its own picture, each key by its own cell of the keys' sheet
  {
    const dot = () => new T.DataTexture(new Uint8Array([0, 0, 0, 255]), 1, 1, T.RGBAFormat);
    const view = createCaseKeyboard(T, {faces: dot(), strip: dot()}), said = keyboardScreens(view);
    let lcd = null, faces = null;
    view.root.traverse(o => {if (o.isMesh && o.material === view.lcd) lcd = o; if (o.isMesh && o.material === view.deck.faces) faces = o;});
    const strip = attr(lcd.geometry, 'position'), stripUv = attr(lcd.geometry, 'uv');
    const u = fit(strip, stripUv.map(x => x[0])), v = fit(strip, stripUv.map(x => x[1]));
    lies(corners(said['deck-screen'].grid).map(p => [u(p), v(p)]), 'the deck\'s screen');
    const at = attr(faces.geometry, 'position'), cell = attr(faces.geometry, 'uv1'), each = view.deck.caps.each;
    for (let k = 0; k < 12; k++) {
      const points = at.slice(k * each, (k + 1) * each), uv = cell.slice(k * each, (k + 1) * each), col = k % 3, row = Math.floor(k / 3);
      const u = fit(points, uv.map(x => x[0])), v = fit(points, uv.map(x => x[1]));
      // (the keys' sheet: key k in column k % 3 and row k / 3 from its top, each a third across and a quarter down)
      lies(corners(said[`deck-key-${k}`].grid).map(p => [u(p) * 3 - col, (v(p) - (1 - (row + 1) / 4)) * 4]), `deck key ${k}`);
    }
  }
  // the cooler: through the turn its texture is given (case-second-screen.js: about its middle, by `turn`), as built and at every quarter
  {
    const cooler = createSecondCooler(T), at = attr(cooler.screen.mesh.geometry, 'position'), uv = attr(cooler.screen.mesh.geometry, 'uv');
    const u = fit(at, uv.map(x => x[0])), v = fit(at, uv.map(x => x[1]));
    assert.ok([0, 180].includes(cooler.screen.turn));
    for (const turn of [cooler.screen.turn, 0, 90, 180, 270]) {
      const texture = new T.Texture(); texture.center.set(.5, .5); texture.rotation = turn * Math.PI / 180; texture.updateMatrix();
      const shows = p => new T.Vector2(u(p), v(p)).applyMatrix3(texture.matrix).toArray();
      lies(corners(coolerScreenGrid({mesh: cooler.screen.mesh, turn}).grid).map(shows), `the cooler's screen turned ${turn}`);
    }
  }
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
    assert.deepEqual(Object.keys(said.screens), ['deck-screen', ...KEY_NAMES], 'only the screens that stand on this page: no monitor, no other PC');
  } finally {page.close();}
});
