// What the Fans view does with the lighting stream, apart from drawing: which
// lights it draws, what the strip's two zones mean, how each light reads in
// words, and a live swatch for the list. Pure: no DOM, network or WebGL.
import { paintCaseFan, kneeScale } from './case-fans.js';
import { paintCaseLighting } from './case-model.js';
import { paintCaseMouse } from './case-mouse.js';
import { paintCaseRam } from './case-ram.js';
import { paintCaseStand } from './case-stand.js';
import { paintCaseMousepad } from './case-mousepad.js';
import { paintCaseKeyboard } from './case-keyboard.js';

const rgb = c => Array.isArray(c) && c.length === 3 && c.every(v => Number.isInteger(v) && v >= 0 && v <= 255);

// The strip's own LEDs (its `strip` zone, or all of it without zones) and the
// positions after them; the model shows those of them that are seen on the case.
export function stripReadout(strip) {
  if (strip?.status !== 'ok' || !Array.isArray(strip.colors) || !strip.colors.length) return {status: 'unavailable', colors: null};
  const zone = Array.isArray(strip.zones) ? strip.zones.find(z => z?.name === 'strip') : null;
  const start = Number.isInteger(zone?.start) ? zone.start : 0, count = Number.isInteger(zone?.count) ? zone.count : strip.colors.length;
  const colors = strip.colors.slice(start, start + count), tail = zone ? strip.colors.slice(start + count) : [];
  return {status: colors.length ? 'ok' : 'unavailable', colors, tail};
}

// Paints every light this view draws, by id; the rest are only listed.
// Returns how many case fans and RAM sticks are live and whether the strip,
// the end of its line past the strip, the mouse, the headset stand, the mouse
// pad and the keyboard are. The keyboard picks its own lights (`keyboard`, and
// its deck's `deck-keys` and `deck-rings`) from the whole map. A thing that
// does not stand on this PC's page is handed as null and is not live: the
// strip's light line is the case's (`model`).
export function paintLights(T, {fanViews, model, mouse, rams = new Map(), stand, pad, keyboard}, lights) {
  let fans = 0, ram = 0;
  fanViews.forEach((view, id) => {fans += Number(paintCaseFan(T, view, lights.get(id) ?? {status: 'unavailable', colors: null}));});
  rams.forEach((view, id) => {ram += Number(paintCaseRam(T, view, lights.get(id)));});
  const strip = model ? paintCaseLighting(T, model, stripReadout(lights.get('case-strip')), kneeScale) : {strip: false, tail: false};
  return {fans, strip: strip.strip, tail: strip.tail, mouse: mouse ? paintCaseMouse(T, mouse, lights.get('mouse')) : false, ram,
    stand: stand ? paintCaseStand(T, stand, lights.get('headset-stand')) : false, pad: pad ? paintCaseMousepad(T, pad, lights.get('mousepad')) : false,
    keyboard: keyboard ? paintCaseKeyboard(T, keyboard, lights) : false};
}

// One light in plain words, from its frame and its lighting-state entry.
// A light on its own onboard lighting is not off: the engine does not see it.
export function lightWords(light, state) {
  const mode = state?.mode, reason = typeof state?.reason === 'string' ? state.reason : '';
  if (light?.status === 'ok') return {state: 'live', text: mode === 'off' ? 'Off' : 'Live'};
  if (mode === 'onboard') return {state: 'onboard', text: 'Showing its own lighting'};
  if (/engine unavailable/i.test(reason)) return {state: 'offline', text: 'Offline'};
  if (mode === 'off') return {state: 'off', text: 'Off'};
  return {state: 'unavailable', text: light?.kind === 'lcd' ? 'Reports no colours' : 'Unavailable'};
}

// A CSS gradient through up to `samples` of the light's LEDs in protocol order.
export function lightSwatch(light, samples = 24) {
  const colors = light?.status === 'ok' && Array.isArray(light.colors) ? light.colors.filter(rgb) : [];
  if (!colors.length) return 'none';
  const n = Math.min(samples, colors.length), pick = Array.from({length: n}, (_, i) => colors[Math.floor((i + .5) * colors.length / n)]);
  if (n === 1) return `rgb(${pick[0].join(',')})`;
  return `linear-gradient(90deg,${pick.map((c, i) => `rgb(${c.join(',')}) ${(i / (n - 1) * 100).toFixed(1)}%`).join(',')})`;
}

// The lights list: every light except the fans the view draws (they have their
// own rows), the strip first, then the rest in the layout's order. A light of
// a kind this view does not know is listed like any other.
export function listedLights(layout, drawnFans) {
  const devices = Array.isArray(layout?.devices) ? layout.devices.filter(d => !(d.kind === 'fan' && drawnFans.has(d.id))) : [];
  return devices.map((d, i) => [d, i]).sort((a, b) => (b[0].kind === 'strip') - (a[0].kind === 'strip') || a[1] - b[1]).map(([d]) => d);
}
