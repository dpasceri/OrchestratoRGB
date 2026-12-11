// A slave's cooler screen lit in the picture (case-second-screen.js), built headless with the
// bundled three.js: the glass is dark until a sheet and a frame of it are told, then shows
// that frame at the level told. No browser, network or hardware.
import test from 'node:test';
import assert from 'node:assert/strict';

const assets = new URL('../orchestratorgb/page/', import.meta.url);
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
