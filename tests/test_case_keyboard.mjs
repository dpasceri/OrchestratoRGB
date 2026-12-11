// The GALLEON 100 SD, built headless with the bundled three.js: each key shows the slot the
// stream's layout names for it, in whatever order the layout gives them; and the keystroke
// rule, read from the page's own source: nothing drawing the keyboard listens to typing or
// reads a key. The layout comes from the Python side, as the page gets it. No browser,
// network or household data.
import test from 'node:test';
import assert from 'node:assert/strict';
import {counted, cpuMs} from './build_work.mjs';
import {execFileSync} from 'node:child_process';
import {readFileSync, readdirSync} from 'node:fs';
import {fileURLToPath} from 'node:url';

const assets = new URL('../orchestratorgb/page/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {createCaseKeyboard, paintCaseKeyboard, setKeyboardCable, keyboardStatus, pressKeyboardDeck, KEYBOARD_DIMENSIONS, KEYBOARD_USB, KEYBOARD_POSE, KEYBOARD_INFO,
  KEYBOARD_KEYS, KEYBOARD_BAR, KEYBOARD_PRINT, KEYBOARD_PLUG_REACH} = await import(new URL('case-keyboard.js', assets));
const {createCaseMousepad, PAD_DIMENSIONS, PAD_POSE, caseToPad, onPad} = await import(new URL('case-mousepad.js', assets));
const {createCaseMonitor, setMonitorCable, onMonitorFoot, MONITOR_STAND, MONITOR_SCREEN} = await import(new URL('case-monitor.js', assets));
const {createCaseMouse, setMouseCable} = await import(new URL('case-mouse.js', assets));
const {createCaseBoard, usbSocketFor, USB_SOCKETS} = await import(new URL('case-board.js', assets));
const {createCaseModel, CASE_DIMENSIONS} = await import(new URL('case-model.js', assets));
const {createCaseGpus, displayPlace} = await import(new URL('case-gpus.js', assets));
const {paintLights} = await import(new URL('case-lights.js', assets));
const {decodeLighting} = await import(new URL('case-live.js', assets));

// ---- the layout as the stream sends it, a frame of it, and the key positions ----
// Every slot's colour is its own and below the display knee, so a key shows
// exactly the colour of the slot it was painted from.
const FIXTURE = JSON.parse(execFileSync('python3', ['-c', `
import json
from orchestratorgb.devices import galleon
from orchestratorgb.map.lighting_layout import layout
from orchestratorgb.engine.state import LIGHTS
from orchestratorgb.page.viewer_stream import lighting_frame
lights = tuple(LIGHTS.items()); value = layout(lights)
lighting = {device: {'led_count': count, 'observed': {'status': 'ok', 'rendered_colors':
    [[i % 120 + 4, i * 7 % 117 + 4, i * 13 % 113 + 4] for i in range(count)]}} for device, count in lights}
print(json.dumps({'layout': value, 'lighting': lighting, 'encoded': lighting_frame(value, lighting),
                  'key_pos': galleon.KEY_POS, 'bar': list(galleon.BAR_SLOTS)}))
`], {encoding: 'utf8', cwd: fileURLToPath(new URL('..', import.meta.url))}));
const LAYOUT = FIXTURE.layout, REAL = Object.fromEntries(LAYOUT.devices.map(d => [d.id, d]));
const PITCH = 19.05;                      // galleon.KEY_POS is in key pitches
const slotColor = i => [i % 120 + 4, i * 7 % 117 + 4, i * 13 % 113 + 4];
const SLOT = new Map(REAL.keyboard.keys.map((name, i) => [name, i]).filter(([name]) => name));

const keyboardLight = (fields = {}) => ({...REAL.keyboard, status: 'ok', colors: REAL.keyboard.keys.map((_, i) => slotColor(i)), ...fields});
const deckKeysLight = (colors, fields = {}) => ({...REAL['deck-keys'], status: 'ok', colors, ...fields});
const deckRingsLight = (colors, fields = {}) => ({...REAL['deck-rings'], status: 'ok', colors, ...fields});
const texel = (data, i) => Array.from(data.slice(i * 4, i * 4 + 3));
const dark = data => data.every((v, k) => k % 4 === 3 || v === 0);
const close = (a, b, tolerance, what) => assert.ok(a.every((v, k) => Math.abs(v - b[k]) <= tolerance), `${what}: ${a} against ${b}`);
const near = (a, b, tolerance, what) => assert.ok(Math.abs(a - b) <= tolerance, `${what}: ${a} against ${b}`);
const meshes = root => {const found = []; root.traverse(o => {if (o.isMesh) found.push(o);}); return found;};
const materials = mesh => [mesh.material].flat();
const textures = material => Object.values(material).filter(v => v?.isTexture);

