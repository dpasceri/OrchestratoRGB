/**
 * A plain case, for a PC whose case nobody has drawn: a dark steel frame, a
 * clear pane on the glass side, holed steel on the front, the top, the back
 * and the floor, a plain sheet on the far side (holed where the board's side
 * fans blow through it) and a plain plate where the board's tray is. Units:
 * millimetres, on the axes every case here has (+X front, +Y up, +Z the glass
 * side; origin on the floor under its middle).
 *
 * It is no maker's case and carries no name and no mark. What it says of a
 * real PC is which side a fan is on and where it comes in the row on that
 * side, and nothing more: its size and its places are not that PC's
 * (docs/MULTI_MACHINE.md, "The map"; orchestratorgb/map/kinds.py, `plain`). So nothing
 * here is traced, and nothing is an estimate of anything.
 *
 * Its size is a big tower's, 550 long, 248 wide and 600 high on its feet:
 * the 7000D's, so that it fits the spot the 3D page has for a mapped PC and
 * the tabs that frame it there. Its places (CASE_PLAIN_MOUNTS) are on one 120 mm
 * step, each fan's middle 20 mm in from the outside of its side: four up the
 * front, four along the top, the floor and the glass side, four up the
 * board's side, two up the back. Four in a row is the most real towers offer
 * on a side. orchestratorgb/map/kinds.py has the same numbers for the map, and
 * tests/test_machine.py holds the two alike.
 *
 * createCasePlain returns {root, glass, markings}: the pane's material for
 * whoever lights the room it reflects, and no markings. Five meshes.
 * Pure geometry: no DOM, network, storage or hardware access.
 */
import { mergeGeometries, perforation } from './case-model.js';

// ---- its size and its places --------------------------------------------------
export const CASE_PLAIN_DIMENSIONS = Object.freeze({length: 550, width: 248, height: 600});
// The box: its back face, front face, underside (on the feet) and top, and its half width.
export const CASE_PLAIN_BODY = Object.freeze({rear: -275, front: 275, bottom: 20, top: 600, half: 124});
const {rear: REAR, front: FRONT, bottom: FLOOR, top: TOP, half: HALF} = CASE_PLAIN_BODY;
// From one place to the next in a row, and from a fan's middle to the outside of its side.
export const PLAIN_STEP = 120, PLAIN_INSET = 20;
// A row of `n` places about `centre`, the first the highest or the nearest the front.
const row = (n, centre, at) => Object.freeze(Array.from({length: n}, (_, i) => Object.freeze(at(centre + ((n - 1) / 2 - i) * PLAIN_STEP))));
// Every place for a fan, by its side: which way is out of the case there, and
// each fan's middle in order (front-1 the top one, top-1 the one nearest the
// front, and so on: the names kinds.py gives them). The glass side's row is
// low on the pane; the board's side is a column beside the board at its front
// end, behind the tray's plane, as the 7000D's; the back's two stand beside
// the board, toward the glass.
export const CASE_PLAIN_MOUNTS = Object.freeze({
  front: Object.freeze({facing: Object.freeze([1, 0, 0]), fans: row(4, 310, y => [FRONT - PLAIN_INSET, y, 0])}),
  top: Object.freeze({facing: Object.freeze([0, 1, 0]), fans: row(4, 0, x => [x, TOP - PLAIN_INSET, 0])}),
  rear: Object.freeze({facing: Object.freeze([-1, 0, 0]), fans: row(2, 370, y => [REAR + PLAIN_INSET, y, 30])}),
  bottom: Object.freeze({facing: Object.freeze([0, -1, 0]), fans: row(4, 0, x => [x, FLOOR + PLAIN_INSET, 0])}),
  glass: Object.freeze({facing: Object.freeze([0, 0, 1]), fans: row(4, 0, x => [x, 130, HALF - PLAIN_INSET])}),
  tray: Object.freeze({facing: Object.freeze([0, 0, -1]), fans: row(4, 310, y => [150, y, -HALF + PLAIN_INSET])}),
});
// A cooler's head on the board and its screen cap on that, both looking at the glass.
export const CASE_PLAIN_COOLER = Object.freeze({facing: Object.freeze([0, 0, 1]), cpu: Object.freeze([-110, 390, -11]), 'cpu-cap': Object.freeze([-110, 390, 4])});
// The pane: its run along the case and up it, its outer face and its thickness.
export const GLASS_PLAIN = Object.freeze({x: Object.freeze([REAR, FRONT]), y: Object.freeze([FLOOR, TOP]), outer: HALF, thickness: 4});
// The plate the board would be on: its face, and its run along the case and up
// it. It ends short of the board's side fans, which show past it from the glass.
export const TRAY_PLAIN = Object.freeze({face: -85, x: Object.freeze([REAR + 14, 62]), y: Object.freeze([FLOOR + 14, TOP - 14])});
// The far side's holed field, over the board's side fans: its run along the case and up it.
export const VENT_PLAIN = Object.freeze({x: Object.freeze([78, 222]), y: Object.freeze([58, 562])});
// The frame's square section, and the holed steel: round holes of this size on
// a three-cornered grid of this pitch, about half of it open.
const BAR = 14, HOLE = Object.freeze({pitch: 6, radius: 2.2});

