// Property checks for the page's own reading of the lighting stream
// (orchestratorgb/page/case-live.js, format rgb8-lights-v1): for made-up sets of lights and
// colours, the frames the viewer's Python side packs (orchestratorgb/map/lighting_layout.py,
// orchestratorgb/page/viewer_stream.py) decode in the page's code to the same colours for the
// same lights. The rules are docs/VIEWER_API.md's, "Lighting stream" and its
// "Compatibility contract": size and slice frames from the layout, never assume
// a number of devices or LEDs or an order; a frame for another revision waits for
// its layout; a light the page does not know is drawn by nobody and moves no
// other. The inputs are this file's own (tests/props.mjs, seeded); python3, run
// from the checkout this file is in, packs every try of a property in one run.
import test from 'node:test';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {decodeLighting, validLightingLayout, LiveConnection} from '../orchestratorgb/page/case-live.js';
import {listedLights, stripReadout} from '../orchestratorgb/page/case-lights.js';
import {forall, gen} from './props.mjs';

const ROOT = fileURLToPath(new URL('..', import.meta.url));

function python(script, input = null) {
  return JSON.parse(execFileSync('python3', ['-c', script],
    {cwd: ROOT, input: JSON.stringify(input), encoding: 'utf8', maxBuffer: 1 << 28}));
}

// The Python side as the viewer runs it: the layout for the lights, and the frame
// packed with it from what /v1/lighting says each light shows.
const PACK = `
import json, sys
from orchestratorgb.map.lighting_layout import layout
from orchestratorgb.page.viewer_stream import lighting_frame
packed = []
for lights, lighting in json.load(sys.stdin):
    described = layout(tuple((device, count) for device, count in lights))
    packed.append({'layout': described, 'frame': lighting_frame(described, lighting)})
print(json.dumps(packed))
`;
const LIGHTS = python('import json; from orchestratorgb.engine.state import LIGHTS; print(json.dumps(list(LIGHTS.items())))');
const STRANGERS = ['cooler', 'widget-7', 'fan-99', 'ram-9', 'gpu-1', 'monitor', 'deck-dial', 'case strip', 'ключ', ''];

// Every try's input first, so that one python3 run packs them all; then the same
// tries again (the same name, so the same seed and the same inputs) with what the
// Python side made of each. pack(...values) gives the [lights, lighting] to pack.
// With PROPS_SEED=random each forall would draw a seed of its own, so one is drawn
// here for both (and a failure names the seed that makes it again).
function forallPacked(gens, pack, check, {name, runs} = {}) {
  const wanted = process.env.PROPS_SEED;
  if (wanted === 'random') process.env.PROPS_SEED = String(Math.floor(Math.random() * 2 ** 32));
  try {
    const asked = [];
    forall(gens, (...values) => {asked.push(pack(...values));}, {name, runs});
    const made = python(PACK, asked.flat());
    let at = 0;
    forall(gens, (...values) => {
      const mine = made.slice(at, at + pack(...values).length);
      at += mine.length;
      check(...values, mine);
    }, {name, runs});
  } finally {
    if (wanted === undefined) delete process.env.PROPS_SEED;
    else process.env.PROPS_SEED = wanted;
  }
}

function shuffled(list, rnd) {
  const out = list.slice();
  for (let i = out.length - 1; i > 0; i--) {
    const j = rnd.int(0, i);
    [out[i], out[j]] = [out[j], out[i]];
  }
  return out;
}

// A set of lights in an order: some of the app's own (state.LIGHTS; their counts now and then not
// theirs), lights this page does not know anywhere among them, each id once.
function lightsOf(rnd) {
  if (rnd.next() < 0.1) return LIGHTS.map(([id, count]) => [id, count]);
  const pool = shuffled(LIGHTS, rnd);
  const chosen = pool.slice(0, rnd.pick([0, 1, pool.length, rnd.int(0, pool.length)])).map(([id, count]) =>
    [id, rnd.next() < 0.15 ? rnd.pick([0, 1, Math.max(0, count - 1), count + 1, 13, 146, rnd.int(0, 200)]) : count]);
  for (const id of shuffled(STRANGERS, rnd).slice(0, rnd.pick([0, 0, 1, 3])))
    chosen.splice(rnd.int(0, chosen.length), 0, [id, rnd.pick([0, 1, 8, rnd.int(0, 64)])]);
  return chosen;
}

