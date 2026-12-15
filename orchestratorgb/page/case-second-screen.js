// A slave's cooler screen, lit in the picture: the round screen on its
// pump shows the frame the real one shows.
//
// Nothing comes from that PC for it, and nothing is made up here. Both PCs
// hold the same pictures (orchestratorgb/themes/<theme>/, by git) and go by the same
// clock, and the real screen shows the frame one function names for the show
// time (rig.py, screen_frame). This PC's viewer asks that function too and
// says the answer on the stream (fan_map.py):
// - `machine-screen-pictures`: the pictures of the themes in play (the one that
//   stands and any it still fades from), shrunk, a sheet a theme (a JPEG in a
//   `data:` URL, first frame top left), sent again when another theme comes in
//   (ahead of the half turn that cuts to it) or the pictures change;
// - `machine-screen`: which theme's picture and which frame that screen shows
//   now, and how bright it is set. No entry for that PC: its screen shows its
//   own picture, or the PC is not on the line, and the glass here is dark.
//
// The sheets are a copy at low settings, as the drawn monitor's are: 128 dots
// a frame, and of a long loop every second or third frame (`every`). Only the
// sheet that shows is held as a texture, and the one before it.

// How bright the glass is at a full level: the deck's key pictures' gain, so
// a picture's white stays just under the page's glow and shows its colours.
export const SCREEN_GAIN = 1.05;
// How many sheets stay decoded: the one that shows and the one before it, so
// going back and forth between two themes decodes nothing.
export const SHEETS_KEPT = 2;

const whole = (n, least = 0) => Number.isInteger(n) && n >= least;

// Whether a sheet is whole as the event must tell it.
export function sheetFits(sheet) {
  return !!sheet && typeof sheet.theme === 'string' && typeof sheet.key === 'string' && whole(sheet.count, 1) && whole(sheet.every, 1)
    && whole(sheet.cell, 1) && whole(sheet.columns, 1) && whole(sheet.rows, 1) && Math.ceil(sheet.count / sheet.every) <= sheet.columns * sheet.rows
    && typeof sheet.picture === 'string' && sheet.picture.startsWith('data:image/jpeg;base64,');
}

// The cell of a sheet that shows a frame of the real loop: [column, row], row
// 0 the top row. null when the frame is not one of the sheet's.
export function sheetCell(sheet, frame) {
  if (!sheetFits(sheet) || !whole(frame) || frame >= sheet.count) return null;
  const cell = Math.floor(frame / sheet.every);
  return [cell % sheet.columns, Math.floor(cell / sheet.columns)];
}

// Where a cell lies in the sheet for a texture: {centre: [u, v], repeat:
// [u, v]}, v up as a texture has it, the cell cut one dot in all round so the
// soft filter never reaches into its neighbours.
export function cellWindow(sheet, column, row) {
  const keep = (sheet.cell - 2) / sheet.cell;
  return {centre: [(column + .5) / sheet.columns, 1 - (row + .5) / sheet.rows], repeat: [keep / sheet.columns, keep / sheet.rows]};
}

