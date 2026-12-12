// The 3D page's own script (orchestratorgb/page/case-view.js) run whole, with no browser and no graphics
// card: on a made-up page that keeps what the script does to it, with a viewer and a stream
// that answer what a test says.
//
//   import { openPage } from './case_page.mjs';
//   const page = await openPage({desk: {parts: ['galleon-100-sd'], draws: ['keyboard']}});
//   page.scene, page.tabs(), page.el('nothing-drawn').hidden       what it built and shows
//   page.groups(), page.words()                                    what its groups of tabs are called, and its tabs' words
//   page.say('usb', {devices: []})                                 a stream event, as the viewer sends it
//   page.frame()                                                   one frame of its drawing loop
//   page.tap(800, 450); page.press('desk')                         a tap on the 3D view; a click on a tab
//   page.window.__case.places()                                    what the page tells a browser that drives it
//   page.close()                                                   the page goes away (its stream and timers stop)
//
// The script's own lines run, every one, with the modules it imports (the drawings are
// built for real, by three.js). What is made up is only what a browser would give it:
// the page's elements (read from orchestratorgb/page/case-view.html: the same ids, the same tabs,
// hidden where the page has them hidden), the renderer (it draws nothing), the camera's
// controls, the timers, the reads of the viewer (`topology` with the `desk` given, and
// the saved fans) and the stream. A handler of the stream that throws makes the script
// close its stream (case-live.js), which `page.say` reports as a failure. No timer of
// the page is a real one: the script's waits are the test's to end (`page.wait()`), and
// so is the stream's once-a-second watch (`page.tick(ms)`), so a page a test forgot to
// close keeps no process alive and does nothing behind the test's back.
//
// **Never hand an assertion a thing of the scene** (`page.scene`, a mesh, a group, a card
// with its `root`, a page): ask it for a name, a number, a yes or no. A failing
// assertion prints what it was handed, whole, and a thing of the scene leads through its
// parent to the whole scene, every corner of every drawing. A failing
// `assert.equal(scene.getObjectByName(name), undefined)` takes its test's process past
// 3 GB in three seconds; run again and again with nothing capping it, it takes the PC's
// memory, and the kernel kills everything the app has started. (A short way to print a
// three.js object does not help: the failure is printed without it.)
import { readFileSync } from 'node:fs';

const assets = new URL('../orchestratorgb/page/', import.meta.url);
const THREE = await import(new URL('vendor/three/three.module.min.js', assets));
const HTML = readFileSync(new URL('case-view.html', assets), 'utf8');
const SOURCE = readFileSync(new URL('case-view.js', assets), 'utf8');
let opened = 0;         // pages opened: each has a viewer's address of its own, so its stream is its own
const AsyncFunction = (async () => {}).constructor;

class Classes {
  constructor() {this.names = new Set();}
  add(...names) {names.forEach(name => this.names.add(name));}
  remove(...names) {names.forEach(name => this.names.delete(name));}
  toggle(name, on = !this.names.has(name)) {on ? this.names.add(name) : this.names.delete(name); return on;}
  contains(name) {return this.names.has(name);}
}
// A drawing context that takes every call and keeps nothing: the script prints on canvases, and no test reads the print.
const context = () => new Proxy({}, {get: (kept, name) => name === 'measureText' ? text => ({width: 9 * String(text).length}) : name in kept ? kept[name] : () => {},
  set: (kept, name, value) => {kept[name] = value; return true;}});