// What /v1/lighting may say a light shows: mostly every LED a colour, else a count
// that is not its own or a channel that is not one.
function rendered(rnd, count) {
  const colors = Array.from({length: count}, () => [0, 1, 2].map(() => rnd.pick([0, 255, rnd.int(0, 255)])));
  const roll = rnd.next();
  if (roll < 0.12 && count) colors[rnd.int(0, count - 1)][rnd.int(0, 2)] = rnd.pick([256, -1, true, false, 254.5, null, '7', 2 ** 70]);
  else if (roll < 0.2) {if (count && rnd.next() < 0.5) colors.pop(); else colors.push([1, 2, 3]);}
  else if (roll < 0.25 && count) colors[rnd.int(0, count - 1)] = rnd.pick([[1, 2], [1, 2, 3, 4], null, 'abc', {r: 1}]);
  else if (roll < 0.3) return rnd.pick([null, 'nothing', 7, {0: [1, 2, 3]}]);
  return colors;
}

function entryFor(rnd, count) {
  if (rnd.next() < 0.03) return rnd.pick([5, null, 'x', []]);
  let observed = {status: rnd.pick(['ok', 'ok', 'ok', 'unavailable', 'stale', null, 'OK']), rendered_colors: rendered(rnd, count)};
  if (rnd.next() < 0.03) observed = rnd.pick(['ok', null, [observed]]);
  return {led_count: count, observed};
}

function lightingFor(rnd, lights) {
  const lighting = {};
  for (const [id, count] of lights) if (rnd.next() >= 0.05) lighting[id] = entryFor(rnd, count);
  return lighting;
}

const frames = gen((rnd) => {
  const lights = lightsOf(rnd);
  return [lights, lightingFor(rnd, lights)];
});

const isObject = (value) => value !== null && typeof value === 'object' && !Array.isArray(value);

// What a light's slot must carry, by docs/VIEWER_API.md: its colours when its entry
// says ok and every LED is [r, g, b] of whole numbers 0-255, as many as the layout
// says; anything else arrives as not there ("an unavailable light has its bit
// cleared and zero bytes"), whatever is wrong with it.
function liveColours(lighting, id, count) {
  const observed = isObject(lighting[id]) ? lighting[id].observed : undefined;
  if (!isObject(observed) || observed.status !== 'ok') return null;
  const colors = observed.rendered_colors;
  const ok = Array.isArray(colors) && colors.length === count && colors.every((rgb) => Array.isArray(rgb) && rgb.length === 3
    && rgb.every((c) => typeof c === 'number' && Number.isInteger(c) && c >= 0 && c <= 255));
  return ok ? colors : null;
}

const bytesOf = (encoded) => atob(encoded);
const encodedOf = (binary) => btoa(binary);

test('a frame of any colours for any lights decodes in the page to the same colours for the same lights', () => {
  forallPacked([frames], (made) => [made], ([lights, lighting], [packed]) => {
    assert.ok(validLightingLayout(packed.layout), 'the page takes every layout the viewer makes');
    const decoded = decodeLighting(packed.frame, packed.layout);
    assert.deepEqual([...decoded.keys()], lights.map(([id]) => id));
    for (const [id, count] of lights) {
      const light = decoded.get(id), expected = liveColours(lighting, id, count);
      assert.equal(light.status, expected ? 'ok' : 'unavailable', id);
      assert.deepEqual(light.colors, expected, id);
      assert.equal(light.led_count, count);
      assert.equal(light.kind, packed.layout.devices.find((device) => device.id === id).kind);
    }
  }, {name: 'stream: python frames decode in the page', runs: 300});
});

test('the page sizes and slices a frame by its layout and by nothing else', () => {
  forallPacked([frames], (made) => [made], (made, [packed]) => {
    const {layout, frame} = packed, binary = bytesOf(frame);
    assert.equal(binary.length, 5 + Math.ceil(layout.devices.length / 8) + 3 * layout.led_total);
    // a frame packed for another revision waits for its layout
    const other = {...layout, revision: ((parseInt(layout.revision, 16) ^ 1) >>> 0).toString(16).padStart(8, '0')};
    assert.equal(decodeLighting(frame, other), null);
    // a frame that does not match its layout is refused, never read as some other lights
    assert.throws(() => decodeLighting(encodedOf(binary + '\0\0\0'), layout), /does not match/);
    if (binary.length > 5) assert.throws(() => decodeLighting(encodedOf(binary.slice(0, -1)), layout), /does not match/);
    assert.throws(() => decodeLighting(encodedOf('\x02' + binary.slice(1)), layout), /version/);
    // its fields are read from the layout alone: extra ones change nothing
    const roomy = {...layout, future: {x: 1}, devices: layout.devices.map((device) => ({...device, future: [1, 2]}))};
    assert.ok(validLightingLayout(roomy));
    const plain = decodeLighting(frame, layout), widened = decodeLighting(frame, roomy);
    for (const [id, light] of plain) assert.deepEqual([widened.get(id).status, widened.get(id).colors], [light.status, light.colors]);
  }, {name: 'stream: frames are sized and sliced by their layout', runs: 200});
});

