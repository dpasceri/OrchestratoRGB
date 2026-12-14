// The drawn monitor's glass (case-screen.js): it shows only what the stream's `screen`
// reading says (black asleep or not known, a plain glow lit, the theme while the screen
// saver plays), and its picture is small, drawn 30 times a second at most and only while
// something moves. Headless, with the bundled three.js; no browser, network or hardware.
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, existsSync } from 'node:fs';

const assets = new URL('../orchestratorgb/page/', import.meta.url);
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
  assert.equal(screenShows({saver: true, scene: 'aurora', lit: true}, NAMES), 'glow',
    'the viewer names only a scene the screen saver plays: one with no copy here glows, never another theme\'s picture');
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

test('the copies of a PC\'s own themes: none in the file of the repository, the viewer writes the list', async () => {
  const {OWN_SCREENS} = await import(new URL('case-screens.js', assets));
  assert.deepEqual(OWN_SCREENS, []);
});

// console.warn's words while `run` runs.
function warnings(run) {
  const said = [], keep = console.warn;
  console.warn = (...words) => said.push(words.join(' '));
  try {run();} finally {console.warn = keep;}
  return said;
}

test('a copy a theme of a PC\'s own brings is taken when it arrives, and its theme shows it from then', () => {
  const renderer = fakeRenderer(), screen = createScreen(T, renderer, NAMES.map(scene));
  screen.set({saver: true, scene: 'amber', lit: true});
  assert.equal(screen.state.wanted, 'glow', 'its theme glows while its copy is not here');
  let now = 0;
  for (; now < 3000; now += 1000 / 60) screen.update(now);
  assert.equal(screen.state.showing, 'glow');
  assert.equal(screen.add(scene('amber')), true);
  assert.deepEqual(screen.names, [...NAMES, 'amber']);
  assert.equal(screen.state.wanted, 'amber', 'what the glass should show is worked out again from the last reading');
  renderer.log.length = 0;
  for (const end = now + 3000; now < end; now += 1000 / 60) screen.update(now);
  assert.equal(screen.state.showing, 'amber'); assert.equal(screen.playing, true);
  const first = renderer.log.findIndex(entry => entry.name === 'amber');
  assert.ok(first > 0 && renderer.log[first].fade < .1, 'it comes up from black, as a theme change does');
  assert.equal(renderer.log.at(-1).name, 'amber'); assert.equal(renderer.log.at(-1).fade, 1);
  // A copy of its own data: what uniforms() gives is handed to its picture.
  assert.equal(screen.add({...scene('umber'), uniforms: () => ({uTint: {value: 2}})}), true);
  assert.equal(screen.materials.get('umber').uniforms.uTint.value, 2);
  assert.equal(screen.materials.get('umber').uniforms.uAspect.value, 5120 / 2160);
});

test('what is not a copy is refused, and the glass is as it was', () => {
  const renderer = fakeRenderer(), screen = createScreen(T, renderer, NAMES.map(scene));
  const glsl = scene('x').glsl;
  for (const wrong of [null, undefined, 'amber', {glsl}, {name: 'glow', glsl}, {name: 'off', glsl}, {name: 'ember', glsl},
    {name: 'Amber', glsl}, {name: 'a', glsl}, {name: 'abcdefghijklm', glsl}, {name: 'am-ber', glsl}, {name: 'amber'},
    {name: 'amber', glsl: 5}, {name: 'amber', glsl, uniforms: 3}]) {
    assert.equal(screen.add(wrong), false, JSON.stringify(wrong) ?? String(wrong));
  }
  const said = warnings(() => assert.equal(screen.add({name: 'amber', glsl, uniforms() {throw new Error('a broken copy');}}), false));
  assert.ok(said.length === 1 && said[0].includes('amber') && said[0].includes('a broken copy'), said.join('\n'));
  assert.deepEqual(screen.names, NAMES);
  assert.deepEqual([...screen.materials.keys()], ['glow', ...NAMES]);
});

test('a copy whose GLSL does not compile on the device is left out and said; where nothing can be tried it is taken', () => {
  const tried = [];
  const context = {FRAGMENT_SHADER: 35632, COMPILE_STATUS: 35713, lost: false, isContextLost() {return this.lost;},
    createShader: () => ({}), shaderSource(shader, source) {shader.source = source; tried.push(source);}, compileShader() {},
    getShaderParameter: shader => !shader.source.includes('broken'), getShaderInfoLog: () => 'ERROR: 0:12: \'broken\' : undeclared identifier\n',
    deleteShader() {}};
  const renderer = {...fakeRenderer(), getContext: () => context}, screen = createScreen(T, renderer, NAMES.map(scene));
  const broken = {name: 'amber', glsl: 'vec3 scene(vec2 uv) { return broken; }'};
  const said = warnings(() => assert.equal(screen.add(broken), false));
  assert.ok(said.length === 1 && said[0].includes('amber') && said[0].includes('undeclared identifier'), said.join('\n'));
  assert.equal(tried.length, 1);
  assert.ok(tried[0].startsWith('#version 300 es\n') && tried[0].endsWith(sceneShader(broken.glsl)), 'the whole shader the glass would draw with');
  assert.equal(screen.add(scene('umber')), true);
  assert.deepEqual(screen.names, [...NAMES, 'umber']);
  context.lost = true;                // a lost context says nothing true: the copy is taken, and drawn once the page has it back
  assert.equal(screen.add(scene('sienna')), true);
  assert.equal(tried.length, 2);
});