// The cable's plug, always seated in the keyboard's back.
const inPlug = object => {let found = false; object.traverseAncestors(a => {found ||= a.name === 'USB-C plug';}); return found;};
// The model's bounds in its own frame (x the owner's right, y up, z toward the
// chair): everything it draws, or with `body` the keyboard without its plug.
function localBox(view, body = false) {
  view.root.updateMatrixWorld(true);
  const inverse = view.root.matrixWorld.clone().invert(), box = new T.Box3(), v = new T.Vector3();
  for (const o of meshes(view.root)) {
    if (body && inPlug(o)) continue;
    const p = o.geometry.attributes.position, m = inverse.clone().multiply(o.matrixWorld);
    for (let i = 0; i < p.count; i++) box.expandByPoint(v.fromBufferAttribute(p, i).applyMatrix4(m));
  }
  return box;
}
const stats = root => {
  let draws = 0, triangles = 0;
  for (const o of meshes(root)) {draws++; triangles += (o.geometry.index ? o.geometry.index.count : o.geometry.attributes.position.count) / 3;}
  return {draws, triangles};
};
// Bounds in the pad's frame (x the owner's right, z toward the chair) of an
// object's meshes, or of those vertices of them `keep` (in the object's own frame) picks.
function padBox(object, keep = () => true) {
  object.updateMatrixWorld(true);
  const box = new T.Box3(), v = new T.Vector3(), local = new T.Vector3(), inverse = object.matrixWorld.clone().invert();
  for (const o of meshes(object)) {
    const p = o.geometry.attributes.position, toLocal = inverse.clone().multiply(o.matrixWorld);
    for (let i = 0; i < p.count; i++) {
      v.fromBufferAttribute(p, i);
      if (!keep(local.copy(v).applyMatrix4(toLocal))) continue;
      box.expandByPoint(new T.Vector3(...caseToPad(v.applyMatrix4(o.matrixWorld).toArray())));
    }
  }
  return box;
}
// Where each texel of one of the view's light textures is drawn: the mean point,
// in the keyboard's own frame, of the vertices that sample it, through whichever
// material slot and uv set use that texture. Keyed by texel index (row * width + column).
function drawnTexels(view, texture) {
  const {width, height} = texture.image, sums = new Map(), v = new T.Vector3();
  view.root.updateMatrixWorld(true);
  const inverse = view.root.matrixWorld.clone().invert();
  for (const o of meshes(view.root)) {
    if (!materials(o).some(m => textures(m).includes(texture))) continue;
    const uv = o.geometry.attributes[texture.channel ? `uv${texture.channel}` : 'uv'], p = o.geometry.attributes.position, m = inverse.clone().multiply(o.matrixWorld);
    if (!uv) continue;
    for (let i = 0; i < p.count; i++) {
      const column = Math.min(width - 1, Math.max(0, Math.round(uv.getX(i) * width - .5))), row = Math.min(height - 1, Math.max(0, Math.round(uv.getY(i) * height - .5)));
      const at = row * width + column, s = sums.get(at) ?? {x: 0, y: 0, z: 0, n: 0};
      v.fromBufferAttribute(p, i).applyMatrix4(m); s.x += v.x; s.y += v.y; s.z += v.z; s.n++; sums.set(at, s);
    }
  }
  return new Map([...sums].map(([at, s]) => [at, {x: s.x / s.n, y: s.y / s.n, z: s.z / s.n}]));
}

test("each key shows the slot the layout names for it, in whatever order the layout gives them", () => {
  const view = createCaseKeyboard(T), paint = light => paintCaseKeyboard(T, view, new Map([['keyboard', light]]));
  const shows = (name, color) => close(texel(view.light.data, KEYBOARD_KEYS.indexOf(name)), color, 1, name);
  assert.equal(paint(keyboardLight()), true);
  for (const name of KEYBOARD_KEYS) shows(name, slotColor(SLOT.get(name)));
  // The same slots in another order: a key follows its name, not its place.
  const order = REAL.keyboard.keys.map((_, i) => i).sort((a, b) => (a * 89 + 17) % 146 - (b * 89 + 17) % 146);
  assert.equal(paint(keyboardLight({keys: order.map(i => REAL.keyboard.keys[i]), colors: order.map(slotColor), bar: undefined})), true);
  for (const name of KEYBOARD_KEYS) shows(name, slotColor(SLOT.get(name)));
  // A name the layout drops leaves that key dark; a renamed one too; the others keep theirs.
  const keys = [...REAL.keyboard.keys]; keys[SLOT.get('A')] = null; keys[SLOT.get('Esc')] = 'Escape';
  assert.equal(paint(keyboardLight({keys})), true);
  shows('A', [0, 0, 0]); shows('Esc', [0, 0, 0]); shows('S', slotColor(SLOT.get('S'))); shows('F1', slotColor(SLOT.get('F1')));
  // Full brightness keeps its hue below white (the fans' knee).
  assert.equal(paint(keyboardLight({colors: REAL.keyboard.keys.map(() => [255, 64, 0])})), true);
  const [r, g, b] = texel(view.light.data, 0), linear = c => ((c / 255 + .055) / 1.055) ** 2.4;
  assert.ok(r < 255 && r > 0 && b === 0 && Math.abs(linear(g) / linear(r) - linear(64)) < .02, `${r} ${g} ${b}`);
});

