// The page's reading of the self-describing lighting stream (rgb8-lights-v1), on a made-up
// PC's lights: a frame is sliced by its layout, a light of a kind the page does not know is
// listed and swatched, and a stale stream or an engine that is not there blanks every light.
// And one short test each for the memory, the board, the processor, the cards, the ZWA-2
// antenna and the mouse pad drawings. Frames are built here from the documented format, not
// from this project's code; synthetic colours and ids only, no browser, network or household
// data.
import test from 'node:test';
import assert from 'node:assert/strict';
import {counted} from './build_work.mjs';

const assets = new URL('../orchestratorgb/page/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {decodeLighting, validLightingLayout, LiveConnection} = await import(new URL('case-live.js', assets));
const {paintLights, stripReadout, lightWords, lightSwatch, listedLights} = await import(new URL('case-lights.js', assets));
const {createCaseModel, IO_WINDOW, SLOT_COVERS, SLOT_PLANE} = await import(new URL('case-model.js', assets));
const {CASE_MOUNTS, createCaseFan, createFan, caseToLayout} = await import(new URL('case-fans.js', assets));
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

// A made-up PC's lights, arranged like no PC's and in no engine's order: two fans, a strip
// with a tail after it, a stick, a mouse and a screen's one light; `extra` adds lights.
function madeUpLights(extra = []) {
  return [
    {id: 'ram-7', kind: 'ram', name: 'A made-up stick', led_count: 8, slot: 'DDR4_B1', future_field: {anything: true}},
    {id: 'fan-a', kind: 'fan', name: 'A made-up LX', led_count: 18, channel: 3, model: 'LX', zones: zones([['outer ring', 12], ['inner ring', 6]])},
    {id: 'case-strip', kind: 'strip', name: 'A made-up strip', led_count: 40, zones: zones([['strip', 13], ['downstream', 27, {mapped: false}]])},
    {id: 'mouse', kind: 'mouse', name: 'A made-up mouse', led_count: 4, zones: zones([['front windows', 1], ['scroll wheel', 1], ['palm logo', 1], ['rear bar', 1]])},
    {id: 'fan-b', kind: 'fan', name: 'A made-up QX', led_count: 34, channel: 9, model: 'QX', zones: zones([['front outer ring', 12], ['back outer ring', 12], ['front inner ring', 6], ['back inner ring', 4]])},
    {id: 'lcd-1', kind: 'lcd', name: 'A made-up screen', led_count: 1, width: 320, height: 240},
    ...extra,
  ];
}
const MADE_UP_FANS = new Set(['fan-a', 'fan-b']);
// The drawings that light those: the two fans, drawn from their kinds where nobody's stand, the case's strip, the mouse and the stick.
function madeUpScene(devices = madeUpLights()) {
  const fan = (id, kind, at) => createFan(T, {kind, size: 120, id}, {position: caseToLayout(at), rotation: [0, 0, 0], airflow: -1});
  const rack = createCaseRam(T); setRamSlots(T, rack, devices);
  return {fanViews: new Map([['fan-a', fan('fan-a', 'LX', [40, 250, -20])], ['fan-b', fan('fan-b', 'QX', [-60, 380, 10])]]),
    model: createCaseModel(T), mouse: createCaseMouse(T), rams: rack.sticks};
}

// ---- the reader --------------------------------------------------------------
test('a frame is sliced by its layout: every light, every LED byte, its availability bit', () => {
  const layout = layoutOf(madeUpLights(), 'f8c0b403');
  assert.ok(validLightingLayout(layout));
  assert.deepEqual([layout.devices.length, layout.led_total], [6, 105]);
  const lights = decodeLighting(encode(layout, colorOf, id => id !== 'fan-a' && id !== 'mouse'), layout);
  assert.equal(lights.size, layout.devices.length);
  for (const device of layout.devices) {
    const light = lights.get(device.id), live = device.id !== 'fan-a' && device.id !== 'mouse';
    assert.equal(light.status, live ? 'ok' : 'unavailable', device.id);
    assert.deepEqual(light.colors, live ? Array.from({length: device.led_count}, (_, led) => colorOf(device.id, led)) : null, device.id);
    assert.equal(light.kind, device.kind);
  }
  assert.deepEqual(lights.get('ram-7').future_field, {anything: true}, 'unknown fields pass through untouched');
  assert.throws(() => decodeLighting(encode(layout, colorOf).slice(0, -8), layout), /does not match/);
});

test('a layout with a new light of an unknown kind decodes, lists and swatches it', () => {
  const layout = layoutOf(madeUpLights([{id: 'cooler', kind: 'unknown', name: 'cooler', led_count: 8}]), '0badc0de');
  assert.equal(layout.devices.length, 7);
  const lights = decodeLighting(encode(layout, colorOf), layout), cooler = lights.get('cooler');
  assert.equal(cooler.kind, 'unknown');
  assert.deepEqual(cooler.colors, Array.from({length: 8}, (_, led) => colorOf('cooler', led)));
  const listed = listedLights(layout, MADE_UP_FANS);
  assert.equal(listed[0].id, 'case-strip');
  assert.deepEqual(listed.map(d => d.id).sort(), ['case-strip', 'cooler', 'lcd-1', 'mouse', 'ram-7']);
  assert.deepEqual(lightWords(cooler, undefined), {state: 'live', text: 'Live'});
  assert.match(lightSwatch(cooler), /^linear-gradient\(90deg,rgb\(/);
  // A fan the view has no mount for is listed rather than dropped.
  const newFan = layoutOf(madeUpLights([{id: 'fan-19', kind: 'fan', name: 'New fan', led_count: 18}]), '0badc0df');
  assert.ok(listedLights(newFan, MADE_UP_FANS).some(d => d.id === 'fan-19'));
});

test('a stale heartbeat and an unavailable engine blank every light', () => {
  const layout = layoutOf(madeUpLights(), 'f8c0b403'), views = madeUpScene();
  const {source, seen} = connect();
  source.emit('lighting-layout', layout); source.emit('lighting', encode(layout, colorOf));
  assert.deepEqual(paintLights(T, views, seen.lights.at(-1)), {fans: 2, strip: true, tail: true, mouse: true, ram: 1, stand: false, pad: false, keyboard: false}, 'every one lit first');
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
  assert.deepEqual(lightWords(dark.get('ram-7'), {mode: 'scene', status: 'unavailable', reason: 'Engine unavailable'}), {state: 'offline', text: 'Offline'});
  assert.deepEqual(lightWords(dark.get('ram-7'), {mode: 'off'}), {state: 'off', text: 'Off'});
  assert.equal(lightSwatch(dark.get('ram-7')), 'none');
});

// ---- the RAM -------------------------------------------------------------------
// A board's report: an unlit Ripjaws V and a lit Trident Z RGB per channel.
const MEMORY = {modules: [{slot: 'DDR4_A1', model: 'Ripjaws V', part: 'F4-3600C14-16GVKA', lit: false},
  {slot: 'DDR4_B1', model: 'Ripjaws V', part: 'F4-3600C14-16GVKA', lit: false},
  {slot: 'DDR4_A2', model: 'Trident Z RGB', part: 'F4-3200C14-16GTZR', lit: true},
  {slot: 'DDR4_B2', model: 'Trident Z RGB', part: 'F4-3200C14-16GTZR', lit: true}]};

// A made-up board's report, arranged like no PC's: a lit Trident Z RGB in one slot and an unlit Ripjaws V in another.
const MADE_UP_MEMORY = {modules: [{slot: 'DDR4_B1', model: 'Trident Z RGB', lit: true}, {slot: 'DDR4_A2', model: 'Ripjaws V', lit: false}]};

test("a stick's light bar shows its observed colours from end to end as LEDs give light, compressing only brightness", () => {
  const rack = createCaseRam(T); setRamModules(T, rack, MADE_UP_MEMORY); setRamSlots(T, rack, [{id: 'ram-0', kind: 'ram', slot: 'DDR4_B1'}]);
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
  assert.equal(paintCaseRam(T, rack.slots.get('DDR4_A2'), {status: 'ok', colors}), false, 'an unlit stick has nothing to paint');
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
  // One ASUS Turbo in a made-up PC's middle slot: the card's own faces, wherever a build stands it.
  const card = createCaseGpus(T, [{id: 'gpu-2', model: 'turbo', slot: 'PCIEX8', covers: [5, 6]}]).cards[0], found = hairlines(card.root);
  const kinds = [...new Set(found)];
  assert.equal(found.length, 0, `${found.length} faces a hair in front of others: ${kinds.slice(0, 6).join('; ')}`);
  // The prints and lines themselves are there.
  const names = new Set();
  card.root.traverse(o => {if (o.isMesh && o.material.polygonOffset) names.add(o.material.name);});
  assert.deepEqual([...names].sort(), ['Lines and openings', 'Print']);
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

// ---- the MM700 mouse pad ------------------------------------------------------
const PAD_LIGHT = {id: 'mousepad', kind: 'mousepad', name: 'MM700 RGB mousepad', led_count: 3, led_names: ['edge', 'right-end', 'logo']};
// The rim's texel at `t` millimeters round from the hub box the long way (the
// texture runs the other way round, from the box along the back to the right).
const padTexel = (view, t) => {const s = ((PAD_PERIMETER - t) % PAD_PERIMETER + PAD_PERIMETER) % PAD_PERIMETER, i = Math.floor(s / PAD_PERIMETER * 256) % 256;
  return Array.from(view.light.data.slice(i * 4, i * 4 + 3));};
const padDark = view => view.light.data.every((v, k) => k % 4 === 3 || v === 0);

test('the mouse pad is painted by its id: the long run of the rim, the right end and the logo', () => {
  const layout = layoutOf([PAD_LIGHT], '6d6d6d6d'), views = {fanViews: new Map(), pad: createCaseMousepad(T)};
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