class Element {
  constructor(tag = 'div', {id = '', hidden = false, text = ''} = {}) {
    Object.assign(this, {tagName: tag.toUpperCase(), id, hidden, text, innerHTML: '', dataset: {}, style: {setProperty(name, value) {this[name] = value;}}, attributes: {}, children: [], listeners: {},
      classList: new Classes(), found: new Map(), removed: false, width: 300, height: 150, clientWidth: 0, clientHeight: 0, offsetWidth: 64, tabIndex: -1, rect: null, parentElement: null});
  }
  // Its words; setting them takes what was put into it away, as on a page.
  get textContent() {return this.text;}
  set textContent(words) {this.text = String(words); this.children = [];}
  setAttribute(name, value) {this.attributes[name] = String(value);}
  getAttribute(name) {return this.attributes[name] ?? null;}
  addEventListener(type, listener) {(this.listeners[type] ??= []).push(listener);}
  fire(type, event = {}) {for (const listener of this.listeners[type] ?? []) listener({currentTarget: this, target: this, preventDefault() {}, ...event});}
  append(...nodes) {for (const node of nodes) {this.children.push(node); if (node instanceof Element) node.parentElement = this;}}
  prepend(...nodes) {this.children.unshift(...nodes);}
  replaceChildren(...nodes) {this.children = [...nodes];}
  remove() {this.removed = true;}
  // A child for each thing asked of it (a row's name, its swatch): the same one every time.
  querySelector(selector) {if (!this.found.has(selector)) this.found.set(selector, new Element('span')); return this.found.get(selector);}
  querySelectorAll() {return [];}
  closest() {return null;}
  getBoundingClientRect() {return this.rect ?? {left: 0, top: 0, right: 0, bottom: 0, width: 0, height: 0};}
  getContext(kind) {return kind === '2d' ? (this.context ??= context()) : null;}
}

// The page as orchestratorgb/page/case-view.html has it: every element with an id (hidden where it is
// hidden there) and the tabs in their groups, each with its view, its label and whether it is pressed.
function pageOf({width, height}) {
  const byId = new Map();
  for (const [, tag, attributes] of HTML.matchAll(/<([a-z0-9]+)((?:\s+[a-z-]+(?:="[^"]*")?)*)\s*\/?>/g)) {
    const id = attributes.match(/\sid="([^"]+)"/)?.[1];
    if (id) byId.set(id, new Element(tag, {id, hidden: /\shidden(\s|$|=)/.test(attributes)}));
  }
  byId.get('hint').textContent = HTML.match(/<p id="hint">([^<]*)<\/p>/)[1];
  Object.assign(byId.get('stage'), {clientWidth: width, clientHeight: height});
  byId.get('bar').rect = {left: 0, top: 0, right: width, bottom: 54, width, height: 54};
  byId.get('dock').rect = {left: 0, top: height - 54, right: width, bottom: height, width, height: 54};
  const groups = [];
  for (const [, label, inside] of HTML.match(/<nav id="views"[^>]*>([\s\S]*?)<\/nav>/)[1].matchAll(/<div class="panel" role="group" aria-label="([^"]+)">(.*?)<\/div>/g)) {
    const group = new Element('div');
    group.setAttribute('aria-label', label);
    group.tabs = [...inside.matchAll(/<button type="button" data-view="([^"]+)" aria-pressed="(true|false)">([^<]+)<\/button>/g)].map(([, view, pressed, text]) => {
      const tab = new Element('button', {text});
      tab.dataset.view = view; tab.setAttribute('aria-pressed', pressed); tab.parentElement = group;
      return tab;
    });
    group.querySelector = selector => selector === '[data-view]' ? group.tabs.find(tab => !tab.removed) ?? null : null;
    groups.push(group);
  }
  const tabs = () => groups.filter(group => !group.removed).flatMap(group => group.tabs.filter(tab => !tab.removed));
  const document = {
    hidden: false, title: HTML.match(/<title>(.*?)<\/title>/)[1], documentElement: new Element('html'), listeners: {},
    getElementById: id => byId.get(id) ?? null,
    createElement: tag => new Element(tag),
    addEventListener(type, listener) {(this.listeners[type] ??= []).push(listener);},
    querySelectorAll(selector) {
      if (selector === '[data-view]') return tabs();
      if (selector === '#views [role=group]') return groups.filter(group => !group.removed);
      return [];
    },
    querySelector(selector) {
      if (selector === '[data-view][aria-pressed="true"]') return tabs().find(tab => tab.getAttribute('aria-pressed') === 'true') ?? null;
      const view = selector.match(/^\[data-view="([^"]+)"\]$/)?.[1];
      return view ? tabs().find(tab => tab.dataset.view === view) ?? null : null;
    },
  };
  return {document, byId, groups, tabs};
}

