// Lossless RGB frames for every light (rgb8-lights-v1), sized and sliced by the
// self-describing layout that travels with them; the contract is this
// project's docs/VIEWER_API.md. Nothing here assumes how many lights or LEDs
// exist, their order or a frame size. Geometry and camera motion never travel
// over this feed.

// A layout this reader can slice frames with: every light has an id and a
// whole LED count, the lights follow each other without gaps, and the total
// is their sum. Anything else is ignored until a usable layout arrives.
export function validLightingLayout(layout) {
  if (!layout || typeof layout.revision !== 'string' || !/^[0-9a-f]{8}$/.test(layout.revision) || !Array.isArray(layout.devices)) return false;
  let next = 0;
  const ids = new Set();
  for (const device of layout.devices) {
    if (!device || typeof device.id !== 'string' || ids.has(device.id) || !Number.isInteger(device.led_count) || device.led_count < 0) return false;
    if (device.first_led !== undefined && device.first_led !== next) return false;
    ids.add(device.id); next += device.led_count;
  }
  return layout.led_total === next;
}

// A frame packed for another layout revision returns null: its layout is on the way.
export function decodeLighting(encoded, layout) {
  const binary = atob(encoded), devices = layout.devices, maskBytes = Math.ceil(devices.length / 8);
  if (binary.charCodeAt(0) !== 1) throw new Error('Unknown lighting frame version');
  const revision = Array.from(binary.slice(1, 5), c => c.charCodeAt(0).toString(16).padStart(2, '0')).join('');
  if (revision !== layout.revision) return null;
  if (binary.length !== 5 + maskBytes + 3 * layout.led_total) throw new Error('Lighting frame does not match its layout');
  let offset = 5 + maskBytes;
  const lights = new Map();
  for (let i = 0; i < devices.length; i++) {
    const device = devices[i], colors = [];
    for (let k = 0; k < device.led_count; k++, offset += 3) colors.push([binary.charCodeAt(offset), binary.charCodeAt(offset + 1), binary.charCodeAt(offset + 2)]);
    const live = Boolean(binary.charCodeAt(5 + (i >> 3)) & (1 << (i & 7)));
    lights.set(device.id, {...device, status: live ? 'ok' : 'unavailable', colors: live ? colors : null});
  }
  return lights;
}

// Pushed frames carry the engine's own time (`lighting-clock`). Each is shown a
// fixed `delay` after the engine made it, on this device's clock, so frames keep
// the engine's even spacing however the network bunches them. The delay is the
// spread of recent arrivals (95th percentile above the quickest) plus a
// millisecond: about 1 ms on the PC, a phone's Wi-Fi jitter through Home
// Assistant. Colours are never mixed or held back beyond that: the newest due
// frame is shown as sent.
export class FramePlayout {
  constructor({window = 8000, maxDelay = 150} = {}) {
    Object.assign(this, {window, maxDelay}); this.samples = []; this.queue = []; this.delay = 0;
  }
  push(frame, engineMs, arrival) {
    const offset = arrival - engineMs;
    this.samples.push([arrival, offset]);
    while (this.samples.length > 1 && this.samples[0][0] < arrival - this.window) this.samples.shift();
    const offsets = this.samples.map(s => s[1]).sort((a, b) => a - b), base = offsets[0];
    this.delay = Math.min(this.maxDelay, offsets[Math.floor(.95 * (offsets.length - 1))] - base + 1);
    this.queue.push([engineMs + base + this.delay, frame]);
    if (this.queue.length > 32) this.queue.shift();
  }
  // The newest frame due by `now`, or null when none is.
  take(now) {
    let frame = null;
    while (this.queue.length && this.queue[0][0] <= now) frame = this.queue.shift()[1];
    return frame;
  }
  clear() {this.queue = [];}
}

