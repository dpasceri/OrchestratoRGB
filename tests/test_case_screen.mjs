// The drawn monitor's glass and socket: what the page shows for the stream's
// `screen` and `display` readings. Headless, with the bundled three.js; no
// browser, network or hardware.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, existsSync } from 'node:fs';

const assets = new URL('../ledlab/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {createScreen, screenShows, sceneShader, SCREEN_SIZE, SCREEN_HZ, SCREEN_SLOW_HZ, FADES, STANDING, GLOW} = await import(new URL('case-screen.js', assets));
const {createCaseGpus, displayPlace, DISPLAY_PORTS, DISPLAY_CARDS, GPU_MODELS} = await import(new URL('case-gpus.js', assets));
const {LiveConnection} = await import(new URL('case-live.js', assets));
const NAMES = ['ember', 'beads', 'firefly'];

// A renderer that only records what it is asked to draw.
function fakeRenderer() {
  const log = [];
  let target = null;
  return {log, getRenderTarget: () => target, setRenderTarget(next) {target = next;}, getClearAlpha: () => 1, getClearColor: color => color,
    setClearColor() {}, clear() {log.push({clear: true});},
    render(scene) {const m = scene.children[0].material; log.push({name: m.name.split(' · ')[1], time: m.uniforms.uTime.value, fade: m.uniforms.uFade.value});}};
}
const scene = name => ({name, glsl: 'vec3 scene(vec2 uv) { return vec3(uv, 0.); }'});

test('the glass is black when the monitor sleeps or nothing is known, a plain glow when lit, the theme when the screen saver plays', () => {
  assert.equal(screenShows(null, NAMES), 'off');
  assert.equal(screenShows({saver: true, scene: 'ember', lit: null}, NAMES), 'off', 'not known to be lit: black');
  assert.equal(screenShows({saver: true, scene: 'ember', lit: false}, NAMES), 'off', 'the screen saver rests behind a sleeping monitor');
  assert.equal(screenShows({saver: false, scene: 'ember', lit: true}, NAMES), 'glow');
  assert.equal(screenShows({saver: true, scene: 'firefly', lit: true}, NAMES), 'firefly');
  assert.equal(STANDING, 'beads');
  assert.equal(screenShows({saver: true, scene: 'aurora', lit: true}, NAMES), 'beads', 'a theme with no copy shows the standing scene, as the screen saver does');
  assert.equal(screenShows({saver: true, scene: null, lit: true}, NAMES), 'beads');
  assert.equal(screenShows({saver: true, scene: 'ember', lit: true}, []), 'glow', 'with no copies at all the lit glass still glows');
  assert.equal(screenShows({saver: 'yes', scene: 'ember', lit: 1}, NAMES), 'off', 'only true counts');
});

test('the picture is small, drawn 30 times a second at most and only while something moves', () => {
  assert.deepEqual([...SCREEN_SIZE], [384, 162]);
  const renderer = fakeRenderer(), screen = createScreen(T, renderer, NAMES.map(scene));
  assert.equal(screen.texture.colorSpace, T.SRGBColorSpace);
  assert.deepEqual([screen.target.width, screen.target.height], [384, 162]);
  assert.deepEqual(screen.names, NAMES);
  renderer.log.length = 0;
  assert.equal(screen.update(0), true); assert.equal(screen.update(16), false, 'black glass is drawn once');
  assert.equal(screen.lit, false);
  // The monitor is lit: the glow comes up from black and then stands still.
  screen.set({saver: false, scene: 'ember', lit: true});
  let now = 1000, draws = 0;
  for (; now < 4000; now += 1000 / 60) draws += screen.update(now);
  assert.equal(screen.state.showing, 'glow'); assert.equal(screen.lit, true);
  assert.ok(draws > 20 && draws < 45, `the glow is drawn while it fades up, then no more (${draws})`);
  assert.equal(renderer.log.at(-1).name, 'glow'); assert.equal(renderer.log.at(-1).fade, 1);
  // The screen saver starts: to black in half a second, the theme up in one, from its own time zero.
  renderer.log.length = 0;
  screen.set({saver: true, scene: 'ember', lit: true});
  const began = now; draws = 0;
  for (; now < began + 3000; now += 1000 / 60) draws += screen.update(now);
  assert.ok(Math.abs(draws - 3 * SCREEN_HZ) <= 3, `about ${SCREEN_HZ} pictures a second from 60 frames a second (${draws / 3})`);
  const first = renderer.log.findIndex(entry => entry.name === 'ember');
  assert.ok(renderer.log.slice(0, first).every(entry => entry.clear || entry.name === 'glow'));
  assert.ok(renderer.log[first].time < .05 && renderer.log[first].fade < .1, 'the theme starts at its time zero, from black');
  assert.equal(renderer.log.at(-1).fade, 1);
  assert.ok(Math.abs(renderer.log.at(-1).time - (3 - FADES.dim)) < .1, 'its time runs in seconds from when it began to show');
  const up = renderer.log.filter(entry => entry.name === 'ember' && entry.fade < 1).length / SCREEN_HZ;
  assert.ok(Math.abs(up - FADES.first) < .15, `the first rise takes ${FADES.first} s (${up})`);
  // The lights change theme: down, then the next one up more slowly, as the screen saver does.
  renderer.log.length = 0; screen.set({saver: true, scene: 'firefly', lit: true});
  for (const end = now + 4000; now < end; now += 1000 / 60) screen.update(now);
  const rise = renderer.log.filter(entry => entry.name === 'firefly' && entry.fade < 1).length / SCREEN_HZ;
  assert.ok(Math.abs(rise - FADES.rise) < .15, `a theme change rises in ${FADES.rise} s (${rise})`);
  // The monitor goes to sleep: black, and nothing more is drawn.
  screen.set({saver: true, scene: 'firefly', lit: false});
  for (const end = now + 1500; now < end; now += 1000 / 60) screen.update(now);
  assert.equal(screen.state.showing, 'off'); assert.equal(screen.lit, false);
  renderer.log.length = 0;
  for (const end = now + 1000; now < end; now += 1000 / 60) screen.update(now);
  assert.equal(renderer.log.length, 0);
  // The stream is lost: the same.
  screen.set(null); assert.equal(screen.state.wanted, 'off');
});

test('out of view the glass is not drawn and changes at once; a slow device gets half the pictures', () => {
  const renderer = fakeRenderer(), screen = createScreen(T, renderer, NAMES.map(scene));
  let now = 0;
  const run = (ms, seen) => {let draws = 0; for (const end = now + ms; now < end; now += 1000 / 60) draws += screen.update(now, seen); return draws;};
  // Never seen: nothing is drawn, whatever the stream says.
  renderer.log.length = 0;
  screen.set({saver: true, scene: 'ember', lit: true});
  assert.equal(run(3000, false), 0); assert.equal(renderer.log.length, 0);
  assert.equal(screen.state.showing, 'ember', 'the change happened at once, with no fade nobody would see');
  assert.equal(screen.playing, true); assert.equal(screen.lit, true);
  // Turned into view: the picture is there in the first frame, fully up, at its own time.
  assert.equal(screen.update(now, true), true);
  assert.equal(renderer.log.length, 1); assert.equal(renderer.log[0].name, 'ember'); assert.equal(renderer.log[0].fade, 1);
  assert.ok(Math.abs(renderer.log[0].time - 3) < .05, 'its time ran on while it was out of view');
  const seen = run(2000, true); assert.ok(Math.abs(seen - 2 * SCREEN_HZ) <= 2, `${SCREEN_HZ} a second in view (${seen / 2})`);
  // Out of view again while the monitor goes to sleep, then back: black at once, drawn once.
  run(500, false); screen.set({saver: true, scene: 'ember', lit: false}); run(500, false);
  renderer.log.length = 0;
  assert.equal(run(1000, true), 1); assert.deepEqual(renderer.log, [{clear: true}]); assert.equal(screen.lit, false); assert.equal(screen.playing, false);
  // A still glow out of view stays as it was drawn: nothing to do on return.
  screen.set({saver: false, scene: 'ember', lit: true}); run(3000, true);
  renderer.log.length = 0; run(1000, false); assert.equal(run(1000, true), 0);
  // A device that is missing frames: half the pictures.
  assert.equal(SCREEN_SLOW_HZ, 15); assert.equal(screen.rate, SCREEN_HZ);
  screen.set({saver: true, scene: 'beads', lit: true}); run(4000, true);
  screen.rate = SCREEN_SLOW_HZ;
  const slow = run(2000, true); assert.ok(Math.abs(slow - 2 * SCREEN_SLOW_HZ) <= 2, `${SCREEN_SLOW_HZ} a second when slowed (${slow / 2})`);
});

test("a copy's shader is its scene wrapped in the screen saver's own preview curve", () => {
  const text = sceneShader(GLOW.glsl);
  assert.match(text, /uniform float uTime, uFade, uAspect; uniform vec2 uRes;/);
  assert.match(text, /vec3 scene\(vec2 uv\)/);
  assert.match(text, /\(1\. \+ peak \/ 9\.\) \/ \(1\. \+ peak\)/, 'highlights roll off as in encode.frag, with the headroom of 3');
  assert.doesNotMatch(text, /#version/);
});

test('each theme has a copy: one stateless scene function, small enough for a phone', async () => {
  for (const name of NAMES) {
    const url = new URL(`case-screen-${name}.js`, assets);
    assert.ok(existsSync(url), `${name} has a copy`);
    const {SCENE} = await import(url);
    assert.equal(SCENE.name, name);
    const code = SCENE.glsl.replace(/\/\*[\s\S]*?\*\//g, '').replace(/\/\/.*$/gm, '');
    assert.match(code, /vec3\s+scene\s*\(\s*vec2\s+\w+\s*\)/);
    assert.doesNotMatch(code, /#version|#include|\bprecision\s+(high|medium|low)p|uniform\s+float\s+uTime/, 'the page declares the version, precision and standard uniforms');
    assert.doesNotMatch(code, /\bwhile\s*\(/, 'every loop has a constant bound');
    assert.ok(readFileSync(url, 'utf8').length < 40000, 'a few hundred lines');
    const uniforms = SCENE.uniforms?.(T) ?? {};
    for (const [key, uniform] of Object.entries(uniforms)) {
      assert.match(key, /^u[A-Z]/); assert.ok('value' in uniform);
      if (uniform.value?.isTexture) {
        assert.ok(uniform.value.image.width <= 256 && uniform.value.image.height <= 256, 'a small texture');
        assert.equal(uniform.value.type, T.UnsignedByteType, 'eight bits: a phone filters them');
      }
    }
    // It builds into the page's material with the standard uniforms beside its own.
    const screen = createScreen(T, fakeRenderer(), [SCENE]), material = screen.materials.get(name);
    for (const key of ['uTime', 'uFade', 'uAspect', 'uRes', ...Object.keys(uniforms)]) assert.ok(key in material.uniforms, key);
  }
});

test("the monitor's socket comes from the card's ids and the socket's place on that card, never a kernel number", () => {
  const {cards} = createCaseGpus(T);
  const ids = maker => ({vendor: '1002', device: '7551', subsystem_vendor: maker, subsystem_device: '0000'});
  const reading = (maker, port, more = {}) => ({displays: [{connector: 'DP', port, ports: 4, connected: true, width: 5120, height: 2160, card: ids(maker), ...more}]});
  assert.deepEqual(displayPlace(null, cards), {card: null, socket: null, where: null});
  assert.deepEqual(displayPlace({displays: []}, cards), {card: null, socket: null, where: null});
  assert.deepEqual(displayPlace({displays: [null, 'DP', {connector: 'DP'}]}, cards), {card: null, socket: null, where: null}, 'malformed entries are ignored');
  // The PowerColor is the only card with its maker's id: the card is known, its socket only once confirmed.
  const powercolor = cards.find(card => card.model === 'powercolor');
  let place = displayPlace(reading(GPU_MODELS.powercolor.maker, 4), cards, {});
  assert.equal(place.card, powercolor); assert.equal(place.socket, null);
  assert.match(place.where, /^In the PowerColor card in the bottom slot \(PCIEX4\); which of its DisplayPort sockets is not confirmed yet$/);
  place = displayPlace(reading(GPU_MODELS.powercolor.maker, 4), cards, {[GPU_MODELS.powercolor.maker]: {DP: {4: 3}}});
  assert.equal(place.socket, powercolor.sockets[3]);
  assert.match(place.where, /^In the PowerColor card in the bottom slot \(PCIEX4\): the DisplayPort socket nearest the board$/);
  assert.deepEqual(place.socket.outward, [-1, 0, 0]);
  // A monitor asleep has dropped off its socket; its cable has not moved.
  assert.equal(displayPlace(reading(GPU_MODELS.powercolor.maker, 4, {connected: false}), cards, {[GPU_MODELS.powercolor.maker]: {DP: {4: 3}}}).socket, powercolor.sockets[3]);
  // The two ASUS cards carry the same ids: neither is named unless the reading says which of the two it is.
  const asus = GPU_MODELS.turbo.maker, [top, middle] = cards.filter(card => card.model === 'turbo');
  assert.deepEqual([top.slot, middle.slot], ['PCIEX16', 'PCIEX8']);
  place = displayPlace(reading(asus, 1), cards, {[asus]: {DP: {1: 0}}});
  assert.equal(place.card, null); assert.equal(place.socket, null); assert.match(place.where, /one of the 2 ASUS Turbo cards/);
  for (const more of [{nth: 1}, {nth: 1, alike: 1}, {nth: 3, alike: 2}, {nth: '1', alike: 2}, {nth: 'constructor', alike: 2}, {nth: 1.5, alike: 2}]) {
    assert.equal(displayPlace(reading(asus, 1, more), cards).card, null, JSON.stringify(more));
  }
  assert.equal(displayPlace(reading(asus, 1, {nth: 1, alike: 2}), cards, DISPLAY_PORTS, {}).card, null, 'no card is named without the table');
  assert.match(displayPlace(reading('1458', 1), cards).where, /not drawn/);
  // Every drawn socket stands on the rear panel's plane, inside its card's covers.
  for (const card of cards) {
    assert.ok(card.sockets.length >= 4);
    for (const socket of card.sockets) {assert.ok(Math.abs(socket.position[0] + 274.6) < .01); assert.ok(socket.position[2] > -60 && socket.position[2] < 30);}
  }
  // Only openings a cable has been seen in on a real card are mapped: every DisplayPort, port n the nth from
  // the glass. The fourth socket the PC lists on an ASUS card was never seen and has no entry.
  assert.deepEqual(DISPLAY_PORTS, {[asus]: {DP: {1: 0, 2: 1, 3: 2}}, [GPU_MODELS.powercolor.maker]: {DP: {1: 0, 2: 1, 3: 2, 4: 3}}});
  assert.deepEqual(DISPLAY_CARDS, {[asus]: {1: 'PCIEX16', 2: 'PCIEX8'}});
  const WHICH = ['nearest the glass', 'second from the glass', 'third from the glass', 'nearest the board'];
  for (const port of [1, 2, 3, 4]) {
    place = displayPlace(reading(GPU_MODELS.powercolor.maker, port), cards);
    assert.equal(place.card, powercolor); assert.equal(place.socket, powercolor.sockets[port - 1]);
    assert.equal(place.where, `In the PowerColor card in the bottom slot (PCIEX4): the DisplayPort socket ${WHICH[port - 1]}`);
  }
  assert.ok(powercolor.sockets.every(socket => socket.position[2] >= powercolor.sockets[3].position[2]), 'the fourth from the glass is the nearest to the board');
  for (const [nth, card, slot] of [[1, top, 'the top slot (PCIEX16)'], [2, middle, 'the middle slot (PCIEX8)']]) {
    assert.deepEqual(card.sockets.map(socket => socket.kind), ['DP', 'DP', 'DP', 'HDMI-A'], 'the HDMI opening is the one by the board');
    for (const port of [1, 2, 3]) {
      place = displayPlace(reading(asus, port, {nth, alike: 2}), cards);
      assert.equal(place.card, card); assert.equal(place.socket, card.sockets[port - 1]); assert.equal(place.socket.kind, 'DP');
      assert.equal(place.where, `In the ASUS Turbo card in ${slot}: the DisplayPort socket ${WHICH[port - 1]}`, 'the third is beside the HDMI opening, not the board');
    }
    place = displayPlace(reading(asus, 4, {nth, alike: 2}), cards);
    assert.equal(place.card, card); assert.equal(place.socket, null, 'the socket never seen is not guessed');
    assert.equal(place.where, `In the ASUS Turbo card in ${slot}; which of its DisplayPort sockets is not confirmed yet`);
  }
  for (let k = 1; k < 4; k++) assert.ok(top.sockets[k].position[2] < top.sockets[k - 1].position[2], 'drawn from the glass toward the board');
});

test("the stream's screen and display events reach the view", () => {
  class FakeSource {
    constructor() {this.listeners = new Map();}
    addEventListener(type, callback) {this.listeners.set(type, callback);}
    emit(type, value) {this.listeners.get(type)?.({data: JSON.stringify(value), lastEventId: ''});}
    close() {}
  }
  const sources = [], seen = [];
  const live = new LiveConnection({onLighting() {}, onMotion() {}, onLayout() {}, onLayoutError() {}, onOffline() {seen.push(['offline']);},
    onScreen: value => seen.push(['screen', value]), onDisplay: value => seen.push(['display', value]),
    createSource: () => {const source = new FakeSource(); sources.push(source); return source;}, now: () => 0, schedule: () => 1, cancel() {}});
  live.start();
  sources[0].emit('screen', {saver: true, scene: 'ember', lit: true});
  sources[0].emit('display', {displays: []});
  assert.deepEqual(seen, [['offline'], ['screen', {saver: true, scene: 'ember', lit: true}], ['display', {displays: []}]]);
  // A reader that does not ask for them ignores them.
  const plain = new LiveConnection({onLighting() {}, onMotion() {}, onLayout() {}, onLayoutError() {}, onOffline() {},
    createSource: () => {const source = new FakeSource(); sources.push(source); return source;}, now: () => 0, schedule: () => 1, cancel() {}});
  plain.start(); sources[1].emit('screen', {saver: false, scene: null, lit: null}); sources[1].emit('display', {displays: []});
  live.stop(); plain.stop();
});