// The page's own printLegends, taken out of case-view.js, on a canvas that
// keeps what is drawn on it: a mask of the pixels its white shapes cover (fills
// and round-ended strokes, sampled at pixel centres, inside the clip) and that
// its black shapes clear again. `canvas: false` gives a page without a 2D canvas.
function pagePrint({canvas: has2d = true, anisotropy = 16} = {}) {
  const page = code('case-view.js'), from = page.indexOf('function printLegends(');
  assert.ok(from >= 0, 'case-view.js prints the legends');
  let depth = 0, quote = null, to = page.indexOf(') {', from) + 2;   // the body, after the parameters' braces
  for (let i = to; i < page.length; i++) {
    const c = page[i];
    if (quote) {if (c === '\\') i++; else if (c === quote) quote = null; continue;}
    if (c === '"' || c === '\'' || c === '`') quote = c;
    else if (c === '{') depth++;
    else if (c === '}' && --depth === 0) {to = i + 1; break;}
  }
  const drawn = {canvas: null};
  const document = {createElement(tag) {
    assert.equal(tag, 'canvas');
    const canvas = {width: 0, height: 0, ground: null, mask: null, getContext: () => (has2d ? ctx : null)};
    let path = [], clip = null; const saved = [];
    const paint = (x, y, on) => {
      canvas.mask ??= new Uint8Array(canvas.width * canvas.height);
      if (x < 0 || y < 0 || x >= canvas.width || y >= canvas.height) return;
      if (clip && !(x + .5 >= clip[0] && x + .5 <= clip[2] && y + .5 >= clip[1] && y + .5 <= clip[3])) return;
      canvas.mask[y * canvas.width + x] = on ? 1 : 0;
    };
    const white = style => /^#fff(fff)?$|^white$/i.test(style), black = style => /^#000(000)?$|^black$/i.test(style);
    const ctx = {
      fillStyle: '#000', strokeStyle: '#000', lineWidth: 1, lineCap: 'butt', lineJoin: 'miter',
      fillRect(x, y, w, h) {if (black(this.fillStyle) && !canvas.ground) canvas.ground = [x, y, w, h, this.fillStyle];},
      save() {saved.push(clip);}, restore() {clip = saved.pop() ?? null;},
      rect(x, y, w, h) {path.push([[x, y], [x + w, y], [x + w, y + h], [x, y + h]]);},
      clip() {const pts = path.flat(); clip = [Math.min(...pts.map(p => p[0])), Math.min(...pts.map(p => p[1])), Math.max(...pts.map(p => p[0])), Math.max(...pts.map(p => p[1]))];},
      beginPath() {path = [];}, moveTo(x, y) {path.push([[x, y]]);}, lineTo(x, y) {(path.at(-1) ?? (path.push([]), path.at(-1))).push([x, y]);}, closePath() {},
      fill() {
        const on = white(this.fillStyle);
        if (!on && !black(this.fillStyle)) return;
        for (const poly of path) {
          const xs = poly.map(p => p[0]), ys = poly.map(p => p[1]);
          for (let y = Math.floor(Math.min(...ys)); y <= Math.ceil(Math.max(...ys)); y++) for (let x = Math.floor(Math.min(...xs)); x <= Math.ceil(Math.max(...xs)); x++) {
            let inside = false;
            for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
              const [xi, yi] = poly[i], [xj, yj] = poly[j];
              if ((yi > y + .5) !== (yj > y + .5) && x + .5 < (xj - xi) * (y + .5 - yi) / (yj - yi) + xi) inside = !inside;
            }
            if (inside) paint(x, y, on);
          }
        }
      },
      stroke() {
        if (!white(this.strokeStyle) || this.lineCap !== 'round' || this.lineJoin !== 'round') return;
        const r = this.lineWidth / 2;
        for (const line of path) for (let k = 0; k + 1 < line.length; k++) {
          const [[ax, ay], [bx, by]] = [line[k], line[k + 1]], dx = bx - ax, dy = by - ay, len = dx * dx + dy * dy || 1;
          for (let y = Math.floor(Math.min(ay, by) - r); y <= Math.ceil(Math.max(ay, by) + r); y++) for (let x = Math.floor(Math.min(ax, bx) - r); x <= Math.ceil(Math.max(ax, bx) + r); x++) {
            const t = Math.max(0, Math.min(1, ((x + .5 - ax) * dx + (y + .5 - ay) * dy) / len));
            if (Math.hypot(x + .5 - ax - t * dx, y + .5 - ay - t * dy) <= r) paint(x, y, true);
          }
        }
      },
    };
    drawn.canvas = canvas;
    return canvas;
  }};
  const renderer = {capabilities: {getMaxAnisotropy: () => anisotropy}};
  const print = new Function('document', 'T', 'renderer', `${page.slice(from, to)}\nreturn printLegends;`)(document, T, renderer);
  return {print, drawn};
}