// The deck's own pictures, as the stream's `deck` and `deck-screen` events carry
// them: small JPEG stills of what the app drew for the Stream Deck's twelve keys
// and its screen (the engine's deck_view.py). Nothing in them is read back from
// the deck, and nothing says what was pressed. A reading is null when the event
// is not that shape: it is then ignored.
const DECK_KEYS = 12, STILL = /^[A-Za-z0-9+/]+={0,2}$/, STILL_MAX = 65536, SCREEN_MAX = 262144;
const still = (value, max) => typeof value === 'string' && value.length > 0 && value.length <= max && STILL.test(value) ? value : null;
// What a press calls a key, as the app names it with its pictures (its kind and a
// word: `theme:ember`, `themes:open`, `warp:red`); the page sends that name back and never works one out.
const PRESS_NAME = /^(theme|themes|warp):[a-z]{2,12}$/, DIAL_SETS = new Set(['brightness', 'blades', 'fans']);
const pressName = value => typeof value === 'string' && PRESS_NAME.test(value) ? value : null;
// The dials a press may turn, as the app lists them, with what each sets now in words.
function dialReadings(value) {
  const out = {};
  if (!value || typeof value !== 'object' || Array.isArray(value)) return out;
  for (const dial of ['left', 'right']) {
    const entry = value[dial];
    if (entry && typeof entry === 'object' && DIAL_SETS.has(entry.sets) && typeof entry.value === 'string' && entry.value.length > 0 && entry.value.length <= 40)
      out[dial] = {sets: entry.sets, value: entry.value};
  }
  return out;
}
// {present, level, keys: twelve base64 stills or null, names: what a press calls each
// key or null, dials: the dials a press may turn} (a malformed still or name is none).
export function deckReading(value) {
  if (!value || typeof value !== 'object') return null;
  if (value.present === false) return {present: false, level: null, keys: Array(DECK_KEYS).fill(null), names: Array(DECK_KEYS).fill(null), dials: {}};
  if (value.present !== true || !Array.isArray(value.keys) || value.keys.length !== DECK_KEYS) return null;
  const names = Array.isArray(value.names) && value.names.length === DECK_KEYS ? Array.from(value.names, pressName) : Array(DECK_KEYS).fill(null);
  return {present: true, level: Number.isFinite(value.level) ? Math.min(1, Math.max(0, value.level)) : 1,
    keys: Array.from(value.keys, key => still(key, STILL_MAX)), names, dials: dialReadings(value.dials)};
}
// {jpeg: a base64 still, or null when there is no picture of the screen}.
export function deckScreenReading(value) {
  if (!value || typeof value !== 'object') return null;
  if (value.jpeg === null) return {jpeg: null};
  const jpeg = still(value.jpeg, SCREEN_MAX);
  return jpeg ? {jpeg} : null;
}

// That PC's entry in a `machine-lighting` or `machine-screen` frame ({machines:
// [{machine, ...}]}), or null: no entry for it, or no machine yet.
export function machineEntry(value, machine) {
  return Array.isArray(value?.machines) && machine !== null && machine !== undefined
    ? value.machines.find(entry => entry?.machine === machine) ?? null : null;
}
// A slave's colours on its drawn fans, from the stream's `machine-lighting`
// frames: {machines: [{machine, key, rgb}]}, `rgb` base64 of three bytes a light.
// The frame for `machine` (that PC's number in the `machines` event) as {key, rgb:
// a Uint8Array}, or null: no entry for it, no machine yet, or bytes that do not read.
export function machineFrame(value, machine) {
  const one = machineEntry(value, machine);
  if (!one || typeof one.rgb !== 'string') return one ? {key: one.key ?? null, rgb: null} : null;
  try {return {key: one.key ?? null, rgb: Uint8Array.from(atob(one.rgb), letter => letter.charCodeAt(0))};} catch (_) {return {key: one.key ?? null, rgb: null};}
}
// The last frame is kept and painted again whenever that PC's `machines` entry
// comes: a frame that arrives before it has no machine to go to, and the viewer
// sends a frame again only when it changes, so during a picture that stands still
// (a Time Warp colour hold) a page that opened in between would show the slave
// dark until the picture changed. light(key, rgb) paints the fans (null, null:
// dark).
export class MachineLighting {
  constructor(light) {this.light = light; this.frame = null; this.machine = null;}
  // A `machine-lighting` event.
  lighting(value) {this.frame = value; this.paint();}
  // That PC's number from the `machines` event, or null when there is none; its fans
  // were just built (or not), so they are painted from the kept frame.
  machineIs(machine) {this.machine = machine ?? null; this.paint();}
  paint() {
    const frame = machineFrame(this.frame, this.machine);
    this.light(frame?.key ?? null, frame?.rgb ?? null);
  }
}
// What a slave's cooler screen shows, from the stream's `machine-screen`
// frames ({machines: [{machine, theme, key, frame, level}]}), kept and shown again
// whenever that PC's `machines` entry comes, as its colours are: the viewer sends a
// frame again only when it changes, so a page opened while that screen's frame
// stood still (a theme whose picture is one still) would show the screen dark until it
// changed. show(entry) puts that PC's entry on the screen (null: dark).
export class MachineScreen {
  constructor(show) {this.show = show; this.frame = null; this.machine = null;}
  // A `machine-screen` event, or null when the stream is lost.
  screen(value) {this.frame = value; this.paint();}
  // That PC's number from the `machines` event, or null when there is none.
  machineIs(machine) {this.machine = machine ?? null; this.paint();}
  paint() {this.show(machineEntry(this.frame, this.machine));}
}