// The renderer: every call the script and its modules make of one, drawing nothing.
class Renderer {
  constructor() {
    Object.assign(this, {domElement: new Element('canvas'), shadowMap: {enabled: false, type: null, autoUpdate: true, needsUpdate: false},
      extensions: {has: () => true}, capabilities: {maxSamples: 4, getMaxAnisotropy: () => 8}, autoClear: true, drawn: 0, loop: null, target: null});
  }
  setPixelRatio() {} setSize() {} clear() {} setClearColor() {} compile() {}
  getClearColor(colour) {return colour;}
  getClearAlpha() {return 1;}
  setRenderTarget(target) {this.target = target;}
  getRenderTarget() {return this.target;}
  render() {this.drawn++;}
  compileAsync() {return Promise.resolve();}
  setAnimationLoop(loop) {this.loop = loop;}
}
class Reflections {
  fromScene() {return {texture: new THREE.Texture()};}
  dispose() {}
}
// The camera's controls: they turn the camera to their target, as the real ones do, and take no pointer.
class Controls {
  constructor(camera) {Object.assign(this, {object: camera, target: new THREE.Vector3(), touches: {}, listeners: {}});}
  listenToKeyEvents() {}
  addEventListener(type, listener) {(this.listeners[type] ??= []).push(listener);}
  update() {this.object.lookAt(this.target); this.object.updateMatrixWorld();}
}
// The stream: what the script listens to, and whether it gave the stream up.
class Stream {
  static opened = [];
  constructor(url) {Object.assign(this, {url, listeners: {}, closed: false, onerror: null}); Stream.opened.push(this);}
  addEventListener(type, listener) {(this.listeners[type] ??= []).push(listener);}
  close() {this.closed = true;}
}

// The names the script imports, with what each is here: its modules as they are, three.js
// with the renderer above in the place of the one that needs a graphics card.
async function imports() {
  const given = {};
  for (const [, names, from] of SOURCE.matchAll(/^import (\{[^}]*\}|\* as \w+) from '([^']+)';$/gm)) {
    const module = from === 'three' ? {...THREE, WebGLRenderer: Renderer, PMREMGenerator: Reflections}
      : from === './three/OrbitControls.js' ? {OrbitControls: Controls} : await import(new URL(from, assets));
    if (names.startsWith('*')) given[names.slice(5)] = module;
    else for (const name of names.slice(1, -1).split(',').map(word => word.trim()).filter(Boolean)) {
      const [theirs, ours = theirs] = name.split(/\s+as\s+/);
      if (!(theirs in module)) throw new Error(`${from} has no ${theirs}`);
      given[ours] = module[theirs];
    }
  }
  return given;
}
const IMPORTED = await imports();
const BODY = SOURCE.replace(/^import [^\n]*;$/gm, '').replaceAll('import.meta.url', 'PAGE_URL');

// The twelve fans' stage as the viewer's topology read lists it, and a saved fan map
// that stands each where the page's own mounts are (orchestratorgb/page/case-fans.js).
const {CASE_MOUNTS, caseToLayout} = await import(new URL('case-fans.js', assets));
export const FANS = Object.entries(CASE_MOUNTS).map(([id, mount]) => {
  const model = mount.kind ? 'LX' : 'QX';         // the mounts name the LX kinds; the others are QX140s
  return {id, channel: Number(id.slice(4)), name: mount.location, model, led_count: model === 'QX' ? 34 : 18};
});
export const SAVED_FANS = {version: 2, fans: Object.fromEntries(Object.entries(CASE_MOUNTS).map(([id, mount]) =>
  [id, {position: caseToLayout(mount.position), rotation: [0, 0, 0], airflow: 1}]))};