// A cable's path, sampled evenly, its radius and its length.
function cablePath(view, n = 1200) {
  const tube = view.cable.children.find(o => o.name === 'Cable'), path = tube.geometry.parameters.path;
  return {tube, points: path.getSpacedPoints(n), radius: tube.geometry.parameters.radius, length: path.getLength()};
}
const apart = (a, b) => {let best = Infinity; for (const p of a.points) for (const q of b.points) best = Math.min(best, p.distanceToSquared(q)); return Math.sqrt(best);};
// Every socket a cable can be handed: the mapped ones on the I/O shield and the case's front.
const SOCKETS = () => {const board = createCaseBoard(T), model = createCaseModel(T); return [...new Set(Object.values(USB_SOCKETS))].map(id => board.sockets[id] ?? model.sockets[id]);};

// ---- the keystroke rule ---------------------------------------------------------------
// A module's code without its comments (strings and templates kept).
function code(name) {
  const text = readFileSync(new URL(name, assets), 'utf8');
  let out = '', quote = null;
  for (let i = 0; i < text.length;) {
    const c = text[i], next = text[i + 1];
    if (quote) {out += c; if (c === '\\') {out += next ?? ''; i += 2; continue;} if (c === quote) quote = null; i++; continue;}
    if (c === '/' && next === '/') {while (i < text.length && text[i] !== '\n') i++; continue;}
    if (c === '/' && next === '*') {const end = text.indexOf('*/', i + 2); i = end < 0 ? text.length : end + 2; out += ' '; continue;}
    if (c === '"' || c === '\'' || c === '`') quote = c;
    out += c; i++;
  }
  return out;
}

const TYPING = /\b(addEventListener|removeEventListener|onkeydown|onkeyup|onkeypress|oninput|onbeforeinput|KeyboardEvent|InputEvent|getModifierState|listenToKeyEvents)\b|['"`](keydown|keyup|keypress|input|beforeinput|textInput|compositionstart|compositionupdate|compositionend)['"`]/;

test('the keystroke rule: nothing drawing the keyboard listens to typing or reads a key', () => {
  // The module touches no page at all.
  const module = code('case-keyboard.js');
  assert.doesNotMatch(module, TYPING);
  assert.doesNotMatch(module, /\b(document|window|navigator|globalThis|EventTarget)\b/);
  // The page's keyboard wiring: every line naming it, and its legends' printer.
  const page = code('case-view.js'), lines = page.split('\n');
  const wiring = lines.filter(line => /\bkeyboard\b|KEYBOARD_|CaseKeyboard|KeyboardCable|keyboard(Status|Socket|Hub|Hit)|printLegends/.test(line));
  assert.ok(wiring.length >= 8, 'the wiring is found');
  for (const line of wiring) assert.doesNotMatch(line, TYPING, line.trim());
  const start = lines.findIndex(line => /function printLegends/.test(line));
  let depth = 0, end = start;
  for (; end < lines.length; end++) {depth += (lines[end].match(/\{/g) ?? []).length - (lines[end].match(/\}/g) ?? []).length; if (end > start && depth <= 0) break;}
  assert.ok(start >= 0 && end > start);
  assert.doesNotMatch(lines.slice(start, end + 1).join('\n'), TYPING, 'the printer');
  // The page's only key listeners: Escape closes its cards, and the camera's
  // arrow keys (OrbitControls) move the camera. Neither reaches the keyboard.
  const listened = [...page.matchAll(/addEventListener\(\s*['"]([A-Za-z]+)['"]/g)].map(m => m[1]).filter(type => /^(key|input|beforeinput|composition|textinput)/i.test(type));
  assert.deepEqual(listened, ['keydown']);
  const escape = lines.find(line => /addEventListener\(\s*['"]keydown['"]/.test(line));
  assert.match(escape, /event\.key === 'Escape'/);
  assert.doesNotMatch(escape, /keyboard|paint|light/i);
  assert.equal(page.match(/\blistenToKeyEvents\b/g)?.length, 1);
  // Nowhere in the page's modules is a key event read.
  for (const name of readdirSync(assets).filter(n => /^case-.*\.js$/.test(n))) assert.doesNotMatch(code(name), /\b(KeyboardEvent|getModifierState)\b/, name);
  assert.doesNotMatch(code('case-lights.js'), TYPING);
});