// The drawn screen. `screen` is createSecondCooler's `screen`: {mesh, turn},
// the glass (its UVs span the picture) and how far the picture is turned to
// stand upright on the head as the real one's stands (0 or 180 have been seen).
// `decode` turns a `data:` URL into an image (the page's loadStill).
// pictures() takes the `machine-screen-pictures` event, show() that PC's entry
// of `machine-screen` (or null: dark). A cooler that could not be drawn gives
// a screen that takes both and shows nothing.
export function createSecondScreen(T, screen, {decode} = {}) {
  const mesh = screen?.mesh?.isMesh ? screen.mesh : null, material = mesh?.material ?? null;
  const sheets = new Map(), textures = new Map(), loading = new Set();
  let wanted = null, shown = null;
  let blank = null;
  if (material) {
    // A map from the start, so that lighting the glass never builds its shader anew: one black dot until a sheet shows.
    blank = new T.DataTexture(new Uint8Array([0, 0, 0, 255]), 1, 1, T.RGBAFormat);
    blank.colorSpace = T.SRGBColorSpace; blank.needsUpdate = true;
    material.emissiveMap = blank; material.emissive.setRGB(1, 1, 1); material.emissiveIntensity = 0; material.needsUpdate = true;
  }
  const turn = Number.isFinite(screen?.turn) ? screen.turn * Math.PI / 180 : 0;

  function dark() {
    if (shown === null) return false;
    shown = null;
    if (material) {material.emissiveMap = blank; material.emissiveIntensity = 0;}
    return true;
  }
  function forget(key) {
    const held = textures.get(key);
    if (held) {held.texture.dispose(); textures.delete(key);}
  }
  function load(sheet) {
    if (!decode || loading.has(sheet.key)) return;
    loading.add(sheet.key);
    Promise.resolve().then(() => decode(sheet.picture)).then(image => {
      loading.delete(sheet.key);
      if (sheets.get(sheet.theme)?.key !== sheet.key) return;          // other pictures came meanwhile
      const texture = new T.Texture(image);
      texture.colorSpace = T.SRGBColorSpace; texture.center.set(.5, .5); texture.rotation = turn;
      texture.wrapS = texture.wrapT = T.ClampToEdgeWrapping; texture.magFilter = T.LinearFilter; texture.minFilter = T.LinearMipmapLinearFilter;
      texture.generateMipmaps = true; texture.needsUpdate = true;
      textures.set(sheet.key, {texture});
      for (const key of [...textures.keys()].slice(0, -SHEETS_KEPT)) if (key !== shown?.key) forget(key);
      apply();
    }, () => {loading.delete(sheet.key);});
  }
  // What `wanted` names, put on the glass. While a sheet is being decoded the
  // picture that stood stays: the real screen cuts from one to the next, and
  // never through black.
  function apply() {
    const sheet = wanted ? sheets.get(wanted.theme) : null;
    const cell = sheet && sheet.key === wanted.key ? sheetCell(sheet, wanted.frame) : null;
    if (!cell) return dark();
    const held = textures.get(sheet.key);
    if (!held) {load(sheet); return false;}
    const level = Math.min(1, Math.max(0, wanted.level));
    if (shown && shown.key === sheet.key && shown.column === cell[0] && shown.row === cell[1] && shown.level === level) return false;
    textures.delete(sheet.key); textures.set(sheet.key, held);          // the one that shows is the last to be let go
    const {centre, repeat} = cellWindow(sheet, cell[0], cell[1]);
    // three.js turns and sizes a texture about `center` and then shifts it by `offset`: with the middle of the
    // glass as the centre, the shift is from there to the middle of the cell.
    held.texture.repeat.set(repeat[0], repeat[1]); held.texture.offset.set(centre[0] - .5, centre[1] - .5);
    if (material) {material.emissiveMap = held.texture; material.emissiveIntensity = SCREEN_GAIN * level;}
    shown = {key: sheet.key, theme: sheet.theme, frame: wanted.frame, column: cell[0], row: cell[1], level};
    return true;
  }

  return {
    mesh,
    get shown() {return shown;},
    // The pictures: every sheet that is whole, by its theme. A sheet that is no longer told is let go.
    pictures(value) {
      sheets.clear();
      for (const sheet of Array.isArray(value?.themes) ? value.themes : []) if (sheetFits(sheet)) sheets.set(sheet.theme, sheet);
      const told = new Set([...sheets.values()].map(sheet => sheet.key));
      for (const key of [...textures.keys()]) if (!told.has(key)) {if (shown?.key === key) dark(); forget(key);}
      return apply();
    },
    // What that PC's screen shows now: {theme, key, frame, level}, or null for its own picture or nothing known.
    show(one) {
      wanted = one && typeof one.theme === 'string' && typeof one.key === 'string' && whole(one.frame) && Number.isFinite(one.level) ? one : null;
      return apply();
    },
  };
}