/**
 * Open the page: run the script to its end on a page of `size`, with a viewer that
 * answers `desk` in its topology read (leave it out for a viewer that says none) and
 * `layout` for the saved fans. Returns the page, as the top of this file says.
 * `answers` may be a function (asking number, from 0) => {topology, layout} for a viewer
 * whose answers change; an Error as either is a read that fails.
 */
export async function openPage({desk, layout = SAVED_FANS, size = {width: 1600, height: 900}, answers = null} = {}) {
  const {document, byId, groups, tabs} = pageOf(size);
  const later = [], asked = [], windowListeners = {}, keyListeners = {}, thrown = [];
  // The page's window: what the script listens for on it, and what it leaves on it for a browser that drives it (window.__case).
  const window = {addEventListener: (type, listener) => {(windowListeners[type] ??= []).push(listener);}};
  const origin = `http://viewer-${++opened}.test`, PAGE_URL = `${origin}/assets/case-view.js`;
  let renderer = null, scene = null, asking = -1;
  // What a handler of the stream throws is kept before the script swallows it (case-live.js closes the stream on it).
  // The stream's watch (once a second: silent for five, and it is opened anew) is no real timer: page.tick() runs it,
  // on the page's own clock moved on by what the test says.
  let watch = null, ahead = 0;
  const LiveConnection = class extends IMPORTED.LiveConnection {
    constructor(options) {
      for (const [name, handler] of Object.entries(options)) if (/^on[A-Z]/.test(name) && typeof handler === 'function')
        options[name] = (...args) => {try {return handler(...args);} catch (error) {thrown.push(`${name}: ${error?.stack ?? error}`); throw error;}};
      super({...options, now: () => performance.now() + ahead, schedule: callback => {watch = callback; return 1;}, cancel: () => {watch = null;}});
    }
  };
  // What the script hands three.js is kept: the renderer it made, and the scene it draws.
  const T = {...IMPORTED.T, WebGLRenderer: class extends Renderer {constructor(...args) {super(...args); renderer = this; this.domElement.rect = {left: 0, top: 0, right: size.width, bottom: size.height, ...size};}},
    Scene: class extends THREE.Scene {constructor() {super(); scene ??= this;}}};
  const fetch = async (url, options = {}) => {
    const path = new URL(url).pathname;
    if (path === '/api/topology') asking++;
    asked.push([options.method ?? 'GET', path]);
    const now = answers ? answers(asking) : {topology: {fans: structuredClone(FANS), ...(desk ? {desk} : {})}, layout};
    const answer = path === '/api/topology' ? now.topology : path === '/api/layout' ? now.layout : new Error('no such read');
    if (answer instanceof Error) return {ok: false, json: async () => ({})};
    return {ok: true, json: async () => structuredClone(answer)};
  };
  globalThis.EventSource = Stream;        // case-live.js opens the stream by this name
  const streams = () => Stream.opened.filter(stream => stream.url.startsWith(origin + '/'));
  const given = {...IMPORTED, T, LiveConnection, document, PAGE_URL, fetch, location: {search: '', href: `${origin}/case`}, devicePixelRatio: 1,
    matchMedia: () => ({matches: true, addEventListener() {}}),
    requestAnimationFrame: callback => setImmediate(() => callback(performance.now())),
    // a short wait is over at once; a long one (the three seconds before asking again, the loader's leave) waits for page.later()
    setTimeout: (callback, ms = 0) => {ms <= 100 ? setImmediate(callback) : later.push(callback);},
    ResizeObserver: class {constructor(resized) {this.resized = resized;} observe(node) {node.resized = this.resized;}},
    IntersectionObserver: class {constructor(seen) {this.seen = seen;} observe() {this.seen([{isIntersecting: true}]);}},
    Image: class {set src(url) {setImmediate(() => this.onload?.());}},
    addEventListener: (type, listener) => {(keyListeners[type] ??= []).push(listener);},
    window};
  const running = new AsyncFunction(...Object.keys(given), BODY)(...Object.values(given));
  const page = {
    document, window, renderer: () => renderer, later, asked,
    get scene() {return scene;},
    get stream() {return streams().at(-1) ?? null;},
    get streams() {return streams().length;},
    thrown,
    el: id => byId.get(id),
    tabs: () => tabs().map(tab => tab.dataset.view),
    // What each group of tabs left is called (its aria-label), and each tab's word.
    groups: () => groups.filter(group => !group.removed).map(group => group.getAttribute('aria-label')),
    words: () => tabs().map(tab => tab.textContent),
    pressed: () => tabs().filter(tab => tab.getAttribute('aria-pressed') === 'true').map(tab => tab.dataset.view),
    failed: () => document.documentElement.classList.contains('failed') ? byId.get('error').textContent : null,
    // The names of what the scene holds at its top: each drawing's own root.
    stands: () => scene.children.map(child => child.name).filter(Boolean),
    // A stream event as the viewer sends it. Throws when the script's handler threw: it then closes its stream.
    say(type, value, id = '') {
      const stream = page.stream;
      for (const listener of stream.listeners[type] ?? []) listener({data: typeof value === 'string' ? value : JSON.stringify(value), lastEventId: id});
      if (stream.closed || thrown.length) throw new Error(`the page's handler of the event ${type} threw, and the script gave its stream up: ${thrown.join(' | ') || '(nothing kept)'}`);
    },
    // The stream's clock moved on by `ms`, and its watch run once: past five seconds with no event, the script opens the stream anew.
    tick(ms = 1000) {ahead += ms; watch?.();},
    // One frame of the drawing loop, a frame's time after the last.
    frame() {page.clock = (page.clock ?? performance.now()) + 20; renderer.loop(page.clock);},
    // A tap on the 3D view at a point of the page.
    tap(x, y) {
      renderer.domElement.fire('pointerdown', {button: 0, clientX: x, clientY: y, pointerId: 1});
      renderer.domElement.fire('pointerup', {button: 0, clientX: x, clientY: y, pointerId: 1});
    },
    // A click on a tab, or on any element by its id.
    press(view) {tabs().find(tab => tab.dataset.view === view).fire('click');},
    click(id) {byId.get(id).fire('click');},
    key(name) {for (const listener of keyListeners.keydown ?? []) listener({key: name});},
    // The waits the script left for later (asking the viewer again, the bake three seconds on), over now.
    async wait() {for (const callback of later.splice(0)) callback(); await new Promise(resolve => setImmediate(resolve)); await new Promise(resolve => setImmediate(resolve));},
    // The page goes away: its stream and its drawing loop stop, as when a tab is closed. What it
    // opened is let go, so that a test file's many pages are not all kept until its end.
    close() {
      for (const listener of windowListeners.pagehide ?? []) listener();
      watch = null; later.length = 0;
      for (const stream of streams()) stream.listeners = {};
      Stream.opened = Stream.opened.filter(stream => !stream.url.startsWith(origin + '/'));
    },
    // Whether the script has run to its end (false while it waits for the viewer), and the error it ended with.
    done: false, error: null,
  };
  page.running = running.then(() => {page.done = true;}, error => {page.done = true; page.error = error;});
  return page;
}