// The deck's pictures on the drawn deck. Only a still that changed is decoded
// (never more than the twelve keys and the screen's one); the picture it
// replaces stays until it is ready, and a key whose still is null shows its
// colour again. They show only while the deck is there (`present`) and its
// light is live (setLive): offline, a stale stream or a missing deck show no
// pictures and a dark screen, and a reconnect's replay of the same stills shows
// them again without decoding. decode(url) resolves to an image the page can
// draw (it is handed a `data:` URL); drawKey(key, image, level) and
// drawScreen(image) paint the page's canvases; show({shown, strip}) is told
// which keys have a picture and whether the screen has one, when that changes.
export class DeckPictures {
  constructor({decode, drawKey = () => {}, drawScreen = () => {}, show = () => {}}) {
    Object.assign(this, {decode, drawKey, drawScreen, show});
    this.keys = Array.from({length: DECK_KEYS}, () => ({still: null, image: null}));
    this.screen = {still: null, image: null};
    this.names = Array(DECK_KEYS).fill(null); this.dials = {};
    this.present = false; this.live = false; this.level = 1; this.last = null;
  }
  // What a tap on drawn key `key` presses: the app's name for what it shows there,
  // or null (it cannot be pressed from here, or the deck is not shown).
  pressName(key) {return this.live && this.present && Number.isInteger(key) ? this.names[key] ?? null : null;}
  // What dial `dial` sets now ({sets, value}) when a press may turn it, else null.
  dialInfo(dial) {return this.live && this.present && Object.prototype.hasOwnProperty.call(this.dials, dial) ? this.dials[dial] : null;}
  // A still into its slot: decoded unless it is the one there; null empties it.
  load(slot, value, done) {
    if (value === slot.still) return false;
    slot.still = value;
    if (value === null) {slot.image = null; return true;}
    let decoding;
    try {decoding = Promise.resolve(this.decode('data:image/jpeg;base64,' + value));} catch (_) {decoding = Promise.reject();}
    decoding.then(image => {if (slot.still === value) {slot.image = image; done(image); this.update();}},
      () => {if (slot.still === value) {slot.image = null; this.update();}});
    return false;
  }
  onDeck(value) {
    const reading = deckReading(value);
    if (!reading) return;
    this.present = reading.present; this.names = reading.names; this.dials = reading.dials;
    const level = reading.level ?? this.level, relevel = level !== this.level;
    this.level = level;
    reading.keys.forEach((value, key) => {
      const slot = this.keys[key], same = value === slot.still;
      this.load(slot, value, image => this.drawKey(key, image, this.level));
      if (same && relevel && slot.image) this.drawKey(key, slot.image, level);
    });
    this.update();
  }
  onScreen(value) {
    const reading = deckScreenReading(value);
    if (reading && this.load(this.screen, reading.jpeg, image => this.drawScreen(image))) this.update();
  }
  setLive(live) {
    live = Boolean(live);
    if (live !== this.live) {this.live = live; this.update();}
  }
  offline() {this.present = false; this.update();}
  update() {
    const on = this.live && this.present, shown = this.keys.map(slot => on && slot.image !== null), strip = on && this.screen.image !== null;
    const now = shown.map(Number).join('') + Number(strip);
    if (now !== this.last) {this.last = now; this.show({shown, strip});}
  }
}
// A failed press's code (every hop answers one: docs/VIEWER_API.md, "Pressing the
// drawn deck") in this page's own words, so they are the same standalone and in
// Home Assistant. `timeout` is the page's own wait running out: in Home Assistant
// that means the card does not know presses yet; on the PC the viewer was silent,
// and the press may still have happened (it is never sent again).
const PRESS_WORDS = {
  refused: 'That can\'t be pressed from here.',
  busy: 'Too many presses at once. Wait a moment.',
  forbidden: 'This Home Assistant user may not press the deck.',
  unavailable: 'The deck can\'t be reached right now.',
};
export function pressWords(code, inParent = false) {
  if (code === 'timeout') return inParent ? 'Pressing from here needs the Home Assistant side to be updated.'
    : 'No answer in time. The press may still have happened.';
  return Object.prototype.hasOwnProperty.call(PRESS_WORDS, code) ? PRESS_WORDS[code] : PRESS_WORDS.unavailable;
}