// A light set, and the same set with one light the page does not know put in at
// any place, its colours and availability whatever they are.
const withStranger = gen((rnd) => {
  const lights = lightsOf(rnd).filter(([id]) => !STRANGERS.includes(id));
  const lighting = lightingFor(rnd, lights);
  const stranger = rnd.pick(STRANGERS), count = rnd.pick([0, 1, 8, rnd.int(0, 64)]), at = rnd.int(0, lights.length);
  const more = lights.slice();
  more.splice(at, 0, [stranger, count]);
  return [[lights, lighting], [more, {...lighting, [stranger]: entryFor(rnd, count)}]];
});

class Source {
  constructor() {this.listeners = new Map();}
  addEventListener(type, callback) {this.listeners.set(type, callback);}
  emit(type, data) {this.listeners.get(type)?.({data, lastEventId: ''});}
  close() {}
}

test('a light the page does not know is ignored, and moves no light it knows', () => {
  forallPacked([withStranger], (pair) => pair, ([[lights, lighting], [more]], [alone, among]) => {
    const source = new Source(), seen = [];
    const connection = new LiveConnection({onLighting: (decoded) => seen.push(decoded), onMotion() {}, onLayout() {},
      onLayoutError() {}, onOffline() {}, createSource: () => source, now: () => 0, schedule: () => 1, cancel: () => {}});
    connection.start();
    source.emit('lighting-layout', JSON.stringify(alone.layout));
    source.emit('lighting', alone.frame);
    source.emit('lighting', among.frame);                    // packed for the other layout: it waits
    assert.equal(seen.length, 1);
    source.emit('lighting-layout', JSON.stringify(among.layout));
    source.emit('lighting', among.frame);
    assert.equal(seen.length, 2);
    const [before, after] = seen, stranger = more.find(([id]) => !lights.some(([known]) => known === id))[0];
    assert.equal(after.get(stranger).kind, 'unknown');
    for (const [id, count] of lights) {
      assert.deepEqual([after.get(id).status, after.get(id).colors], [before.get(id).status, before.get(id).colors], id);
      assert.deepEqual(before.get(id).colors, liveColours(lighting, id, count), id);
    }
    if (before.has('case-strip')) assert.deepEqual(stripReadout(after.get('case-strip')), stripReadout(before.get('case-strip')));
    // the lights list: the stranger is listed like any other, and the rest keep their order
    const drawn = new Set(lights.filter(([id]) => id.startsWith('fan-')).map(([id]) => id));
    const listed = (layout) => listedLights(layout, drawn).map((device) => device.id);
    assert.deepEqual(listed(among.layout).filter((id) => id !== stranger), listed(alone.layout));
    assert.ok(listed(among.layout).includes(stranger));
    connection.stop();
  }, {name: 'stream: an unknown light is ignored, not misplaced', runs: 200});
});

// One thing wrong with a layout the viewer made: the page must not slice frames by it.
const spoilers = [
  ['an id twice', (layout) => layout.devices.length > 1 && {...layout, devices: layout.devices.map((d, i) => i === 1 ? {...d, id: layout.devices[0].id} : d)}],
  ['a gap before a light', (layout) => layout.devices.length > 1 && {...layout, devices: layout.devices.map((d, i) => i === 1 ? {...d, first_led: d.first_led + 1} : d)}],
  ['a total that is not the sum', (layout) => ({...layout, led_total: layout.led_total + 1})],
  ['a count that is not whole', (layout) => layout.devices.length > 0 && {...layout, devices: layout.devices.map((d, i) => i === 0 ? {...d, led_count: d.led_count + 0.5} : d)}],
  ['a count below zero', (layout) => layout.devices.length > 0 && {...layout, devices: layout.devices.map((d, i) => i === 0 ? {...d, led_count: -1} : d)}],
  ['an id that is not text', (layout) => layout.devices.length > 0 && {...layout, devices: layout.devices.map((d, i) => i === 0 ? {...d, id: 7} : d)}],
  ['a revision that is not eight hex', (layout) => ({...layout, revision: layout.revision.toUpperCase() === layout.revision ? 'xyz' : layout.revision.toUpperCase()})],
  ['no devices list', (layout) => ({...layout, devices: null})],
];

test('the page takes every layout the viewer makes and none it should not slice by', () => {
  forallPacked([frames, gen((rnd) => rnd.int(0, spoilers.length - 1))], (made) => [made], (made, which, [packed]) => {
    assert.ok(validLightingLayout(packed.layout));
    const [what, spoil] = spoilers[which], spoiled = spoil(structuredClone(packed.layout));
    if (spoiled) assert.equal(validLightingLayout(spoiled), false, what);
  }, {name: 'stream: layouts the page takes', runs: 200});
});