// The script run to its end; throws what it threw.
export async function ranPage(options) {
  const page = await openPage(options);
  await page.running;
  if (page.error) {page.close(); throw page.error;}
  return page;
}

// The lights of a PC's parts as the viewer's `lighting-layout` event describes them
// (orchestratorgb/map/lighting_layout.py), and a frame of them all lit, as `lighting` carries one.
const KEYMAP = JSON.parse(readFileSync(new URL('../orchestratorgb/devices/galleon-keymap.json', import.meta.url), 'utf8'));
const LIGHTS = {
  'twelve-fans': FANS.map(fan => ({id: fan.id, kind: 'fan', name: fan.name, led_count: fan.led_count, channel: fan.channel, model: fan.model,
    zones: (fan.model === 'QX' ? [['front outer ring', 12], ['back outer ring', 12], ['front inner ring', 6], ['back inner ring', 4]] : [['outer ring', 12], ['inner ring', 6]])
      .reduce((zones, [name, count]) => [...zones, {name, start: zones.reduce((sum, zone) => sum + zone.count, 0), count}], [])})),
  'galleon-100-sd': [{id: 'keyboard', kind: 'keyboard', name: 'GALLEON 100 SD keyboard', led_count: 146,
    keys: Array.from({length: 146}, (_, slot) => KEYMAP[slot] === 'none' ? null : KEYMAP[slot]), bar: [139, 140, 141, 142, 143, 144, 145]}],
  'galleon-100-sd-deck': [{id: 'deck-keys', kind: 'keypad', name: 'Stream Deck keys', led_count: 12, grid: {columns: 3, rows: 4, order: 'row-major'}},
    {id: 'deck-rings', kind: 'dial-rings', name: 'Stream Deck dial rings', led_count: 8,
      led_names: ['left', 'right'].flatMap(dial => ['top', 'left', 'bottom', 'right'].map(side => `${dial} dial ${side}`))},
    {id: 'deck-lcd', kind: 'lcd', name: 'Stream Deck LCD background', led_count: 1}],
  'nightsword-rgb': [{id: 'mouse', kind: 'mouse', name: 'NIGHTSWORD RGB mouse', led_count: 4, led_names: ['front', 'wheel', 'logo', 'back']}],
  'it8297-strip': [{id: 'case-strip', kind: 'strip', name: 'FRAME 5000D front ARGB strip', led_count: 64,
    zones: [{name: 'strip', start: 0, count: 13}, {name: 'downstream', start: 13, count: 51, mapped: false}]}],
  'trident-z-rgb-ddr4': [{id: 'ram-0', kind: 'ram', name: 'Trident Z RGB in DDR4_A2', led_count: 5, slot: 'DDR4_A2', model: 'Trident Z RGB'},
    {id: 'ram-1', kind: 'ram', name: 'Trident Z RGB in DDR4_B2', led_count: 5, slot: 'DDR4_B2', model: 'Trident Z RGB'}],
  'st100-rgb': [{id: 'headset-stand', kind: 'headset-stand', name: 'ST100 RGB headset stand', led_count: 9}],
  'mm700-rgb': [{id: 'mousepad', kind: 'mousepad', name: 'MM700 RGB mousepad', led_count: 3}],
  'x570-aorus-xtreme': [{id: 'board', kind: 'board', name: 'X570 AORUS XTREME board lights', led_count: 3}],
};
export function lightingOf(parts, revision = '0badf00d') {
  let first = 0;
  const devices = Object.entries(LIGHTS).filter(([part]) => parts.includes(part)).flatMap(([, lights]) => lights)
    .map(light => {const device = {...light, first_led: first}; first += light.led_count; return device;});
  const layout = {format: 'rgb8-lights-v1', revision, led_total: first, devices};
  const mask = Math.ceil(devices.length / 8), bytes = new Uint8Array(5 + mask + 3 * first);
  bytes[0] = 1; for (let i = 0; i < 4; i++) bytes[1 + i] = parseInt(revision.slice(2 * i, 2 * i + 2), 16);
  devices.forEach((_, i) => {bytes[5 + (i >> 3)] |= 1 << (i & 7);});
  for (let led = 0; led < first; led++) bytes.set([40 + led % 200, 255 - led % 200, (led * 7) % 256], 5 + mask + 3 * led);
  return {layout, frame: Buffer.from(bytes).toString('base64')};
}