// An event's JSON, or undefined: a malformed deck event is ignored, never a broken stream.
const quietly = data => {try {return JSON.parse(data);} catch (_) {return undefined;}};

export class LiveConnection {
  constructor({onLighting, onLightingLayout = () => {}, onLightingState = () => {}, onUSB = () => {}, onMemory = () => {}, onGPUs = () => {}, onCPU = () => {}, onScreen = () => {}, onDisplay = () => {},
    onDeck = () => {}, onDeckScreen = () => {}, onMachines = () => {}, onMachineLighting = () => {}, onMachineScreen = () => {}, onMachineScreenPictures = () => {}, onMotion, onLayout, onOffline, onLayoutError, url = '/api/stream',
    createSource = url => new EventSource(url), now = () => performance.now(),
    schedule = (fn, ms) => setInterval(fn, ms), cancel = id => clearInterval(id)}) {
    Object.assign(this, {onLighting, onLightingLayout, onLightingState, onUSB, onMemory, onGPUs, onCPU, onScreen, onDisplay, onDeck, onDeckScreen, onMachines, onMachineLighting, onMachineScreen, onMachineScreenPictures, onMotion, onLayout, onOffline, onLayoutError, url, createSource, now, schedule, cancel});
    this.source = null; this.timer = null; this.lastMessage = 0; this.lightingLayout = null; this.lights = null; this.blanked = false;
  }
  start() {
    if (this.source) return;
    this.onOffline(); this.lastMessage = this.now(); this.clockOffset = null; this.lightingLayout = null; this.lights = null; this.blanked = false; this.clock = null;
    const source = this.createSource(this.url); this.source = source;
    const listen = (type, callback) => source.addEventListener(type, event => {
      if (this.source !== source) return;
      this.lastMessage = this.now();
      try {
        let lag = 0;
        if (event.lastEventId) {
          const sent = Number(event.lastEventId); if (!Number.isFinite(sent)) throw new Error('Invalid stream timestamp');
          const offset = this.lastMessage - sent; this.clockOffset = Math.min(this.clockOffset ?? Infinity, offset);
          lag = Math.max(0, offset - this.clockOffset);
        }
        // Drop buffered frames after a stalled network or browser main thread.
        if (lag >= 5000) throw new Error('Stream fell behind');
        callback(event.data, lag);
      } catch (_) {this.onOffline(); source.close(); this.source = null;}
    });
    // The legacy 'colors' frame is not read; every light arrives on the lighting events.
    listen('lighting-layout', data => {
      const layout = JSON.parse(data);
      this.lightingLayout = validLightingLayout(layout) ? layout : null; this.lights = null;
      this.onLightingLayout(this.lightingLayout);
    });
    // A pushed frame's clock comes just before it; the frame is passed with it.
    listen('lighting-clock', data => {const clock = JSON.parse(data); this.clock = Number.isFinite(clock?.engine_ms) ? clock : null;});
    listen('lighting', data => {
      const clock = this.clock; this.clock = null;
      const lights = this.lightingLayout && decodeLighting(data, this.lightingLayout);
      if (lights) {this.lights = lights; this.blanked = false; this.onLighting(lights, clock?.revision === this.lightingLayout.revision ? clock : null);}
    });
    listen('lighting-state', data => this.onLightingState(JSON.parse(data)));
    // The host's USB ids and socket locations (usb_ports.py).
    listen('usb', data => this.onUSB(JSON.parse(data)));
    // Which memory stick is in which DIMM slot (lighting_layout.py).
    listen('memory', data => this.onMemory(JSON.parse(data)));
    // Which graphics cards the PC sees, by their ids (pci_cards.py).
    listen('gpus', data => this.onGPUs(JSON.parse(data)));
    // The processor's model and temperature (cpu_sensor.py).
    listen('cpu', data => this.onCPU(JSON.parse(data)));
    // What the monitor's glass shows as far as the app knows: lit or asleep,
    // the screen saver on or off and its theme (display_link.py).
    listen('screen', data => this.onScreen(JSON.parse(data)));
    // Which graphics card socket the monitor is plugged into (display_link.py).
    listen('display', data => this.onDisplay(JSON.parse(data)));
    // The deck's own key pictures and its screen, as small stills the app drew (deck_view.py).
    listen('deck', data => this.onDeck(quietly(data)));
    listen('deck-screen', data => this.onDeckScreen(quietly(data)));
    // The paired slaves' placed devices, from each one's own map (fan_map.py, stream_machines).
    listen('machines', data => this.onMachines(quietly(data)));
    // What each slave shows of the theme, frame by frame (fan_map.py, machine_lighting).
    listen('machine-lighting', data => this.onMachineLighting(quietly(data)));
    // The pictures a slave's cooler screen shows, a small sheet a theme, and which frame of them it
    // shows now (fan_map.py, stream_screen_pictures and machine_screen).
    listen('machine-screen-pictures', data => this.onMachineScreenPictures(quietly(data)));
    listen('machine-screen', data => this.onMachineScreen(quietly(data)));
    listen('motion', (data, lag) => this.onMotion(JSON.parse(data), this.now() - lag));
    listen('layout', data => {const value = JSON.parse(data); value?.error ? this.onLayoutError() : this.onLayout(value);});
    listen('heartbeat', (data, lag) => {
      const age = JSON.parse(data).colors_age_ms;
      if (age === null || !Number.isFinite(age) || age + lag >= 5000) {this.blanked = true; this.onLighting(new Map());}
      // Fresh again with no new frame: the colours have not changed since the last one.
      else if (this.blanked && this.lights) {this.blanked = false; this.onLighting(this.lights);}
    });
    source.onerror = () => {if (this.source === source) this.onOffline();};
    this.timer = this.schedule(() => {
      if (this.now() - this.lastMessage >= 5000 || !this.source) {this.stop(); this.start();}
    }, 1000);
  }
  stop() {
    this.source?.close(); this.source = null;
    if (this.timer !== null) this.cancel(this.timer);
    this.timer = null;
  }
}

// Full-speed rendering and the live feed are suspended together off-screen.
export class ViewerActivity {
  constructor({start, stop}) {this.start = start; this.stop = stop; this.visible = false; this.pageVisible = true; this.active = false;}
  update({visible = this.visible, pageVisible = this.pageVisible} = {}) {
    this.visible = visible; this.pageVisible = pageVisible;
    const active = visible && pageVisible;
    if (active === this.active) return;
    this.active = active; active ? this.start() : this.stop();
  }
}