// One tile of the holes as a distance field, in pitches: a hole at each corner
// of the tile and one in its middle (the tile is one pitch wide, √3 high).
function holeDistance(u, v) {
  let d = Infinity;
  for (const [cu, cv] of [[0, 0], [1, 0], [.5, Math.sqrt(3) / 2], [0, Math.sqrt(3)], [1, Math.sqrt(3)]]) d = Math.min(d, Math.hypot(u - cu, v - cv));
  return d - HOLE.radius / HOLE.pitch;
}

// ---- the case -------------------------------------------------------------------
export function createCasePlain(T, {anisotropy = 4} = {}) {
  const root = new T.Group(); root.name = 'A plain case';
  root.userData = {units: 'mm', dimensions: CASE_PLAIN_DIMENSIONS, accuracy: 'No real case: a box with a place for a fan on every side'};
  // Smooth satin black steel, as every case here: no grain, a soft sheen.
  const SATIN = {roughness: .36, metalness: .55};
  const coat = new T.MeshStandardMaterial({color: 0x15171a, ...SATIN});
  const inner = new T.MeshStandardMaterial({color: 0x101215, ...SATIN, side: T.DoubleSide});
  const rubber = new T.MeshStandardMaterial({color: 0x070809, roughness: .95});
  const holes = perforation(T, {pitch: HOLE.pitch, period: Math.sqrt(3), res: 64, anisotropy, distance: holeDistance});
  const holed = new T.MeshStandardMaterial({color: 0x15171a, roughness: .5, metalness: .3, alphaMap: holes.alpha, alphaTest: .5, alphaToCoverage: true, side: T.DoubleSide});
  // The pane: clear glass, as the 7000D's (case-7000d.js says how its light is
  // worked out): what its near face reflects grows at a glancing angle, the
  // rest of the light goes through, and its reflections lie over the inside.
  const glass = new T.MeshStandardMaterial({color: 0x101010, roughness: .03, metalness: 0, transparent: true, opacity: .06,
    premultipliedAlpha: true, depthWrite: false, side: T.DoubleSide, envMapIntensity: .62});
  glass.onBeforeCompile = shader => {
    shader.fragmentShader = shader.fragmentShader.replace('#include <opaque_fragment>', `
float glassF = .04 + .96 * pow( 1. - saturate( dot( normal, geometryViewDir ) ), 5. );
float glassThrough = ( 1. - diffuseColor.a ) * ( 1. - glassF );
gl_FragColor = vec4( totalDiffuse * diffuseColor.a + totalSpecular, 1. - glassThrough );`)
      .replace('#include <premultiplied_alpha_fragment>', '');
  };

  // Parts are gathered by material and become one mesh each.
  const batches = new Map();
  const put = (material, geometry, position = [0, 0, 0]) => {
    if (!batches.has(material)) batches.set(material, []);
    batches.get(material).push({geometry, matrix: new T.Matrix4().makeTranslation(...position)});
  };
  const box = (material, [x0, x1], [y0, y1], [z0, z1]) => put(material, new T.BoxGeometry(x1 - x0, y1 - y0, z1 - z0), [(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2]);
  // A sheet of holed steel across one of the frame's openings: `axis` is the
  // way it faces, `at` where it is along that, `a` and `b` its runs along the
  // two other axes. Its holes are the same size wherever it is.
  function holedSheet(axis, at, a, b) {
    const w = a[1] - a[0], h = b[1] - b[0], g = new T.PlaneGeometry(w, h), uv = g.attributes.uv;
    for (let i = 0; i < uv.count; i++) uv.setXY(i, uv.getX(i) * w / holes.tile[0], uv.getY(i) * h / holes.tile[1]);
    const mid = [(a[0] + a[1]) / 2, (b[0] + b[1]) / 2];
    if (axis === 'x') put(holed, g.rotateY(Math.PI / 2), [at, mid[1], -mid[0]]);
    else if (axis === 'y') put(holed, g.rotateX(-Math.PI / 2), [mid[0], at, -mid[1]]);
    else put(holed, g, [mid[0], mid[1], at]);
  }

  // ---- the frame: four posts, and four bars round the top and round the floor ----
  // The pane lies on its glass-side face, a hair off it.
  const PANE_IN = GLASS_PLAIN.outer - GLASS_PLAIN.thickness, NEAR = PANE_IN - .2;
  const ENDS = [[REAR, REAR + BAR], [FRONT - BAR, FRONT]], SIDES = [[-HALF, -HALF + BAR], [NEAR - BAR, NEAR]], LEVELS = [[FLOOR, FLOOR + BAR], [TOP - BAR, TOP]];
  for (const x of ENDS) for (const z of SIDES) box(coat, x, [FLOOR, TOP], z);
  for (const y of LEVELS) for (const z of SIDES) box(coat, [REAR + BAR, FRONT - BAR], y, z);
  for (const x of ENDS) for (const y of LEVELS) box(coat, x, y, [-HALF + BAR, NEAR - BAR]);
  // ---- its sides: holed steel where air goes, a plain sheet on the far side ---------
  const ALONG = [REAR + BAR, FRONT - BAR], UP = [FLOOR + BAR, TOP - BAR], ACROSS = [-HALF + BAR, NEAR - BAR];
  holedSheet('x', FRONT - 2, [-ACROSS[1], -ACROSS[0]], UP); holedSheet('x', REAR + 2, [-ACROSS[1], -ACROSS[0]], UP);
  holedSheet('y', TOP - 2, ALONG, [-ACROSS[1], -ACROSS[0]]); holedSheet('y', FLOOR + 2, ALONG, [-ACROSS[1], -ACROSS[0]]);
  // The far side: a plain sheet, holed where the board's side fans blow through it.
  {
    const [x0, x1] = VENT_PLAIN.x, [y0, y1] = VENT_PLAIN.y, sheet = [-HALF + 1, -HALF + 2.5];
    box(inner, [ALONG[0], x0], UP, sheet); box(inner, [x1, ALONG[1]], UP, sheet);
    box(inner, [x0, x1], [UP[0], y0], sheet); box(inner, [x0, x1], [y1, UP[1]], sheet);
    holedSheet('z', -HALF + 2, VENT_PLAIN.x, VENT_PLAIN.y);
  }
  // ---- inside: the plate the board would be on ---------------------------------------
  box(inner, TRAY_PLAIN.x, TRAY_PLAIN.y, [TRAY_PLAIN.face - 1.5, TRAY_PLAIN.face]);
  // ---- the pane, the whole glass side, and its polished edge all round ---------------
  {
    const [x0, x1] = GLASS_PLAIN.x, [y0, y1] = GLASS_PLAIN.y, OUT = GLASS_PLAIN.outer;
    put(glass, new T.PlaneGeometry(x1 - x0, y1 - y0), [(x0 + x1) / 2, (y0 + y1) / 2, OUT]);
    const loop = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], p = [];
    loop.forEach(([ax, ay], i) => {
      const [bx, by] = loop[(i + 1) % loop.length];
      p.push(ax, ay, PANE_IN, bx, by, PANE_IN, bx, by, OUT, ax, ay, PANE_IN, bx, by, OUT, ax, ay, OUT);
    });
    const edge = new T.BufferGeometry();
    edge.setAttribute('position', new T.Float32BufferAttribute(p, 3));
    edge.setAttribute('uv', new T.Float32BufferAttribute(new Float32Array(p.length / 3 * 2), 2));
    edge.computeVertexNormals();
    put(glass, edge);
  }
  // ---- four feet -----------------------------------------------------------------
  for (const x of [REAR + 46, FRONT - 46]) for (const z of [-HALF + 30, HALF - 30]) put(rubber, new T.CylinderGeometry(15, 13, FLOOR, 24), [x, FLOOR / 2, z]);

  const named = new Map([[coat, 'Frame'], [inner, 'Far side and tray'], [rubber, 'Feet'], [holed, 'Holed steel'], [glass, 'Clear glass']]);
  for (const [material, parts] of batches) {
    const mesh = new T.Mesh(mergeGeometries(T, parts), material);
    mesh.castShadow = !material.transparent; mesh.receiveShadow = true;
    mesh.name = `Plain case · ${named.get(material)}`;
    if (material === glass) mesh.renderOrder = 2;
    root.add(mesh);
  }
  return {root, glass, markings: []};
}
