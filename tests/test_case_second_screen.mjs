// A slave's cooler screen lit in the picture (case-second-screen.js), built headless
// with the bundled three.js; no browser, network or hardware.
import test from 'node:test';
import assert from 'node:assert/strict';

const assets = new URL('../ledlab/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {createSecondScreen, sheetFits, sheetCell, cellWindow, SCREEN_GAIN, SHEETS_KEPT} = await import(new URL('case-second-screen.js', assets));
const {LiveConnection} = await import(new URL('case-live.js', assets));

const sheet = (theme, key, more = {}) => ({theme, key, rate: 12, count: 120, every: 1, cell: 128, columns: 11, rows: 11,
  picture: 'data:image/jpeg;base64,AAAA', ...more});
const glass = (turn = 180) => ({mesh: new T.Mesh(new T.CircleGeometry(26.65, 24), new T.MeshStandardMaterial({color: 0x07090c, emissive: 0x000000})), turn});
// A decoder that hands back a made-up image at once, and one whose images come when told.
const decoded = [];
const decode = url => {decoded.push(url); return {width: 1408, height: 1408, url};};
const settle = () => new Promise(resolve => setTimeout(resolve, 0));
// Where a point of the glass (its own u, v) lands in the sheet, by the texture's own matrix.
function lands(texture, u, v) {
  texture.updateMatrix();
  const at = new T.Vector2(u, v).applyMatrix3(texture.matrix);
  return [at.x, at.y];
}
const near = (a, b, why) => assert.ok(Math.abs(a - b) < 1e-9, `${why}: ${a} is not ${b}`);

test('a sheet is taken only when it is whole, and a frame is the cell of every `every`th picture', () => {
  assert.ok(sheetFits(sheet('ember', 'k1')));
  for (const broken of [{count: 0}, {every: 0}, {columns: 0}, {count: 122}, {picture: 'https://example.invalid/x.jpg'}, {picture: 7}, {key: 3}, {cell: 1.5}])
    assert.ok(!sheetFits(sheet('ember', 'k1', broken)), JSON.stringify(broken));
  assert.ok(!sheetFits(null));
  const one = sheet('ember', 'k1');
  assert.deepEqual(sheetCell(one, 0), [0, 0]);
  assert.deepEqual(sheetCell(one, 10), [10, 0]);
  assert.deepEqual(sheetCell(one, 11), [0, 1]);
  assert.deepEqual(sheetCell(one, 119), [9, 10]);
  for (const frame of [120, -1, 1.5, '3', null]) assert.equal(sheetCell(one, frame), null);
  const long = sheet('beads', 'k2', {count: 600, every: 3, columns: 15, rows: 14});
  assert.deepEqual([sheetCell(long, 0), sheetCell(long, 2), sheetCell(long, 3), sheetCell(long, 599)], [[0, 0], [0, 0], [1, 0], [4, 13]]);
});

test('the glass is dark until a sheet and a frame of it are told, then shows that frame at the level told', async () => {
  const screen = glass(0), drawn = createSecondScreen(T, screen, {decode}), material = screen.mesh.material;
  assert.equal(material.emissiveIntensity, 0, 'dark from the start');
  assert.ok(material.emissiveMap, 'a map from the start, so lighting it builds no shader anew');
  assert.equal(drawn.show({theme: 'ember', key: 'k1', frame: 13, level: .5}), false);
  assert.equal(drawn.shown, null, 'a frame with no pictures shows nothing');
  drawn.pictures({themes: [sheet('ember', 'k1'), {theme: 'broken'}]});
  assert.equal(drawn.shown, null, 'not before its sheet is decoded');
  await settle();
  assert.deepEqual({...drawn.shown}, {key: 'k1', theme: 'ember', frame: 13, column: 2, row: 1, level: .5});
  assert.equal(material.emissiveIntensity, SCREEN_GAIN * .5);
  const texture = material.emissiveMap;
  assert.equal(texture.colorSpace, T.SRGBColorSpace);
  // The glass's middle is the middle of the cell; its edges stay a dot inside the cell.
  const [u, v] = lands(texture, .5, .5);
  near(u, 2.5 / 11, 'the middle, across'); near(v, 1 - 1.5 / 11, 'the middle, down');
  const [left] = lands(texture, 0, .5), [right] = lands(texture, 1, .5), [, top] = lands(texture, .5, 1), [, bottom] = lands(texture, .5, 0);
  assert.ok(left > 2 / 11 && right < 3 / 11 && right > left, 'left to right, inside the cell');
  assert.ok(top < 1 - 1 / 11 && bottom > 1 - 2 / 11 && top > bottom, 'the picture\'s top is the glass\'s top (v toward the top), inside the cell');
  near(right - left, 126 / 128 / 11, 'a dot cut off all round');
  assert.equal(drawn.show({theme: 'ember', key: 'k1', frame: 13, level: .5}), false, 'the same frame again changes nothing');
  assert.equal(drawn.show({theme: 'ember', key: 'k1', frame: 14, level: .5}), true);
  assert.equal(material.emissiveMap, texture, 'the next frame is the same texture, moved');
  assert.equal(drawn.show({theme: 'ember', key: 'k1', frame: 14, level: 2}), true);
  assert.equal(material.emissiveIntensity, SCREEN_GAIN, 'a level is held to 0 to 1');
});

test('on the turned head the picture stands half round', async () => {
  const screen = glass(180), drawn = createSecondScreen(T, screen, {decode});
  drawn.pictures({themes: [sheet('ember', 'k1')]});
  drawn.show({theme: 'ember', key: 'k1', frame: 0, level: 1});
  await settle();
  const texture = screen.mesh.material.emissiveMap;
  const [u, v] = lands(texture, .5, .5);
  near(u, .5 / 11, 'the middle stays the middle'); near(v, 1 - .5 / 11, 'the middle stays the middle');
  const [left] = lands(texture, 0, .5), [right] = lands(texture, 1, .5), [, top] = lands(texture, .5, 1), [, bottom] = lands(texture, .5, 0);
  assert.ok(left > right && bottom > top, 'left is right and top is bottom');
  assert.ok(right > 0 && left < 1 / 11 && top > 1 - 1 / 11 && bottom < 1, 'and still inside its cell');
});

test('a frame of other pictures than the sheet held is not shown: dark, never the wrong picture', async () => {
  const screen = glass(), drawn = createSecondScreen(T, screen, {decode});
  drawn.pictures({themes: [sheet('ember', 'old')]});
  drawn.show({theme: 'ember', key: 'new', frame: 3, level: 1});
  await settle();
  assert.equal(drawn.shown, null);
  drawn.pictures({themes: [sheet('ember', 'new')]});
  await settle();
  assert.equal(drawn.shown?.key, 'new');
  assert.equal(drawn.show({theme: 'ember', key: 'new', frame: 500, level: 1}), true, 'a frame the sheet has not: dark');
  assert.equal(drawn.shown, null);
  assert.equal(screen.mesh.material.emissiveIntensity, 0);
});

test('null, a theme with no sheet and pictures taken away all leave the glass dark', async () => {
  const screen = glass(), drawn = createSecondScreen(T, screen, {decode});
  drawn.pictures({themes: [sheet('ember', 'k1')]});
  drawn.show({theme: 'ember', key: 'k1', frame: 1, level: 1});
  await settle();
  assert.ok(drawn.shown);
  drawn.show(null);
  assert.equal(drawn.shown, null);
  drawn.show({theme: 'ember', key: 'k1', frame: 1, level: 1});
  assert.ok(drawn.shown, 'back at once: its sheet is still held');
  drawn.show({theme: 'aurora', key: 'k9', frame: 1, level: 1});
  assert.equal(drawn.shown, null);
  drawn.show({theme: 'ember', key: 'k1', frame: 1, level: 1});
  drawn.pictures({themes: []});
  assert.equal(drawn.shown, null);
  for (const junk of [{theme: 'ember'}, {theme: 'ember', key: 'k1', frame: '1', level: 1}, {theme: 'ember', key: 'k1', frame: 1}, 7, 'ember'])
    assert.equal(drawn.show(junk), false, JSON.stringify(junk));
});

test('a change of theme keeps the picture that stood until the new sheet is decoded, and only two sheets stay decoded', async () => {
  const waiting = [];
  const slow = url => new Promise(resolve => waiting.push(() => resolve({width: 1536, height: 1536, url})));
  const screen = glass(), drawn = createSecondScreen(T, screen, {decode: slow});
  const all = ['ember', 'beads', 'firefly'].map((theme, at) => sheet(theme, `k${at}`));
  drawn.pictures({themes: all});
  drawn.show({theme: 'ember', key: 'k0', frame: 5, level: 1});
  await settle(); waiting.shift()(); await settle();
  assert.equal(drawn.shown?.theme, 'ember');
  const first = screen.mesh.material.emissiveMap;
  drawn.show({theme: 'beads', key: 'k1', frame: 0, level: 1});
  await settle();
  assert.equal(drawn.shown?.theme, 'ember', 'the real screen cuts from one picture to the next, never through black');
  drawn.show({theme: 'beads', key: 'k1', frame: 1, level: 1});
  await settle();
  assert.equal(waiting.length, 1, 'a sheet is decoded once however often it is asked for');
  waiting.shift()(); await settle();
  assert.deepEqual([drawn.shown?.theme, drawn.shown?.frame], ['beads', 1]);
  let gone = 0;
  first.addEventListener('dispose', () => {gone++;});
  drawn.show({theme: 'firefly', key: 'k2', frame: 0, level: 1});
  await settle(); waiting.shift()(); await settle();
  assert.equal(drawn.shown?.theme, 'firefly');
  assert.equal(SHEETS_KEPT, 2);
  assert.equal(gone, 1, 'the sheet before the last is let go');
});

test('a cooler that could not be drawn takes everything and shows nothing', async () => {
  const drawn = createSecondScreen(T, null, {decode});
  drawn.pictures({themes: [sheet('ember', 'k1')]});
  assert.equal(drawn.show({theme: 'ember', key: 'k1', frame: 1, level: 1}), false);
  await settle();
  assert.equal(drawn.mesh, null);
});

test('the page is handed both events as they come, and bad JSON stops nothing', () => {
  const sources = [], got = [];
  const live = new LiveConnection({onLighting() {}, onLightingLayout() {}, onLightingState() {}, onUSB() {}, onMemory() {}, onGPUs() {}, onCPU() {}, onScreen() {},
    onDisplay() {}, onMotion() {}, onLayout() {}, onOffline() {}, onLayoutError() {},
    onMachineScreen: value => got.push(['screen', value]), onMachineScreenPictures: value => got.push(['pictures', value]),
    createSource() {const source = {listeners: {}, addEventListener(type, fn) {this.listeners[type] = fn;}, close() {}}; sources.push(source); return source;},
    schedule: () => 1, cancel() {}});
  live.start();
  const send = (type, data) => sources[0].listeners[type]({data, lastEventId: '0'});
  send('machine-screen-pictures', JSON.stringify({themes: [sheet('ember', 'k1')]}));
  send('machine-screen', JSON.stringify({machines: [{machine: 1, theme: 'ember', key: 'k1', frame: 4, level: .8}]}));
  send('machine-screen', '{not json');
  assert.equal(got.length, 3);
  assert.equal(got[0][1].themes[0].key, 'k1');
  assert.deepEqual(got[1][1].machines[0], {machine: 1, theme: 'ember', key: 'k1', frame: 4, level: .8});
  assert.equal(got[2][1], undefined);
});
