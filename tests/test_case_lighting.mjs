// The Fans view on the RGB viewer's self-describing lighting stream
// (rgb8-lights-v1) and the motherboard, mouse and USB socket it draws. Frames
// are built here from the documented format, not from this project's code;
// synthetic colours and ids only, no browser, network or household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import {counted} from './build_work.mjs';

const assets = new URL('../ledlab/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {decodeLighting, validLightingLayout, LiveConnection} = await import(new URL('case-live.js', assets));
const {paintLights, stripReadout, lightWords, lightSwatch, listedLights} = await import(new URL('case-lights.js', assets));
const {createCaseModel, IO_WINDOW, SLOT_COVERS, SLOT_PLANE} = await import(new URL('case-model.js', assets));
const {CASE_MOUNTS, createCaseFan, caseToLayout} = await import(new URL('case-fans.js', assets));
const {createCaseMouse, setMouseCable, MOUSE_POSE} = await import(new URL('case-mouse.js', assets));
const {createCaseBoard, usbSocketFor, USB_SOCKETS, BOARD_REAR, BOARD_TOP, BOARD_FACE, DIMM_SLOTS, DIMM_RUN, PCIE_SLOTS} = await import(new URL('case-board.js', assets));
const {createCaseGpus, gpuInfo, gpuStatus, GPUS, FITTED_COVERS, CARD_FRAME, R9700_DIMENSIONS} = await import(new URL('case-gpus.js', assets));
const {createCaseCpu, cpuStatus, CPU_INFO, CPU_DIMENSIONS} = await import(new URL('case-cpu.js', assets));
const {createCaseRam, setRamModules, setRamSlots, paintCaseRam, fillRamLight, RAM_MODELS, DIMM_LENGTH} = await import(new URL('case-ram.js', assets));
const {createCaseAntenna, setAntennaCable, antennaStatus, ANTENNA_USB, ANTENNA_DIMENSIONS, ANTENNA_LIGHT, ANTENNA_INFO} = await import(new URL('case-antenna.js', assets));
const {createCaseStand, setStandCable, paintCaseStand, standStatus, STAND_USB, STAND_INFO, STAND_DIMENSIONS, STAND_LEDS, PERIMETER} = await import(new URL('case-stand.js', assets));
const {createCaseMousepad, paintCaseMousepad, setPadCable, padStatus, mousePadPort, PAD_HUB_PORTS, padRimColor, padToCase, caseToPad, onPad,
  PAD_USB, PAD_INFO, PAD_DIMENSIONS, PAD_POSE, PAD_LEDS, PAD_PERIMETER, FRONT_RIGHT} = await import(new URL('case-mousepad.js', assets));
const {createCaseKeyboard} = await import(new URL('case-keyboard.js', assets));

// ---- the documented format ---------------------------------------------------
const QX = new Set(['fan-1', 'fan-2', 'fan-4', 'fan-6', 'fan-13', 'fan-15', 'fan-18']);
const zones = list => {let start = 0; return list.map(([name, count, extra = {}]) => {const z = {name, start, count, ...extra}; start += count; return z;});};
function layoutOf(devices, revision) {
  let first = 0;
  const placed = devices.map(d => {const device = {...d, first_led: first}; first += d.led_count; return device;});
  return {format: 'rgb8-lights-v1', revision, led_total: first, devices: placed};
}
// Twenty lights (569 LEDs) in a deliberately different order from the engine's, so
// nothing can lean on an order; `extra` adds lights.
function todaysLights(extra = []) {
  const fans = Object.keys(CASE_MOUNTS).reverse().map(id => QX.has(id)
    ? {id, kind: 'fan', name: `Synthetic ${id}`, led_count: 34, channel: Number(id.slice(4)), model: 'QX', zones: zones([['front outer ring', 12], ['back outer ring', 12], ['front inner ring', 6], ['back inner ring', 4]])}
    : {id, kind: 'fan', name: `Synthetic ${id}`, led_count: 18, channel: Number(id.slice(4)), model: 'LX', zones: zones([['outer ring', 12], ['inner ring', 6]])});
  return [
    {id: 'ram-1', kind: 'ram', name: 'RAM stick (far)', led_count: 5, position: 'far', slot: 'DDR4_B2'},
    {id: 'case-strip', kind: 'strip', name: 'Front strip', led_count: 64, zones: zones([['strip', 13], ['downstream', 51, {mapped: false}]])},
    ...fans.slice(0, 5),
    {id: 'keyboard', kind: 'keyboard', name: 'Keyboard', led_count: 142, keys: Array.from({length: 142}, (_, i) => i < 4 ? null : `K${i}`)},
    {id: 'mouse', kind: 'mouse', name: 'Mouse', led_count: 4, zones: zones([['front windows', 1], ['scroll wheel', 1], ['palm logo', 1], ['rear bar', 1]])},
    ...fans.slice(5),
    {id: 'deck-keys', kind: 'keypad', name: 'Deck keys', led_count: 12, grid: {columns: 3, rows: 4, order: 'row-major'}},
    {id: 'deck-rings', kind: 'dial-rings', name: 'Deck dial rings', led_count: 8, zones: zones([['left dial', 4], ['right dial', 4]])},
    {id: 'deck-lcd', kind: 'lcd', name: 'Deck LCD', led_count: 1, width: 720, height: 384},
    {id: 'ram-0', kind: 'ram', name: 'RAM stick (near)', led_count: 5, position: 'near', slot: 'DDR4_A2', future_field: {anything: true}},
    ...extra,
  ];
}
// One frame: version 1, the revision's four bytes, one availability bit per
// light in layout order, then every LED's R, G, B in layout order.
function encode(layout, colorOf, available = () => true, revision = layout.revision) {
  const mask = Math.ceil(layout.devices.length / 8), bytes = new Uint8Array(5 + mask + 3 * layout.led_total);
  bytes[0] = 1;
  for (let i = 0; i < 4; i++) bytes[1 + i] = parseInt(revision.slice(i * 2, i * 2 + 2), 16);
  let offset = 5 + mask;
  layout.devices.forEach((device, i) => {
    const live = available(device.id);
    if (live) bytes[5 + (i >> 3)] |= 1 << (i & 7);
    for (let led = 0; led < device.led_count; led++, offset += 3) if (live) bytes.set(colorOf(device.id, led), offset);
  });
  return Buffer.from(bytes).toString('base64');
}
const hash = id => [...id].reduce((h, c) => (h * 31 + c.charCodeAt(0)) & 0xff, 7);
const colorOf = (id, led) => [(hash(id) + led * 7) & 0xff, (led * 13 + 1) & 0xff, (255 - hash(id) - led) & 0xff];

// A stream double: what the page's EventSource would deliver.
class Source {
  constructor() {this.listeners = new Map(); this.closed = false;}
  addEventListener(type, callback) {this.listeners.set(type, callback);}
  emit(type, value, lastEventId = '') {this.listeners.get(type)?.({data: typeof value === 'string' ? value : JSON.stringify(value), lastEventId});}
  close() {this.closed = true;}
}
function connect(handlers = {}) {
  const sources = [], seen = {lights: [], states: [], layouts: [], offline: 0};
  const connection = new LiveConnection({
    onLighting: lights => seen.lights.push(lights), onLightingLayout: l => seen.layouts.push(l), onLightingState: s => seen.states.push(s),
    onMotion() {}, onLayout() {}, onLayoutError() {}, onOffline: () => seen.offline++,
    createSource: () => {const source = new Source(); sources.push(source); return source;},
    now: () => 0, schedule: () => 1, cancel() {}, ...handlers});
  connection.start();
  return {connection, source: sources[0], seen};
}
const pose = id => {
  const {position} = CASE_MOUNTS[id], x = position[0];
  return {position: caseToLayout(position), rotation: Math.abs(x) > 200 ? [0, 90, 0] : position[1] < 60 ? [-90, 0, 0] : [0, 0, 0], airflow: -1};
};
function scene(devices = todaysLights()) {
  const fanViews = new Map(Object.keys(CASE_MOUNTS).map(id => [id, createCaseFan(T, {id, model: QX.has(id) ? 'QX' : 'LX', channel: Number(id.slice(4)), led_count: QX.has(id) ? 34 : 18}, pose(id))]));
  const rack = createCaseRam(T); setRamSlots(T, rack, devices);
  return {fanViews, model: createCaseModel(T), mouse: createCaseMouse(T), rams: rack.sticks, stand: createCaseStand(T), pad: createCaseMousepad(T),
    keyboard: createCaseKeyboard(T)};
}

// ---- the reader --------------------------------------------------------------
test('a frame is sliced by its layout: every light, every LED byte, its availability bit', () => {
  const layout = layoutOf(todaysLights(), 'f8c0b403');
  assert.ok(validLightingLayout(layout));
  assert.deepEqual([layout.devices.length, layout.led_total], [20, 569]);
  const lights = decodeLighting(encode(layout, colorOf, id => id !== 'fan-3' && id !== 'keyboard'), layout);
  assert.equal(lights.size, layout.devices.length);
  for (const device of layout.devices) {
    const light = lights.get(device.id), live = device.id !== 'fan-3' && device.id !== 'keyboard';
    assert.equal(light.status, live ? 'ok' : 'unavailable', device.id);
    assert.deepEqual(light.colors, live ? Array.from({length: device.led_count}, (_, led) => colorOf(device.id, led)) : null, device.id);
    assert.equal(light.kind, device.kind);
  }
  assert.deepEqual(lights.get('ram-0').future_field, {anything: true}, 'unknown fields pass through untouched');
  assert.throws(() => decodeLighting(encode(layout, colorOf).slice(0, -8), layout), /does not match/);
});

test('a layout with a new light of an unknown kind decodes, lists and swatches it', () => {
  const layout = layoutOf(todaysLights([{id: 'cooler', kind: 'unknown', name: 'cooler', led_count: 8}]), '0badc0de');
  assert.equal(layout.devices.length, 21);
  const lights = decodeLighting(encode(layout, colorOf), layout), cooler = lights.get('cooler');
  assert.equal(cooler.kind, 'unknown');
  assert.deepEqual(cooler.colors, Array.from({length: 8}, (_, led) => colorOf('cooler', led)));
  const listed = listedLights(layout, new Set(Object.keys(CASE_MOUNTS)));
  assert.equal(listed[0].id, 'case-strip');
  assert.deepEqual(listed.map(d => d.id).sort(), ['case-strip', 'cooler', 'deck-keys', 'deck-lcd', 'deck-rings', 'keyboard', 'mouse', 'ram-0', 'ram-1']);
  assert.deepEqual(lightWords(cooler, undefined), {state: 'live', text: 'Live'});
  assert.match(lightSwatch(cooler), /^linear-gradient\(90deg,rgb\(/);
  // A fan the view has no mount for is listed rather than dropped.
  const newFan = layoutOf(todaysLights([{id: 'fan-19', kind: 'fan', name: 'New fan', led_count: 18}]), '0badc0df');
  assert.ok(listedLights(newFan, new Set(Object.keys(CASE_MOUNTS))).some(d => d.id === 'fan-19'));
});

test('a frame for another revision is skipped until its layout arrives', () => {
  const old = layoutOf(todaysLights(), 'aaaaaaaa'), next = layoutOf(todaysLights([{id: 'cooler', kind: 'unknown', name: 'cooler', led_count: 8}]), 'bbbbbbbb');
  assert.equal(decodeLighting(encode(next, colorOf), old), null);
  const {source, seen} = connect();
  source.emit('lighting', encode(old, colorOf));
  assert.equal(seen.lights.length, 0, 'no layout yet: the frame waits');
  source.emit('lighting-layout', old); source.emit('lighting', encode(old, colorOf));
  assert.equal(seen.lights.length, 1);
  source.emit('lighting', encode(next, colorOf));
  assert.equal(seen.lights.length, 1, 'packed for a newer layout: skipped, not misread');
  assert.equal(seen.offline, 1, 'and not treated as a failure');
  source.emit('lighting-layout', next); source.emit('lighting', encode(next, colorOf));
  assert.equal(seen.lights.length, 2);
  assert.equal(seen.lights[1].get('cooler').status, 'ok');
});

test('an inconsistent layout is never used to slice a frame and never breaks the page', () => {
  const layout = layoutOf(todaysLights(), 'cccccccc');
  for (const broken of [{...layout, led_total: layout.led_total + 1}, {...layout, revision: 'nothex!!'},
    {...layout, devices: layout.devices.map((d, i) => i === 3 ? {...d, first_led: d.first_led + 1} : d)},
    {...layout, devices: [...layout.devices, layout.devices[0]]}, {...layout, devices: null}]) {
    assert.equal(validLightingLayout(broken), false);
    const {source, seen} = connect();
    source.emit('lighting-layout', broken); source.emit('lighting', encode(layout, colorOf));
    assert.equal(seen.lights.length, 0); assert.equal(seen.layouts.at(-1), null); assert.equal(seen.offline, 1);
  }
});

// ---- the view on the new events alone ----------------------------------------
test('a stream with only the lighting events lights all twelve fans, the strip, its tail, the mouse and the RAM', () => {
  const layout = layoutOf(todaysLights(), 'f8c0b403'), views = scene();
  // The positions after the strip: the first two show at the left end of the line.
  const color = (id, led) => id === 'case-strip' && led >= 13 ? [40, 90, 200] : colorOf(id, led);
  const {source, seen} = connect();
  assert.equal(source.listeners.has('colors'), false, 'the legacy frame is not read');
  // The keyboard on its onboard lighting: the engine does not see it, so its bit is clear.
  source.emit('lighting-layout', layout); source.emit('lighting', encode(layout, color, id => id !== 'keyboard'));
  source.emit('lighting-state', {revision: layout.revision, devices: {keyboard: {mode: 'onboard', status: 'unavailable', reason: 'onboard lighting selected'}}});
  const live = paintLights(T, views, seen.lights.at(-1));
  assert.deepEqual(live, {fans: 12, strip: true, tail: true, mouse: true, ram: 2, stand: false, pad: false, keyboard: false});
  views.rams.forEach((view, id) => assert.ok(view.live && view.material.emissiveIntensity > 0, id));
  views.fanViews.forEach(view => assert.ok(view.live && view.average.some(v => v > 0), view.fan.id));
  // The line's left end is those positions' colour; the strip itself runs on from there to LED 0 at the right.
  const px = t => Array.from(views.model.lighting.strip.data.slice(t * 4, t * 4 + 3));
  assert.ok(px(0)[2] > 150 && px(0)[2] > px(59)[2], 'the left end shows the positions after the strip');
  assert.ok(px(59).some(v => v > 0), 'the right end is lit by the strip');
  views.mouse.leds.forEach((material, i) => assert.ok(material.color.getHex() !== 0, `mouse zone ${i}`));
  assert.deepEqual(lightWords(seen.lights.at(-1).get('keyboard'), seen.states.at(-1).devices.keyboard), {state: 'onboard', text: 'Showing its own lighting'});
  // Positions after the strip need not agree: each of the first two is shown as itself.
  // (The keyboard is not live: its synthetic keys cover its LEDs but name no key it draws.)
  const mixed = decodeLighting(encode(layout, (id, led) => id === 'case-strip' && led >= 13 ? [led, 0, 0] : colorOf(id, led)), layout);
  assert.deepEqual(paintLights(T, views, mixed), {fans: 12, strip: true, tail: true, mouse: true, ram: 2, stand: false, pad: false, keyboard: false});
  // With the names the GALLEON gives its keys it is: the same light, two of its slots named for real keys.
  const named = layoutOf(todaysLights().map(d => d.id === 'keyboard' ? {...d, keys: d.keys.map((k, i) => i === 4 ? 'Esc' : i === 5 ? 'A' : k)} : d), 'f8c0b404');
  assert.equal(paintLights(T, views, decodeLighting(encode(named, colorOf), named)).keyboard, true);
  assert.ok(views.keyboard.live);
});

test('a stale heartbeat and an unavailable engine blank every light', () => {
  const layout = layoutOf(todaysLights(), 'f8c0b403'), views = scene();
  const {source, seen} = connect();
  source.emit('lighting-layout', layout); source.emit('lighting', encode(layout, colorOf));
  assert.equal(paintLights(T, views, seen.lights.at(-1)).fans, 12);
  source.emit('heartbeat', {colors_age_ms: 5000});
  assert.equal(seen.lights.at(-1).size, 0);
  assert.deepEqual(paintLights(T, views, seen.lights.at(-1)), {fans: 0, strip: false, tail: false, mouse: false, ram: 0, stand: false, pad: false, keyboard: false});
  views.fanViews.forEach(view => assert.deepEqual(view.average, [0, 0, 0]));
  assert.ok(views.mouse.leds.every(m => m.color.getHex() === 0));
  views.rams.forEach((view, id) => assert.ok(!view.live && view.material.emissiveIntensity === 0 && view.light.data.every(v => v === 0), id));
  source.emit('heartbeat', {colors_age_ms: null});
  assert.equal(seen.lights.at(-1).size, 0);
  // The engine's own all-unavailable frame reads as offline, not as off.
  const dark = decodeLighting(encode(layout, colorOf, () => false), layout);
  assert.deepEqual(paintLights(T, views, dark), {fans: 0, strip: false, tail: false, mouse: false, ram: 0, stand: false, pad: false, keyboard: false});
  assert.deepEqual(lightWords(dark.get('ram-0'), {mode: 'scene', status: 'unavailable', reason: 'Engine unavailable'}), {state: 'offline', text: 'Offline'});
  assert.deepEqual(lightWords(dark.get('ram-0'), {mode: 'off'}), {state: 'off', text: 'Off'});
  assert.equal(lightSwatch(dark.get('ram-0')), 'none');
});

test("the strip's zones come from the layout", () => {
  const colors = Array.from({length: 20}, (_, i) => [i, 0, 0]);
  const zoned = stripReadout({status: 'ok', colors, zones: [{name: 'strip', start: 0, count: 15}, {name: 'downstream', start: 15, count: 5}]});
  assert.deepEqual([zoned.colors.length, zoned.tail], [15, colors.slice(15)]);
  assert.equal(stripReadout({status: 'ok', colors}).colors.length, 20, 'no zones: every LED is the strip');
  assert.deepEqual(stripReadout({status: 'ok', colors}).tail, [], 'and nothing comes after it');
  assert.equal(stripReadout({status: 'unavailable', colors: null}).status, 'unavailable');
});

// ---- the RAM -------------------------------------------------------------------
// A board's report: an unlit Ripjaws V and a lit Trident Z RGB per channel.
const MEMORY = {modules: [{slot: 'DDR4_A1', model: 'Ripjaws V', part: 'F4-3600C14-16GVKA', lit: false},
  {slot: 'DDR4_B1', model: 'Ripjaws V', part: 'F4-3600C14-16GVKA', lit: false},
  {slot: 'DDR4_A2', model: 'Trident Z RGB', part: 'F4-3200C14-16GTZR', lit: true},
  {slot: 'DDR4_B2', model: 'Trident Z RGB', part: 'F4-3200C14-16GTZR', lit: true}]};

test('every stick the board reports stands life size in its slot, the lit ones tied to their lights', () => {
  const rack = createCaseRam(T);
  assert.equal(setRamModules(T, rack, MEMORY).length, 2 * 4 + 2 * 7, "every new stick hands back its logos: the Trident Z's on its front and top, the Ripjaws V's on both faces and its top");
  assert.equal(rack.sticks.size, 0, 'no light names a slot yet');
  assert.equal(setRamSlots(T, rack, todaysLights()).length, 0, 'the lights take the sticks already standing');
  assert.deepEqual([...rack.sticks].map(([id, view]) => [id, view.slot]).sort(), [['ram-0', 'DDR4_A2'], ['ram-1', 'DDR4_B2']]);
  for (const {slot, model} of MEMORY.modules) {
    const view = rack.slots.get(slot), size = RAM_MODELS[model], box = new T.Box3(), extent = new T.Vector3();
    view.root.updateMatrixWorld(true);
    view.root.traverse(o => {if (o.isMesh) box.expandByObject(o);});
    box.getSize(extent);
    assert.equal(view.model, model);
    assert.equal(Boolean(view.material), size.lit, `${slot}: only a lit model has a light bar`);
    // Across the board at its slot's centre line, along the slot's run, up out of the board.
    assert.ok(Math.abs((box.min.x + box.max.x) / 2 - (BOARD_REAR + DIMM_SLOTS[slot])) < .01 && Math.abs(extent.x - size.thickness) < .2, `${slot} ${box.min.x}…${box.max.x}`);
    assert.ok(Math.abs(extent.y - DIMM_LENGTH) < .01 && Math.abs((box.min.y + box.max.y) / 2 - (BOARD_TOP - (DIMM_RUN.v[0] + DIMM_RUN.v[1]) / 2)) < .01, `${slot} ${box.min.y}…${box.max.y}`);
    assert.ok(box.min.z > BOARD_FACE && box.min.z < BOARD_FACE + DIMM_RUN.height, `${slot}: its contacts sit in the slot`);
    assert.ok(Math.abs(extent.z - size.height) < .2 && box.max.z < 0, `${slot} up to ${box.max.z}`);
  }
  // Neighbouring slots' sticks never touch.
  const across = [...rack.slots.values()].map(v => new T.Box3().setFromObject(v.root)).sort((a, b) => a.min.x - b.min.x);
  for (let i = 1; i < across.length; i++) assert.ok(across[i].min.x > across[i - 1].max.x, `${across[i - 1].max.x} < ${across[i].min.x}`);
});

test('a stick follows the report: moved, swapped for another model, or of a series not drawn here', () => {
  const rack = createCaseRam(T);
  setRamModules(T, rack, MEMORY); setRamSlots(T, rack, todaysLights());
  const ripjaws = rack.slots.get('DDR4_A1');
  // Lit sticks moved to the B channel: each slot gets the model now in it.
  setRamModules(T, rack, {modules: [{slot: 'DDR4_A1', model: 'Ripjaws V'}, {slot: 'DDR4_B1', model: 'Trident Z RGB'}]});
  setRamSlots(T, rack, [{id: 'ram-0', kind: 'ram', slot: 'DDR4_B1'}]);
  assert.deepEqual([...rack.slots.keys()].sort(), ['DDR4_A1', 'DDR4_B1']);
  assert.equal(rack.slots.get('DDR4_A1'), ripjaws, 'an unchanged stick is kept');
  assert.equal(rack.sticks.get('ram-0').slot, 'DDR4_B1');
  // A light naming a slot the report does not know still shows, on a plain
  // lit stick; a series not drawn here stands plain and unlit; a light in an
  // unlit model's slot, a second light in a taken slot or a slot this board
  // lacks gets nothing, and stays listed.
  setRamModules(T, rack, {modules: [{slot: 'DDR4_A1', model: 'F4-9999C99-16XYZ'}, {slot: 'DDR4_B1', model: 'Ripjaws V'}, {slot: 'DIMM9', model: 'Ripjaws V'}, null]});
  setRamSlots(T, rack, [{id: 'ram-0', kind: 'ram', slot: 'DDR4_B2'}, {id: 'ram-1', kind: 'ram', slot: 'DDR4_B2'}, {id: 'ram-2', kind: 'ram', slot: 'DDR4_B1'},
    {id: 'ram-3', kind: 'ram', slot: 'toString'}, {id: 'fan-1', kind: 'fan', slot: 'DDR4_A2'}]);
  assert.deepEqual([...rack.slots.keys()].sort(), ['DDR4_A1', 'DDR4_B1', 'DDR4_B2']);
  assert.equal(rack.slots.get('DDR4_A1').material, null, 'a plain unlit stick');
  assert.deepEqual([...rack.sticks.keys()], ['ram-0']);
  assert.ok(rack.sticks.get('ram-0').material && rack.sticks.get('ram-0').model === null, 'a plain lit stick');
  assert.equal(setRamModules(T, rack, null).length + setRamSlots(T, rack, null).length, 0);
  assert.equal(rack.slots.size + rack.sticks.size + rack.root.children.length, 0);
});

test("the Trident Z stands with its tall end and first LED up, its fins down and its logo to the front", () => {
  const rack = createCaseRam(T); setRamModules(T, rack, MEMORY); setRamSlots(T, rack, todaysLights());
  for (const [id, view] of rack.sticks) {
    view.root.updateMatrixWorld(true);
    const bar = view.root.getObjectByName('Light bar'), position = bar.geometry.attributes.position, uv = bar.geometry.attributes.uv, at = new T.Vector3();
    let top = {y: -Infinity}, bottom = {y: Infinity};
    for (let i = 0; i < position.count; i++) {
      const y = at.fromBufferAttribute(position, i).applyMatrix4(bar.matrixWorld).y;
      if (y > top.y) top = {y, u: uv.getX(i)};
      if (y < bottom.y) bottom = {y, u: uv.getX(i)};
    }
    assert.ok(top.u < .02 && bottom.u > .98, `${id}: the bar's first LED at the board's top end (${top.u}, ${bottom.u})`);
    const middle = new T.Box3().setFromObject(view.root).getCenter(new T.Vector3());
    assert.ok(new T.Box3().setFromObject(view.root.getObjectByName('Trident Z fins')).max.y < middle.y, `${id}: the fins in the bottom half`);
    const logo = view.markings.find(mark => mark.label === 'TRIDENT Z');
    assert.ok(view.root.localToWorld(new T.Vector3(...logo.position)).x > middle.x, `${id}: the logo faces the case's front`);
  }
});

test("a stick's light bar shows its observed colours from end to end as LEDs give light, compressing only brightness", () => {
  const rack = createCaseRam(T); setRamModules(T, rack, MEMORY); setRamSlots(T, rack, [{id: 'ram-0', kind: 'ram', slot: 'DDR4_A2'}]);
  const view = rack.sticks.get('ram-0'), texels = view.light.data.length / 4, texel = j => Array.from(view.light.data.slice(j * 4, j * 4 + 3));
  // A texel's light, back from its sRGB byte.
  const light = j => texel(j).map(v => {const s = v / 255; return s <= .04045 ? s / 12.92 : ((s + .055) / 1.055) ** 2.4;});
  const near = (a, b, tolerance, message) => assert.ok(a.every((v, c) => Math.abs(v - b[c]) <= tolerance), `${message}: ${a.join()} vs ${b.join()}`);
  // An LED's value is its share of full light: a stick dimmed to 28 of 255
  // at night glows at 11 % of full, not the 1 % a screen colour of 28 gives.
  assert.equal(paintCaseRam(T, view, {status: 'ok', colors: Array(5).fill([0, 22, 28])}), true);
  near(light(texels / 2), [0, 22 / 255, 28 / 255], .004, 'a dimmed LED');
  assert.ok(view.material.emissiveIntensity > 0);
  near(view.glow.color.toArray(), [0, 22 / 28, 1], .001, 'its glow takes its hue');
  assert.ok(view.glow.intensity > 0);
  // The first LED at texel 0, the last at the far end; full brightness
  // keeps its hue: pure red stays pure red.
  const colors = [[0, 100, 140], [20, 4, 42], [0, 22, 28], [20, 4, 42], [90, 30, 10]];
  paintCaseRam(T, view, {status: 'ok', colors});
  assert.ok(texel(0)[0] === 0 && Math.abs(light(0)[1] / light(0)[2] - 100 / 140) < .02, `the first LED: ${texel(0).join()}`);
  assert.ok(Math.abs(light(texels - 1)[0] / light(texels - 1)[1] - 3) < .1 && Math.abs(light(texels - 1)[1] / light(texels - 1)[2] - 3) < .1, `the last: ${texel(texels - 1).join()}`);
  paintCaseRam(T, view, {status: 'ok', colors: Array(5).fill([255, 0, 0])});
  assert.ok(texel(0)[0] > 140 && texel(0)[0] < 255 && texel(0)[1] === 0 && texel(0)[2] === 0, texel(0).join());
  // Any LED count fills the bar; anything else is dark.
  assert.equal(paintCaseRam(T, view, {status: 'ok', colors: [[9, 9, 9], [200, 0, 0], [0, 0, 7]]}), true);
  near(light(texels - 1), [0, 0, 7 / 255], .002, 'the last of three');
  for (const bad of [null, {status: 'unavailable', colors: null}, {status: 'ok', colors: []}, {status: 'ok', colors: [[1, 2]]}, {status: 'ok', colors: [[256, 0, 0]]}]) {
    assert.equal(paintCaseRam(T, view, bad), false, JSON.stringify(bad));
    assert.ok(view.light.data.every(v => v === 0) && view.material.emissiveIntensity === 0 && view.glow.intensity === 0);
  }
  assert.equal(paintCaseRam(T, rack.slots.get('DDR4_A1'), {status: 'ok', colors}), false, 'an unlit stick has nothing to paint');
  const data = new Uint8Array(48 * 4); fillRamLight(data, [[10, 20, 30]]);
  assert.deepEqual(Array.from(data.slice(100, 103)), Array.from(data.slice(0, 3)), 'one LED lights the whole bar');
});

// ---- the board, its sockets and the mouse's cable ----------------------------
test('the X570 AORUS XTREME builds as a few draws inside the case, its connectors in the I/O window', () => {
  const {value: board, work, ms} = counted(T, () => createCaseBoard(T));
  let draws = 0, triangles = 0;
  board.root.traverse(o => {if (o.isMesh) {draws++; triangles += o.geometry.attributes.position.count / 3;}});
  assert.ok(draws <= 20, `board draws ${draws}`);
  assert.ok(triangles <= 30000, `board triangles ${triangles}`);
  // What it makes, counted (build_work.mjs): about 0.75 million numbers. And how
  // long this build takes, as this thread's processor time: within its 1 s.
  assert.ok(work <= 13_000_000, `${work} numbers made`);
  assert.ok(ms < 1000, `built in ${Math.round(ms)} ms of processor time`);
  const box = new T.Box3().setFromObject(board.root);
  // The PCB's 305 mm edge and 271 mm depth from the tray (the shield fills the
  // window, a little above the edge); nothing reaches the glass or the floor fans.
  assert.ok(box.max.x <= BOARD_REAR + 271 + .01 && box.max.y <= IO_WINDOW[1] + .01 && box.min.y >= BOARD_TOP - 305 - .01, box.max.toArray().join());
  assert.ok(box.max.z <= -31 && box.min.z >= -78, `${box.min.z} to ${box.max.z}`);
  // Everything at the rear panel (the shield, the antenna posts) sits in the
  // case's I/O window (z −77…−31).
  const rear = new T.Box3();
  board.root.traverse(o => {
    if (!o.isMesh) return;
    const p = o.geometry.attributes.position;
    for (let i = 0; i < p.count; i++) if (p.getX(i) < SLOT_PLANE + .05) rear.expandByPoint(new T.Vector3().fromBufferAttribute(p, i));
  });
  assert.ok(rear.min.y >= IO_WINDOW[0] && rear.max.y <= IO_WINDOW[1] && rear.min.z >= -77 && rear.max.z <= -31, `${rear.min.toArray()} ${rear.max.toArray()}`);
  // The socket the mouse is in: the drawing's red port in the Intel LAN block,
  // 116.2 mm down the board's edge and 13 mm off the PCB.
  const socket = board.sockets['lan1-usb'];
  assert.deepEqual(socket.outward, [-1, 0, 0]);
  assert.ok(Math.abs(socket.position[1] - (BOARD_TOP - 116.2)) < .2 && Math.abs(socket.position[2] - (BOARD_FACE + 13)) < .2, socket.position.join());
  const front = createCaseModel(T).sockets;
  for (const id of Object.values(USB_SOCKETS)) assert.ok(board.sockets[id] ?? front[id], id);
});

test('the three R9700s stand in the slots the sample build names, two slots tall, their brackets where the covers were', () => {
  // What they make, counted (build_work.mjs): about 3.3 million numbers. And how
  // long this build takes, as this thread's processor time: within 1.5 s.
  const {value: gpus, work, ms} = counted(T, () => createCaseGpus(T));
  assert.ok(work <= 33_000_000, `${work} numbers made`);
  assert.ok(ms < 1500, `built in ${Math.round(ms)} ms of processor time`);
  // Top down: cover 1, the two ASUS Turbos with cover 4 between them, then the PowerColor.
  assert.deepEqual(gpus.cards.map(c => [c.model, c.slot, c.covers.join('+')]), [['turbo', 'PCIEX16', '2+3'], ['turbo', 'PCIEX8', '5+6'], ['powercolor', 'PCIEX4', '7+8']]);
  assert.deepEqual(FITTED_COVERS, [1, 4]);
  gpus.root.updateMatrixWorld(true);
  let floor = Infinity;
  // Each slot's mouth as the board is built: the dark opening along the top of
  // its connector, found within 3 mm of the slot's centre line.
  const board = createCaseBoard(T), mouths = {};
  board.root.updateMatrixWorld(true);
  board.root.traverse(o => {
    if (!o.isMesh || o.material.name !== 'Opening') return;
    const p = o.geometry.attributes.position;
    for (let i = 0; i < p.count; i++) {
      const v = new T.Vector3().fromBufferAttribute(p, i).applyMatrix4(o.matrixWorld);
      for (const [slot, line] of Object.entries(PCIE_SLOTS)) if (v.x > BOARD_REAR + 20 && Math.abs(v.y - (BOARD_TOP - line)) < 3) (mouths[slot] ??= new T.Box3()).expandByPoint(v);
    }
  });
  for (const card of gpus.cards) {
    let draws = 0, triangles = 0;
    card.root.traverse(o => {if (o.isMesh) {draws++; triangles += (o.geometry.index ? o.geometry.index.count : o.geometry.attributes.position.count) / 3;}});
    assert.ok(draws <= 8 && triangles <= 40000, `${card.id}: ${draws} draws, ${triangles} triangles`);
    // Its gold fingers as built and placed (the pads: the gold standing over
    // the gold's lowest row) in its slot's mouth: along the slot's run, across
    // it on its centre line, and down in it between the board and the mouth;
    // the PCB's edge, its lowest point over the mouth, at the frame's seat.
    const mouth = mouths[card.slot], gold = [];
    let edge = Infinity;
    assert.ok(mouth, `${card.id}: no mouth drawn for ${card.slot}`);
    card.root.traverse(o => {
      if (!o.isMesh) return;
      const p = o.geometry.attributes.position;
      for (let i = 0; i < p.count; i++) {
        const v = new T.Vector3().fromBufferAttribute(p, i).applyMatrix4(o.matrixWorld);
        if (o.material.name === 'Gold') gold.push(v);
        if (v.x >= mouth.min.x && v.x <= mouth.max.x && v.y >= mouth.min.y && v.y <= mouth.max.y) edge = Math.min(edge, v.z);
      }
    });
    const lowest = gold.reduce((low, v) => Math.min(low, v.z), Infinity), row = new T.Box3().setFromPoints(gold.filter(v => v.z < lowest + 1));
    const pads = new T.Box3().setFromPoints(gold.filter(v => v.x >= row.min.x && v.x <= row.max.x));
    assert.ok(!pads.isEmpty() && pads.min.x >= mouth.min.x && pads.max.x <= mouth.max.x, `${card.id} fingers ${pads.min.x}…${pads.max.x}, its slot ${mouth.min.x}…${mouth.max.x}`);
    assert.ok(pads.min.y >= mouth.min.y && pads.max.y <= mouth.max.y && Math.abs(pads.min.y + pads.max.y - mouth.min.y - mouth.max.y) < .02,
      `${card.id} across ${pads.min.y}…${pads.max.y}, its slot ${mouth.min.y}…${mouth.max.y}`);
    assert.ok(pads.min.z > BOARD_FACE && pads.max.z < mouth.min.z, `${card.id} pads ${pads.min.z}…${pads.max.z}, the board at ${BOARD_FACE}, the mouth at ${mouth.min.z}`);
    assert.ok(Math.abs(edge - (BOARD_FACE + CARD_FRAME.seat)) < .01, `${card.id} its edge at ${edge}, the seat at ${BOARD_FACE + CARD_FRAME.seat}`);
    // Two covers tall from its first cover's top edge, clear of the glass.
    const box = new T.Box3().setFromObject(card.root), top = SLOT_COVERS[card.covers[0] - 1] + 10.15, bottom = SLOT_COVERS[card.covers[1] - 1] - 10.15;
    assert.ok(Math.abs(box.max.y - top) < .6 && box.min.y >= bottom - .6, `${card.id} y ${box.min.y}…${box.max.y}, its covers ${bottom}…${top}`);
    assert.ok(box.max.x <= card.root.position.x + R9700_DIMENSIONS.length + 3 && box.min.z >= -90 && box.max.z <= 50, `${card.id} ${box.max.x} ${box.min.z}…${box.max.z}`);
    // Its bracket on the rear panel's inner face, where the covers sit: only
    // screw heads and port lips stand proud of it.
    let face = 0;
    const out = new T.Box3(), v = new T.Vector3();
    card.root.traverse(o => {
      if (!o.isMesh) return;
      const p = o.geometry.attributes.position;
      for (let i = 0; i < p.count; i++) {
        v.fromBufferAttribute(p, i).applyMatrix4(o.matrixWorld);
        if (Math.abs(v.x - SLOT_PLANE) < .05) face++;
        else if (v.x < SLOT_PLANE - 1) out.expandByPoint(v);
      }
    });
    assert.ok(face > 0, `${card.id} has no bracket face in the slot plane`);
    assert.ok(out.isEmpty(), `${card.id} sticks out of the slot plane: ${out.min.toArray()} ${out.max.toArray()}`);
    assert.ok(box.max.y <= floor + .01, `${card.id} reaches into the card above`); floor = box.min.y;
    if (card.rotor) {let mine = false; card.rotor.traverseAncestors(a => {mine ||= a === card.root;}); assert.ok(mine, `${card.id} rotor`);}
  }
});

test("each graphics card's card names its model and maker, and says whether the PC sees it and in which slot", () => {
  const [top, middle, bottom] = GPUS, r9700 = maker => ({vendor: '1002', device: '7551', subsystem_vendor: maker, subsystem_device: '0000'});
  assert.deepEqual([top, middle, bottom].map(card => gpuInfo(card).kind), ['Graphics card · ASUS', 'Graphics card · ASUS', 'Graphics card · PowerColor']);
  assert.ok(gpuInfo(bottom).model.includes('PowerColor') && gpuInfo(top).model.includes('ASUS Turbo') && /32 GB/.test(gpuInfo(top).about));
  assert.equal(gpuStatus(null, top).state, 'unknown');
  const all = {cards: [r9700('1043'), r9700('148c'), r9700('1043')]};
  assert.deepEqual(gpuStatus(all, top), {state: 'connected', text: 'Connected', where: 'In the top slot (PCIEX16)'});
  assert.equal(gpuStatus(all, middle).where, 'In the middle slot (PCIEX8)');
  assert.equal(gpuStatus(all, bottom).where, 'In the bottom slot (PCIEX4)');
  // Only the maker's id tells the cards apart: one of two identical ASUS cards missing names neither.
  const one = {cards: [r9700('1043'), {...r9700('148c'), device: '744c'}]};
  assert.deepEqual([gpuStatus(one, top).state, gpuStatus(one, middle).state], ['unknown', 'unknown']);
  assert.match(gpuStatus(one, top).where, /1 of the 2 ASUS Turbo cards/);
  assert.deepEqual(gpuStatus(one, bottom), {state: 'missing', text: 'Not detected', where: 'The PC does not see it'});
  // Its tap finds its card from any of its parts.
  const gpus = createCaseGpus(T), meshes = [];
  gpus.cards[2].root.traverse(o => {if (o.isMesh) meshes.push(o);});
  let object = meshes.at(-1);
  while (object && !object.userData.gpu) object = object.parent;
  assert.equal(object?.userData.gpu, 'gpu-3');
});

test('the Ryzen 9 5900XT sits on the AM4 socket, a few draws, its lid reading the right way up', () => {
  const cpu = createCaseCpu(T);
  let draws = 0, triangles = 0;
  cpu.root.traverse(o => {if (o.isMesh) {draws++; triangles += o.geometry.attributes.position.count / 3;}});
  assert.ok(draws <= 6 && triangles <= 3000, `${draws} draws, ${triangles} triangles`);
  const box = new T.Box3().setFromObject(cpu.root), x = BOARD_REAR + 145, y = BOARD_TOP - 96;
  assert.ok(Math.abs((box.min.x + box.max.x) / 2 - x) < .01 && Math.abs((box.min.y + box.max.y) / 2 - y) < .01, 'centred on the socket');
  assert.ok(Math.abs(box.max.x - box.min.x - CPU_DIMENSIONS.substrate) < .01 && Math.abs(box.max.y - box.min.y - CPU_DIMENSIONS.substrate) < .01, 'its 40 mm substrate');
  assert.ok(Math.abs(box.min.z - (BOARD_FACE + 5.7)) < .01 && box.max.z - box.min.z < CPU_DIMENSIONS.height + .1, `${box.min.z}…${box.max.z}`);
  const title = cpu.markings.find(m => m.label.includes('5900XT'));
  assert.ok(title && title.position[2] > box.max.z - .05 && title.rotation.every(r => r === 0), 'the model line on the lid, upright toward the glass');
  assert.equal(CPU_INFO.model, 'AMD Ryzen 9 5900XT');
});

test("the processor's card shows its temperature now, and says when it has none", () => {
  assert.deepEqual(cpuStatus(null), {state: 'unknown', text: 'Checking', where: 'In the AM4 socket'});
  assert.deepEqual(cpuStatus({model: 'AMD Ryzen 9 5900XT 16-Core Processor', temperature_c: 61.6}), {state: 'connected', text: '62 °C now', where: 'In the AM4 socket'});
  assert.equal(cpuStatus({model: null, temperature_c: null}).where, 'Its temperature is not available');
  const readings = [], {source} = connect({onCPU: reading => readings.push(reading)});
  source.emit('cpu', {model: 'AMD Ryzen 9 5900XT 16-Core Processor', temperature_c: 62});
  assert.deepEqual(readings, [{model: 'AMD Ryzen 9 5900XT 16-Core Processor', temperature_c: 62}]);
});

test("the case leaves out the slot covers the cards' brackets fill", () => {
  // The covers whose vent window has steel in the covers' plane.
  const fitted = model => {
    const found = new Set();
    model.root.traverse(o => {
      if (!o.isMesh) return;
      const p = o.geometry.attributes.position;
      for (let i = 0; i < p.count; i++) {
        const x = p.getX(i), y = p.getY(i), z = p.getZ(i);
        if (x > SLOT_PLANE - .05 && x < SLOT_PLANE + .85 && z > -62 && z < 26) SLOT_COVERS.forEach((c, k) => {if (Math.abs(y - c) < 3.8) found.add(k + 1);});
      }
    });
    return [...found].sort((a, b) => a - b);
  };
  assert.deepEqual(fitted(createCaseModel(T)), [1, 2, 3, 4, 5, 6, 7, 8]);
  assert.deepEqual(fitted(createCaseModel(T, {covers: FITTED_COVERS})), [1, 4]);
});

// What a model shows square on from behind, as the Back tab looks at it: at
// each point of a grid in y and z (`step` mm apart), the material of the
// nearest face turned toward the rear, or null where nothing is.
function fromBehind(object, [y0, y1], [z0, z1], step) {
  const ny = Math.floor((y1 - y0) / step) + 1, nz = Math.floor((z1 - z0) / step) + 1;
  const nearest = new Float64Array(ny * nz).fill(Infinity), seen = new Array(ny * nz).fill(null);
  // Twice a triangle's area in y and z: below zero when it faces the rear.
  const area = (p, q, r) => (q.y - p.y) * (r.z - p.z) - (q.z - p.z) * (r.y - p.y), at = new T.Vector3();
  // The grid's rows (or columns) from `low` to `high`.
  const first = (low, origin) => Math.max(0, Math.ceil((low - origin) / step)), last = (high, origin, count) => Math.min(count - 1, Math.floor((high - origin) / step));
  object.updateMatrixWorld(true);
  object.traverse(o => {
    if (!o.isMesh) return;
    const p = o.geometry.attributes.position, index = o.geometry.index, corners = [new T.Vector3(), new T.Vector3(), new T.Vector3()];
    for (let t = 0; t < (index ? index.count : p.count); t += 3) {
      const [a, b, c] = corners.map((v, k) => v.fromBufferAttribute(p, index ? index.getX(t + k) : t + k).applyMatrix4(o.matrixWorld));
      const whole = area(a, b, c);
      if (whole > -1e-9) continue;
      for (let j = first(Math.min(a.y, b.y, c.y), y0); j <= last(Math.max(a.y, b.y, c.y), y0, ny); j++) {
        for (let k = first(Math.min(a.z, b.z, c.z), z0); k <= last(Math.max(a.z, b.z, c.z), z0, nz); k++) {
          at.set(0, y0 + j * step, z0 + k * step);
          const u = area(at, b, c) / whole, v = area(a, at, c) / whole, w = 1 - u - v, x = u * a.x + v * b.x + w * c.x;
          if (u >= 0 && v >= 0 && w >= 0 && x < nearest[j * nz + k]) {nearest[j * nz + k] = x; seen[j * nz + k] = o.material.name;}
        }
      }
    }
  });
  return seen;
}

test("the I/O shield's openings show the rear connectors, not the shroud behind them", () => {
  // Square on from behind, every quarter millimetre across the shield: the
  // shroud's armor stands behind the connectors' faces, so no opening shows
  // it, and the USB ports' coloured tongues and the Intel network jack's
  // maroon show. A shroud 0.9 mm out from the faces would hide them all and
  // leave the audio jacks grey in the middle.
  const board = createCaseBoard(T), seen = fromBehind(board.root, [IO_WINDOW[0] + .5, IO_WINDOW[1] - .5], [-76.5, -31.5], .25);
  const shows = new Map();
  for (const name of seen) shows.set(name, (shows.get(name) ?? 0) + 1);
  assert.equal(shows.get('Armor') ?? 0, 0, 'the shroud shows through the shield');
  for (const name of ['I/O shield', 'Opening', 'Red', 'Blue', 'White', 'Maroon', 'Gold']) assert.ok(shows.get(name) > 0, `no ${name} shows`);
});

// Faces that fight in the depth buffer: two faces turned the same way (along an
// axis), one less than `gap` mm in front of the other and over it, the nearer
// not drawn with more polygon offset than the other. From the PC tab on a phone
// (2.3 m) one step of the buffer is about 0.015 mm.
function hairlines(object, gap = .05) {
  const planes = new Map(), found = [], v = [new T.Vector3(), new T.Vector3(), new T.Vector3()], n = new T.Vector3(), e = new T.Vector3();
  object.updateMatrixWorld(true);
  object.traverse(o => {
    if (!o.isMesh) return;
    const p = o.geometry.attributes.position, index = o.geometry.index, ahead = o.material.polygonOffset ? -o.material.polygonOffsetUnits : 0;
    for (let t = 0; t < (index ? index.count : p.count); t += 3) {
      v.forEach((w, k) => w.fromBufferAttribute(p, index ? index.getX(t + k) : t + k).applyMatrix4(o.matrixWorld));
      n.subVectors(v[1], v[0]).cross(e.subVectors(v[2], v[0]));
      const axis = [0, 1, 2].find(i => Math.abs(n.getComponent(i)) > .9999 * n.length());
      if (axis === undefined) continue;
      const sign = Math.sign(n.getComponent(axis)), across = [0, 1, 2].filter(i => i !== axis), key = `${'xyz'[axis]}${sign > 0 ? '+' : '-'}`;
      if (!planes.has(key)) planes.set(key, []);
      planes.get(key).push({at: v[0].getComponent(axis) * sign, ahead, name: o.material.name, corners: v.map(w => across.map(i => w.getComponent(i)))});
    }
  });
  // Whether two triangles in one plane share some area, not only an edge.
  const overlap = (a, b) => [a, b].every(tri => tri.every((p, i) => {
    const q = tri[(i + 1) % 3], dir = [q[1] - p[1], p[0] - q[0]], span = c => c.map(r => r[0] * dir[0] + r[1] * dir[1]);
    const [sa, sb] = [span(a), span(b)], slack = 1e-4 * Math.hypot(...dir);
    return Math.max(...sa) > Math.min(...sb) + slack && Math.max(...sb) > Math.min(...sa) + slack;
  }));
  for (const [key, faces] of planes) {
    faces.sort((a, b) => a.at - b.at);
    for (let i = 0, j0 = 0; i < faces.length; i++) {
      while (faces[j0].at < faces[i].at - gap + 1e-3) j0++;
      for (let j = j0; j < i; j++) {
        const [front, back] = [faces[i], faces[j]];
        if (front.at - back.at > 1e-4 && front.ahead <= back.ahead && overlap(front.corners, back.corners)) found.push(`${key} ${front.name} ${(front.at - back.at).toFixed(2)} mm over ${back.name}`);
      }
    }
  }
  return found;
}

test("the ASUS Turbo's prints and lines stay in front of the faces they lie on, from a phone's distance", () => {
  // Each lies 0.05 mm or more off its face, or is drawn with a polygon offset
  // ahead of it: from a phone's distance (2.3 m) a step of the depth buffer is
  // about 0.015 mm, and the corner screw's head, 0.01 mm off the top face,
  // would break up into specks of it.
  const card = createCaseGpus(T).cards.find(c => c.model === 'turbo'), found = hairlines(card.root);
  const kinds = [...new Set(found)];
  assert.equal(found.length, 0, `${found.length} faces a hair in front of others: ${kinds.slice(0, 6).join('; ')}`);
  // The prints and lines themselves are there.
  const names = new Set();
  card.root.traverse(o => {if (o.isMesh && o.material.polygonOffset) names.add(o.material.name);});
  assert.deepEqual([...names].sort(), ['Lines and openings', 'Print']);
});

test("the mouse's socket comes from its root port's firmware location, never its PCI path", () => {
  const reading = devices => ({devices});
  assert.equal(usbSocketFor(reading([{vendor: '1b1c', product: '1b5c', location: '0x80000204', hubs: []}]), '1b1c', '1b5c'), 'lan1-usb');
  assert.equal(usbSocketFor(reading([{vendor: '1b1c', product: '1b5c', location: '0x80000203', hubs: []}]), '1b1c', '1b5c'), 'lan1-usb-c');
  assert.equal(usbSocketFor(reading([{vendor: '1b1c', product: '1b5c', location: '0x80000203', hubs: [1]}]), '1b1c', '1b5c'), null, 'behind a hub: not in the socket');
  assert.equal(usbSocketFor(reading([{vendor: '1b1c', product: '1b5c', location: '0x80000001', hubs: []}]), '1b1c', '1b5c'), null, 'a socket not mapped yet');
  assert.equal(usbSocketFor(reading([{vendor: '1b1c', product: '2b19', location: '0x80000204', hubs: []}]), '1b1c', '1b5c'), null, 'not the mouse');
  for (const broken of [null, {}, {devices: 'x'}, reading([null])]) assert.equal(usbSocketFor(broken, '1b1c', '1b5c'), null);
});

test("the ZWA-2's socket is whichever of the case front's three USB-C ports it is in", () => {
  const reading = devices => ({devices}), {vendor, product} = ANTENNA_USB;
  assert.equal(usbSocketFor(reading([{vendor, product, location: '0x80000101', hubs: []}]), vendor, product), 'front-usb-c-middle');
  assert.equal(usbSocketFor(reading([{vendor, product, location: '0x80000102', hubs: []}]), vendor, product), 'front-usb-c-left');
  assert.equal(usbSocketFor(reading([{vendor, product, location: '0x80000104', hubs: []}]), vendor, product), 'front-usb-c-right');
  assert.equal(usbSocketFor(reading([{vendor, product, location: '0x80000001', hubs: []}]), vendor, product), null, 'a socket not mapped yet');
  const sockets = createCaseModel(T).sockets, [left, middle, right] = ['left', 'middle', 'right'].map(side => sockets[`front-usb-c-${side}`]);
  // On the I/O bar's face, level with each other, left to right looking at the front (+Z to -Z).
  assert.deepEqual(middle.outward, [1, 0, 0]);
  assert.ok(left.position[2] > middle.position[2] && middle.position[2] > right.position[2]);
  for (const s of [left, middle, right]) assert.ok(s.kind === 'usb-c' && s.position[0] === 279 && s.position[1] === 48, s.name);
});

test("the ZWA-2's card names its model and what it does, and says whether the PC sees it and in which port", () => {
  assert.ok(ANTENNA_INFO.model.includes('ZWA-2') && /Z-Wave/.test(ANTENNA_INFO.about) && ANTENNA_INFO.kind, 'model and description');
  const {vendor, product} = ANTENNA_USB, middle = createCaseModel(T).sockets['front-usb-c-middle'];
  assert.equal(antennaStatus(null, null).state, 'unknown');
  assert.deepEqual(antennaStatus({devices: [{vendor: '1b1c', product: '1b5c', location: '0x80000204', hubs: []}]}, null),
    {state: 'missing', text: 'Not plugged in', where: 'The PC does not see it on USB'});
  const seen = {devices: [{vendor, product, location: '0x80000101', hubs: []}]};
  assert.deepEqual(antennaStatus(seen, middle), {state: 'connected', text: 'Connected', where: 'In the middle front USB-C port'});
  assert.equal(antennaStatus(seen, null).where, 'In a USB port not mapped yet', 'behind a hub or in a socket not mapped yet');
});

test('the ZWA-2 stands life size on the desk in front of the case, its cable in its socket or under the case', () => {
  const antenna = createCaseAntenna(T), socket = createCaseModel(T).sockets['front-usb-c-middle'];
  let draws = 0;
  antenna.root.traverse(o => {if (o.isMesh) draws++;});
  assert.ok(draws <= 12, `antenna draws ${draws}`);
  antenna.root.updateMatrixWorld(true);
  const box = new T.Box3().setFromObject(antenna.root), size = box.getSize(new T.Vector3());
  assert.ok(Math.abs(box.min.y) < .01 && Math.abs(size.y - ANTENNA_DIMENSIONS.height) < .5, `${box.min.y} ${size.y}`);
  assert.ok(box.min.x > 278.5, 'in front of the case, not in it');
  // The base's footprint; its plug reaches out of the bay toward the case.
  const base = new T.Box3();
  antenna.root.children.filter(o => o.isMesh).forEach(o => base.expandByObject(o));
  assert.ok(Math.abs(base.max.z - base.min.z - ANTENNA_DIMENSIONS.depth) < 1, `${base.min.z} ${base.max.z}`);
  setAntennaCable(T, antenna, socket);
  const plug = antenna.cable.children.find(o => o.name === 'USB-C plug'), cable = antenna.cable.children.find(o => o.name === 'Cable');
  assert.ok(plug && cable);
  assert.deepEqual(plug.position.toArray(), socket.position);
  const bounds = new T.Box3().setFromObject(cable);
  assert.ok(bounds.min.y >= -.01, `the cable never goes through the desk (${bounds.min.y})`);
  assert.ok(bounds.max.y <= socket.position[1] + 4, 'nor above its socket');
  const first = cable.geometry;
  setAntennaCable(T, antenna, socket);
  assert.equal(antenna.cable.children.find(o => o.name === 'Cable').geometry, first, 'unchanged socket: nothing rebuilt');
  setAntennaCable(T, antenna, null);
  assert.deepEqual(antenna.cable.children.map(o => o.name), ['Cable'], 'no known socket: no plug');
  assert.ok(new T.Box3().setFromObject(antenna.cable).min.x < 200, 'the cable goes under the case');
});

test("the ZWA-2's status light glows blue in its cap, sky blue on top, whitening toward the LED at its foot", () => {
  const antenna = createCaseAntenna(T), light = antenna.root.children.find(o => o.name.includes('Status light'));
  assert.ok(light && light.material.vertexColors && light.material.toneMapped === false);
  const p = light.geometry.attributes.position, c = light.geometry.attributes.color;
  let foot = null, top = null;
  for (let i = 0; i < p.count; i++) {
    const y = p.getY(i), rgb = [c.getX(i), c.getY(i), c.getZ(i)];
    if (!foot || y < foot.y) foot = {y, rgb};
    if (!top || y > top.y) top = {y, rgb};
    assert.ok(rgb[2] >= rgb[1] && rgb[1] >= rgb[0], 'blue everywhere');
    assert.ok(Math.max(...rgb) <= 1.3 + 1e-6, 'bright enough for a soft halo, no more');
  }
  assert.ok(top.y > ANTENNA_DIMENSIONS.height - .01 && foot.y > 270, 'the cap only');
  assert.deepEqual(top.rgb.map(v => +v.toFixed(4)), ANTENNA_LIGHT.top);
  assert.ok(foot.rgb[0] > .7 && top.rgb[0] < .01, 'whiter at the foot than at the top');
});

// ---- the ST100 headset stand ---------------------------------------------------
const STAND_LIGHT = {id: 'headset-stand', kind: 'headset-stand', name: 'ST100 RGB headset stand', led_count: 9,
  led_names: ['back', 'back-right', 'right', 'front-right', 'logo', 'front', 'front-left', 'left', 'back-left']};
const standTexel = (view, s) => {const i = Math.floor(s / PERIMETER * 128) % 128; return Array.from(view.light.data.slice(i * 4, i * 4 + 3));};

test('the headset stand is painted by its id: eight LEDs round its light pipe and the logo', () => {
  const layout = layoutOf(todaysLights([STAND_LIGHT]), '5a5a5a5a'), views = scene(layout.devices);
  const lights = decodeLighting(encode(layout, colorOf), layout);
  assert.equal(paintLights(T, views, lights).stand, true);
  assert.ok(views.stand.live && views.stand.logo.emissive.getHex() !== 0, 'the logo is lit');
  // Each LED lights the pipe at its own spot, in the order seen by eye on a real one.
  assert.deepEqual(STAND_LEDS.map(led => led.name), STAND_LIGHT.led_names);
  const one = (lit, color = [255, 0, 0]) => ({status: 'ok', colors: Array.from({length: 9}, (_, i) => i === lit ? color : [0, 0, 0])});
  for (const [i, led] of STAND_LEDS.entries()) {
    paintCaseStand(T, views.stand, one(i));
    if (led.s === null) {
      assert.ok(views.stand.logo.emissive.r > 1 && views.stand.light.data.every((v, k) => k % 4 === 3 || v === 0), 'the logo LED lights only the logo');
      continue;
    }
    assert.equal(views.stand.logo.emissive.getHex(), 0, `${led.name}: not the logo`);
    const peak = Math.max(...Array.from({length: 128}, (_, j) => views.stand.light.data[j * 4]));
    assert.ok(peak > 0 && standTexel(views.stand, led.s)[0] >= peak - 1, `${led.name} is brightest at its own spot`);
    for (const other of STAND_LEDS) if (other !== led && other.s !== null) assert.ok(standTexel(views.stand, other.s)[0] < 24, `${led.name} is dark at ${other.name}`);
  }
  // The right LED sits over the side USB port, past the middle of the right side.
  const right = STAND_LEDS.find(led => led.name === 'right'), backRight = STAND_LEDS.find(led => led.name === 'back-right'), frontRight = STAND_LEDS.find(led => led.name === 'front-right');
  assert.ok(right.s - backRight.s > frontRight.s - right.s);
  // One diffuser: between two LEDs the colour blends from one into the next.
  paintCaseStand(T, views.stand, {status: 'ok', colors: STAND_LEDS.map((_, i) => i === 0 ? [255, 0, 0] : i === 1 ? [0, 0, 255] : [0, 0, 0])});
  const [a, b] = [STAND_LEDS[0].s, STAND_LEDS[1].s], mid = standTexel(views.stand, (a + b) / 2);
  assert.ok(mid[0] > 0 && mid[2] > 0 && mid[1] === 0, `between back and back-right: ${mid}`);
  const nearA = standTexel(views.stand, a + 3), nearB = standTexel(views.stand, b - 3);
  assert.ok(nearA[0] > nearA[2] && nearB[2] > nearB[0], 'each end is its own LED');
  // Full brightness keeps its hue below white (the fans' knee).
  paintCaseStand(T, views.stand, {status: 'ok', colors: Array.from({length: 9}, () => [255, 255, 255])});
  assert.ok(standTexel(views.stand, 0).every(v => v > 100 && v < 255));
});

test('a headset-stand frame of any other length, or an unavailable one, leaves the stand unlit', () => {
  const views = scene();
  for (const count of [8, 10]) {
    const layout = layoutOf(todaysLights([{...STAND_LIGHT, led_count: count, led_names: undefined}]), count === 8 ? '08080808' : '10101010');
    assert.equal(paintLights(T, views, decodeLighting(encode(layout, colorOf), layout)).stand, false, `${count} LEDs`);
    assert.ok(!views.stand.live && views.stand.logo.emissive.getHex() === 0);
    assert.ok(views.stand.light.data.every((v, k) => k % 4 === 3 || v === 0), 'the pipe is dark');
  }
  const layout = layoutOf(todaysLights([STAND_LIGHT]), '09090909');
  assert.equal(paintLights(T, views, decodeLighting(encode(layout, colorOf, id => id !== 'headset-stand'), layout)).stand, false);
  for (const broken of [undefined, {status: 'ok', colors: null}, {status: 'ok', colors: Array.from({length: 9}, () => [0, 0, 256])}])
    assert.equal(paintCaseStand(T, views.stand, broken), false);
});

test("the stand's socket is the front port its own USB hub (0a36) is in; the LED driver behind it has none", () => {
  const reading = devices => ({devices}), {vendor, product} = STAND_USB;
  assert.deepEqual([vendor, product], ['1b1c', '0a36']);
  const seen = reading([{vendor, product, location: '0x80000102', hubs: []}, {vendor: '1b1c', product: '0a32', location: '0x80000102', hubs: [1]},
    {vendor: '1b1c', product: '0a34', location: '0x80000102', hubs: [2]}]);
  assert.equal(usbSocketFor(seen, vendor, product), 'front-usb-c-left');
  assert.equal(usbSocketFor(seen, '1b1c', '0a34'), null, 'the LED driver sits behind the hub');
  assert.equal(usbSocketFor(reading([{vendor, product, location: '0x80000104', hubs: []}]), vendor, product), 'front-usb-c-right');
  assert.equal(usbSocketFor(reading([{vendor, product, location: '0x80000001', hubs: []}]), vendor, product), null, 'a socket not mapped yet');
});

test("the stand's card names its model and what it is, and says whether the PC sees it and in which port", () => {
  assert.ok(STAND_INFO.model.includes('ST100') && STAND_INFO.kind && /7\.1/.test(STAND_INFO.about) && /USB 3\.1/.test(STAND_INFO.about));
  const {vendor, product} = STAND_USB, left = createCaseModel(T).sockets['front-usb-c-left'];
  assert.deepEqual(standStatus(null, null), {state: 'unknown', text: 'Checking', where: 'Waiting for the PC\'s USB report'});
  assert.deepEqual(standStatus({devices: [{vendor: '1b1c', product: '0a34', location: '0x80000102', hubs: [2]}]}, null),
    {state: 'missing', text: 'Not plugged in', where: 'The PC does not see it on USB'});
  const seen = {devices: [{vendor, product, location: '0x80000102', hubs: []}]};
  assert.deepEqual(standStatus(seen, left), {state: 'connected', text: 'Connected', where: 'In the left front USB-C port'});
  assert.equal(standStatus(seen, null).where, 'In a USB port not mapped yet');
});

test('the ST100 stands life size on the desk in front of the case, clear of the antenna, its 1 ft cable in its socket or under the case', () => {
  const stand = createCaseStand(T), socket = createCaseModel(T).sockets['front-usb-c-left'];
  let draws = 0;
  stand.root.traverse(o => {if (o.isMesh) draws++;});
  assert.ok(draws <= 15, `stand draws ${draws}`);
  stand.root.updateMatrixWorld(true);
  const body = new T.Box3();
  stand.root.children.filter(o => o.isMesh && !o.name.includes('desk')).forEach(o => body.expandByObject(o));
  const size = body.getSize(new T.Vector3());
  assert.ok(Math.abs(body.min.y) < .01 && Math.abs(size.y - STAND_DIMENSIONS.height) < .5, `${body.min.y} ${size.y}`);
  assert.ok(Math.abs(size.x - STAND_DIMENSIONS.width) < 1 && Math.abs(size.z - STAND_DIMENSIONS.depth) < 1, `${size.x} × ${size.z}`);
  assert.ok(body.min.x > 300, 'in front of the case, not in it');
  const antenna = createCaseAntenna(T); antenna.root.updateMatrixWorld(true);
  assert.equal(new T.Box3().setFromObject(antenna.root).intersectsBox(new T.Box3().setFromObject(stand.root)), false, 'clear of the antenna');
  const mouse = createCaseMouse(T); mouse.root.updateMatrixWorld(true);
  assert.equal(new T.Box3().setFromObject(mouse.root).intersectsBox(new T.Box3().setFromObject(stand.root)), false, 'clear of the mouse');
  setStandCable(T, stand, socket);
  const plug = stand.cable.children.find(o => o.name === 'USB-C plug'), cable = stand.cable.children.find(o => o.name === 'Cable');
  assert.ok(plug && cable);
  assert.deepEqual(plug.position.toArray(), socket.position);
  // 305 mm end to end: the cord between the two plugs' boots.
  assert.ok(Math.abs(cable.geometry.parameters.path.getLength() - (305 - 28.3 - 22)) < 2, `${cable.geometry.parameters.path.getLength()}`);
  const bounds = new T.Box3().setFromObject(cable);
  assert.ok(bounds.min.y >= -.01, `the cable never goes through the desk (${bounds.min.y})`);
  assert.ok(bounds.max.y <= socket.position[1] + 4, 'nor above its socket');
  const first = cable.geometry;
  setStandCable(T, stand, socket);
  assert.equal(stand.cable.children.find(o => o.name === 'Cable').geometry, first, 'unchanged socket: nothing rebuilt');
  setStandCable(T, stand, null);
  assert.deepEqual(stand.cable.children.map(o => o.name), ['Cable'], 'no known socket: no plug');
  assert.ok(new T.Box3().setFromObject(stand.cable).min.x < 200, 'the cable goes under the case');
});

test("the mouse's cable runs from its nose to a plug in its socket, along the floor, or under the case", () => {
  const board = createCaseBoard(T), mouse = createCaseMouse(T), socket = board.sockets['lan1-usb'];
  setMouseCable(T, mouse, socket);
  const plug = mouse.cable.children.find(o => o.name === 'USB-A plug'), cable = mouse.cable.children.find(o => o.name === 'Cable');
  assert.ok(plug && cable);
  assert.deepEqual(plug.position.toArray(), socket.position);
  const bounds = new T.Box3().setFromObject(cable);
  assert.ok(bounds.min.y >= -.01, `the cable never goes through the floor (${bounds.min.y})`);
  assert.ok(bounds.max.y <= socket.position[1] + 4, 'nor above its socket');
  const first = cable.geometry;
  setMouseCable(T, mouse, socket);
  assert.equal(mouse.cable.children.find(o => o.name === 'Cable').geometry, first, 'unchanged socket: nothing rebuilt');
  setMouseCable(T, mouse, null);
  assert.deepEqual(mouse.cable.children.map(o => o.name), ['Cable'], 'no known socket: no plug, the cable goes under the case');
});

// ---- the MM700 mouse pad ------------------------------------------------------
const PAD_LIGHT = {id: 'mousepad', kind: 'mousepad', name: 'MM700 RGB mousepad', led_count: 3, led_names: ['edge', 'right-end', 'logo']};
// The rim's texel at `t` millimeters round from the hub box the long way (the
// texture runs the other way round, from the box along the back to the right).
const padTexel = (view, t) => {const s = ((PAD_PERIMETER - t) % PAD_PERIMETER + PAD_PERIMETER) % PAD_PERIMETER, i = Math.floor(s / PAD_PERIMETER * 256) % 256;
  return Array.from(view.light.data.slice(i * 4, i * 4 + 3));};
const padDark = view => view.light.data.every((v, k) => k % 4 === 3 || v === 0);

test('the mouse pad is painted by its id: the long run of the rim, the right end and the logo', () => {
  const layout = layoutOf(todaysLights([PAD_LIGHT]), '6d6d6d6d'), views = scene(layout.devices);
  const lights = decodeLighting(encode(layout, colorOf), layout);
  assert.equal(paintLights(T, views, lights).pad, true);
  assert.ok(views.pad.live && views.pad.logo.emissive.getHex() !== 0, 'the logo is lit');
  assert.deepEqual([...PAD_LEDS], PAD_LIGHT.led_names);
  const one = i => ({status: 'ok', colors: PAD_LEDS.map((_, k) => k === i ? [255, 0, 0] : [0, 0, 0])});
  // LED 0: from the box along the back, round the left end and along the
  // front, fading out into the front-right corner; dark up the right end.
  paintCaseMousepad(T, views.pad, one(0));
  assert.equal(views.pad.logo.emissive.getHex(), 0);
  for (const t of [20, 600, 1300, 1800, 2400]) assert.ok(padTexel(views.pad, t)[0] > 150, `edge LED at ${t}`);
  assert.ok(padTexel(views.pad, FRONT_RIGHT - 200)[0] < padTexel(views.pad, FRONT_RIGHT - 500)[0], 'fading toward the front-right corner');
  assert.ok(padTexel(views.pad, FRONT_RIGHT + 10)[0] < 30, 'out by the corner');
  for (const t of [FRONT_RIGHT + 150, PAD_PERIMETER - 20]) assert.equal(padTexel(views.pad, t)[0], 0, `not up the right end (${t})`);
  // LED 1: the right end, from the corner up to the box, strongest at the corner.
  paintCaseMousepad(T, views.pad, one(1));
  const right = [FRONT_RIGHT - 150, FRONT_RIGHT, FRONT_RIGHT + 300, PAD_PERIMETER - 20].map(t => padTexel(views.pad, t)[0]);
  assert.ok(right[1] >= Math.max(right[0], right[2], right[3]) && right[3] > 100, `right end ${right}`);
  for (const t of [20, 1300, 2000]) assert.equal(padTexel(views.pad, t)[0], 0, `LED 1 is dark at ${t}`);
  // LED 2: only the logo.
  paintCaseMousepad(T, views.pad, one(2));
  assert.ok(views.pad.logo.emissive.r > 1 && padDark(views.pad));
  // The two meet smoothly: one colour on both runs makes an even rim through the handover.
  const white = [255, 255, 255];
  const handover = Array.from({length: 40}, (_, k) => padRimColor([white, white, [0, 0, 0]], FRONT_RIGHT - 500 + k * 13)[0]);
  assert.ok(Math.max(...handover) - Math.min(...handover) <= 2, `${handover}`);
  // Full brightness keeps its hue below white (the stand's and the fans' knee).
  const [r, g, b] = padRimColor([[255, 64, 0], [255, 64, 0], [0, 0, 0]], 600);
  const linear = c => ((c / 255 + .055) / 1.055) ** 2.4;
  assert.ok(r < 255 && b === 0 && Math.abs(linear(g) / linear(r) - linear(64)) < .02, `${r} ${g} ${b}`);
});

test('a mousepad frame of any other length, or an unavailable one, leaves the pad unlit', () => {
  for (const count of [2, 4]) {
    const views = scene();
    const layout = layoutOf(todaysLights([{...PAD_LIGHT, led_count: count, led_names: undefined}]), count === 2 ? '02020202' : '04040404');
    assert.equal(paintLights(T, views, decodeLighting(encode(layout, colorOf), layout)).pad, false, `${count} LEDs`);
    assert.ok(!views.pad.live && views.pad.logo.emissive.getHex() === 0 && padDark(views.pad));
  }
  const views = scene(), layout = layoutOf(todaysLights([PAD_LIGHT]), '03030303');
  assert.equal(paintLights(T, views, decodeLighting(encode(layout, colorOf, id => id !== 'mousepad'), layout)).pad, false);
  for (const broken of [null, {status: 'ok', colors: [[1, 2, 3], [4, 5, 6], [7, 8]]}, {status: 'ok', colors: [[1, 2, 3], [4, 5, 6], [7, 8, 300]]}])
    assert.equal(paintCaseMousepad(T, views.pad, broken), false);
});

test("the mouse is in the pad's hub when it shares the pad controller's root port and every hub port but the last", () => {
  const reading = devices => ({devices}), padAt = (location, hubs) => ({...PAD_USB, location, hubs}), mouseAt = (location, hubs) => ({vendor: '1b1c', product: '1b5c', location, hubs});
  assert.deepEqual(PAD_USB, {vendor: '1b1c', product: '1bc9'});
  // A reading: the pad's controller at hub ports 4.1, the mouse at 4.3, behind the board's USB 2.0 hub.
  assert.equal(mousePadPort(reading([padAt('0x80000206', [4, 1]), mouseAt('0x80000206', [4, 3])])), 3);
  assert.equal(mousePadPort(reading([padAt('0x80000001', [1]), mouseAt('0x80000001', [2])])), 2, 'the pad straight in a root port');
  assert.equal(mousePadPort(reading([padAt('0x80000206', [4, 1]), mouseAt('0x80000206', [3])])), null, 'beside the pad, not in it');
  assert.equal(mousePadPort(reading([padAt('0x80000206', [4, 1]), mouseAt('0x80000204', [4, 3])])), null, 'another root port');
  assert.equal(mousePadPort(reading([padAt('0x80000206', [4, 1]), mouseAt('0x80000206', [5, 3])])), null, 'another hub');
  assert.equal(mousePadPort(reading([padAt('0x80000206', [4, 1]), mouseAt('0x80000206', [4, 3, 1])])), null, 'deeper');
  assert.equal(mousePadPort(reading([mouseAt('0x80000206', [4, 3])])), null, 'no pad');
  assert.equal(mousePadPort(reading([padAt('0x80000206', [4, 1])])), null, 'no mouse');
  for (const broken of [null, {}, {devices: 'x'}, reading([null]), reading([padAt('0x80000206', [4, 1]), mouseAt('0x80000206', null)])]) assert.equal(mousePadPort(broken), null);
});

test("the pad's hub ports are the box's sockets: 3 in its right side, 2 in its front", () => {
  assert.deepEqual(PAD_HUB_PORTS, {2: 'front', 3: 'side'});
  const pad = createCaseMousepad(T), {front, side} = pad.sockets, root = new T.Vector3(...padToCase([0, 0, 0]));
  const along = ([x, , z]) => new T.Vector3(x, 0, z).sub(root.clone().setY(0));
  // The side socket faces the pad's right end, the front one its front edge (toward the owner).
  assert.ok(new T.Vector3(...side.outward).dot(along(padToCase([1, 0, 0]))) > .99, 'side faces the right end');
  assert.ok(new T.Vector3(...front.outward).dot(along(padToCase([0, 0, 1]))) > .99, 'front faces the owner');
  // The box straddles the back edge: both sockets are over the pad or within a box's depth of it.
  assert.ok(onPad(side.position[0], side.position[2], 25) && onPad(front.position[0], front.position[2]));
  assert.ok(side.name.includes('side') && front.name.includes('front') && side.level && front.level);
});

test("the pad's card names its model and what it is, and says whether the PC sees it and where", () => {
  assert.ok(PAD_INFO.model.includes('MM700') && PAD_INFO.kind && /1,220 × 610 mm/.test(PAD_INFO.about) && /USB hub/.test(PAD_INFO.about) && /mouse plugs into it/.test(PAD_INFO.about));
  assert.deepEqual(padStatus(null, null), {state: 'unknown', text: 'Checking', where: 'Waiting for the PC\'s USB report'});
  assert.deepEqual(padStatus({devices: [{vendor: '1b1c', product: '1b5c', location: '0x80000206', hubs: [3]}]}, null),
    {state: 'missing', text: 'Not plugged in', where: 'The PC does not see it on USB'});
  const seen = {devices: [{...PAD_USB, location: '0x80000206', hubs: [4, 1]}]};
  assert.deepEqual(padStatus(seen, null), {state: 'connected', text: 'Connected', where: 'In a USB port not mapped yet'});
  assert.equal(usbSocketFor(seen, PAD_USB.vendor, PAD_USB.product), null, 'behind its own hub: never in a mapped socket');
});

test('the MM700 lies life size on the desk behind the case, at right angles to it, with the mouse on it', () => {
  const pad = createCaseMousepad(T);
  let draws = 0;
  pad.root.traverse(o => {if (o.isMesh) draws++;});
  assert.ok(draws <= 16, `pad draws ${draws}`);
  pad.root.updateMatrixWorld(true);
  // The pad itself, in its own frame: 1,220 × 610 × 4 mm on the desk.
  const own = new T.Box3();
  for (const o of pad.root.children) if (o.isMesh && /cloth|Light band|Rubber/.test(o.name)) {o.geometry.computeBoundingBox(); own.union(o.geometry.boundingBox);}
  const size = own.getSize(new T.Vector3());
  assert.ok(Math.abs(size.x - PAD_DIMENSIONS.width) < .5 && Math.abs(size.z - PAD_DIMENSIONS.depth) < .5 && Math.abs(own.max.y - PAD_DIMENSIONS.height) < .01 && own.min.y >= 0, `${size.x} × ${size.z}`);
  const all = new T.Box3();
  pad.root.children.filter(o => o.isMesh && !o.name.includes('desk')).forEach(o => all.expandByObject(o));
  assert.ok(Math.abs(all.min.y) < .01 && Math.abs(all.max.y - PAD_DIMENSIONS.height - 17.5) < .1, `the hub box stands ${all.max.y} mm`);
  // With the sample build: behind the case's rear, beside the glass side, its long side across the case.
  assert.ok(all.max.x < -278 - 150 && all.min.z > 125 && all.max.z > 1300, `${all.min.x} ${all.max.x} ${all.min.z} ${all.max.z}`);
  assert.ok(Math.abs(PAD_POSE.rotationY - 90) <= 10, 'at right angles to the case');
  const right = padToCase([610, 0, 0]), left = padToCase([-610, 0, 0]);
  assert.ok(right[2] < left[2] && Math.abs(right[0] - left[0]) < 120, 'its right end toward the glass');
  assert.deepEqual(caseToPad(padToCase([123, 4, -56])).map(v => +v.toFixed(6)), [123, 4, -56]);
  // Clear of the case, the antenna and the stand.
  const model = createCaseModel(T); model.root.updateMatrixWorld(true);
  for (const other of [model.root, createCaseAntenna(T).root, createCaseStand(T).root]) {
    other.updateMatrixWorld(true);
    assert.equal(new T.Box3().setFromObject(other).intersectsBox(all), false, `clear of ${other.name}`);
  }
  // The mouse lies on the cloth, its nose away from the owner (toward the pad's back).
  const mouse = createCaseMouse(T); mouse.root.updateMatrixWorld(true);
  const box = new T.Box3().setFromObject(mouse.root);
  assert.equal(MOUSE_POSE.position[1], PAD_DIMENSIONS.height);
  assert.ok(Math.abs(box.min.y - PAD_DIMENSIONS.height) < .5, `${box.min.y}`);
  for (const [x, z] of [[box.min.x, box.min.z], [box.max.x, box.min.z], [box.min.x, box.max.z], [box.max.x, box.max.z]]) assert.ok(onPad(x, z, -25), `mouse corner ${x} ${z} on the pad`);
  const nose = new T.Vector3(1, 0, 0).applyQuaternion(mouse.root.quaternion), back = new T.Vector3(...padToCase([0, 0, -1])).sub(new T.Vector3(...padToCase([0, 0, 0])));
  assert.ok(nose.dot(back) > .85, 'the nose points away from the owner');
  assert.equal(new T.Box3().setFromObject(mouse.root).intersectsBox(new T.Box3().setFromObject(pad.root.children.find(o => o.name.includes('Hub cap')))), false, 'clear of the hub box');
});

test("the mouse's cable runs to the pad's hub socket it is in; the pad's own cable goes under the case", () => {
  const pad = createCaseMousepad(T), mouse = createCaseMouse(T);
  for (const socket of [pad.sockets.side, pad.sockets.front]) {
  assert.ok(socket.level && socket.kind === 'usb-a');
  setMouseCable(T, mouse, socket);
  const plug = mouse.cable.children.find(o => o.name === 'USB-A plug'), cable = mouse.cable.children.find(o => o.name === 'Cable');
  assert.ok(plug && cable);
  assert.deepEqual(plug.position.toArray(), socket.position);
  // Its long side lies level in the box's front face.
  const across = new T.Vector3(1, 0, 0).applyQuaternion(plug.quaternion);
  assert.ok(Math.abs(across.y) < 1e-6, 'level');
  const path = cable.geometry.parameters.path, length = path.getLength();
  assert.ok(length > 150 && length < 500, `a short run (${length} mm)`);
  const points = path.getPoints(200);
  // Along the cloth, never through it (the side socket's first few centimetres
  // leave the box over the pad's back edge, above the desk).
  assert.ok(points.every(p => p.y >= (onPad(p.x, p.z) ? PAD_DIMENSIONS.height + 1.6 : 1.5)), 'never through the pad or the desk');
  assert.ok(points.slice(Math.ceil(.2 * points.length)).every(p => onPad(p.x, p.z)), 'on the cloth once clear of the box');
  }
  // Not in the hub: off the pad's right end and under the case.
  setMouseCable(T, mouse, null);
  const floor = mouse.cable.children.find(o => o.name === 'Cable').geometry.parameters.path.getPoints(200);
  assert.ok(floor.at(-1).x > -278 && Math.abs(floor.at(-1).z) < 125, 'ends under the case');
  assert.ok(floor.every(p => p.y >= (onPad(p.x, p.z, 0) ? PAD_DIMENSIONS.height : 0) + 1.5), 'over the pad where it crosses it');
  // The pad's USB-C cable: from the plug in the box's back, round its back corner, under the case.
  setPadCable(T, pad, null);
  assert.deepEqual(pad.cable.children.map(o => o.name), ['Cable']);
  const run = pad.cable.children[0].geometry.parameters.path.getPoints(200);
  assert.ok(run.at(-1).x > -278 && Math.abs(run.at(-1).z) < 125, 'under the case');
  assert.ok(run.every(p => p.y >= (onPad(p.x, p.z, 0) ? PAD_DIMENSIONS.height : 0) + 1.8), 'on the desk, never through the pad');
  const first = pad.cable.children[0].geometry;
  setPadCable(T, pad, null);
  assert.equal(pad.cable.children[0].geometry, first, 'unchanged: nothing rebuilt');
});

// ---- full brightness stays in the fans ---------------------------------------
test("a fan's loop keeps observed colours up to the knee and compresses only their brightness above it", async () => {
  const {fillFanLight, kneeScale, KNEE, FAN_MODELS, LIGHT_TEXELS} = await import(new URL('case-fans.js', assets));
  assert.equal(kneeScale(KNEE), 1);
  assert.equal(kneeScale(.1), 1);
  for (const [a, b] of [[.3, .5], [.5, .8], [.8, 1]]) assert.ok(kneeScale(a) * a < kneeScale(b) * b, 'brighter never shows darker');
  assert.ok(kneeScale(1) < .5, 'full brightness is held well below white');
  const rows = FAN_MODELS.QX.segments.length, texel = (data, i) => Array.from(data.slice(i * 4, i * 4 + 3));
  const fill = color => {const data = new Uint8Array(LIGHT_TEXELS * 4 * 4); const mean = fillFanLight(data, 'fan-2', FAN_MODELS.QX.segments, Array.from({length: 34}, () => color)); return {data, mean};};
  // A colour at the brightness the loops were drawn at shows as observed at
  // the loop's brightest texel, right at an LED.
  const brightest = data => Array.from({length: LIGHT_TEXELS}, (_, i) => texel(data, i)).sort((p, q) => q[0] - p[0])[0];
  const [dr, dg] = brightest(fill([120, 40, 0]).data);
  assert.ok(Math.abs(dr - 120) <= 1 && Math.abs(dg - 40) <= 1, `${dr} ${dg}`);
  // Full brightness keeps its hue: the channels keep their ratios, the peak drops.
  const full = fill([255, 64, 0]), [r, g, b] = texel(full.data, 0);
  assert.ok(r < 255 && r > 0 && b === 0, `${r} ${g} ${b}`);
  const linear = c => ((c / 255 + .055) / 1.055) ** 2.4;
  assert.ok(Math.abs(linear(g) / linear(r) - linear(64) / linear(255)) < .02, 'the hue is the observed one');
  // The light thrown round the fan still comes from the observed colours.
  assert.ok(Math.abs(full.mean[0] - 1) < 1e-6 && rows === 4);
});

test("the stream's usb and gpus events reach the view, and the usb one places the mouse's plug", () => {
  const readings = [], gpuReadings = [];
  const {source} = connect({onUSB: reading => readings.push(reading), onGPUs: reading => gpuReadings.push(reading)});
  const reading = {devices: [{vendor: '1b1c', product: '1b5c', location: '0x80000204', hubs: []}]};
  source.emit('usb', reading);
  assert.deepEqual(readings, [reading]);
  assert.equal(usbSocketFor(readings[0], '1b1c', '1b5c'), 'lan1-usb');
  const gpuReading = {cards: [{vendor: '1002', device: '7551', subsystem_vendor: '148c', subsystem_device: '2443'}]};
  source.emit('gpus', gpuReading);
  assert.deepEqual(gpuReadings, [gpuReading]);
  assert.deepEqual(readings, [reading], 'the gpus event does not reach the usb handler');
});
