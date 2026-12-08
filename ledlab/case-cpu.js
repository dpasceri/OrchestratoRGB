/**
 * An AMD Ryzen 9 5900XT in the board's AM4 socket: the green
 * 40 × 40 mm substrate, its pin 1 triangle, and the nickel lid with its
 * laser marking. Units: case millimeters (+X front, +Y up, +Z glass side),
 * as case-model.js.
 *
 * Sources: ComputerBase's straight-on photograph of a Ryzen 9 5900X (the
 * same AM4 package and lid), measured at 13.6 px/mm across the 38 mm lid:
 * its corners' 3.4 mm radius, the model line along its top, AMD's wordmark (the
 * outlines traced for the PowerColor card, case-gpu-powercolor.js), RYZEN
 * traced letter by letter, the code square and the part number beside it.
 * The model line and the part number are the 5900XT's (AMD's 100-000001581).
 * The lot and serial lines are not drawn, and the code square's pattern is a
 * stand-in. The package's 3.7 mm height is a published estimate. The text
 * reads upright, the pin 1 triangle at the lower left, as AM4 seats it.
 * The cooler is not drawn. Pure geometry: no DOM, network or hardware access.
 */
import { mergeGeometries, roundedRectShape } from './case-model.js';
import { boardPoint } from './case-board.js';
import { AMD_LOGO } from './case-gpu-powercolor.js';

export const CPU_DIMENSIONS = Object.freeze({substrate: 40, lid: 38, height: 3.7});
// What its tap card says it is.
export const CPU_INFO = Object.freeze({
  model: 'AMD Ryzen 9 5900XT',
  kind: 'Processor · AMD',
  about: 'AMD\'s Zen 3 processor: 16 cores and 32 threads, up to 4.8 GHz.',
});
// The socket's centre in board millimeters (case-board.js), and the top of its pin field.
const CENTRE = [145, 96], SEAT = 5.7;
// Up from the socket: the substrate, the lid's body, its bevelled top.
const SUBSTRATE = 1, LID = 2.5, TOP = .2, MARK = .02;
// On the lid in millimeters from its top-left corner (u right, v down): the
// model line, AMD's wordmark, RYZEN, the code square and the part number.
const TITLE = {u: [5.7, 26.9], v: 3.7, em: 2.6}, PART = {u: [16.2, 27.4], v: 25.2, em: 1.9};
const LOGO = {u: [7.6, 14.2], top: 10.6}, CODE = {u: [7.1, 13.1], v: [24.7, 31], cells: 18};
// RYZEN on the photograph, in its own pixels (x right, y down), and where
// that box falls on the lid.
const RYZEN = [
  [[35, 28], [232, 28], [262, 44], [270, 72], [270, 150], [258, 180], [232, 195], [35, 195], [35, 140], [212, 140], [212, 90], [35, 90]],
  [[35, 140], [95, 140], [95, 295], [35, 295]],
  [[165, 195], [232, 195], [268, 295], [200, 295]],
  [[300, 28], [370, 28], [414, 120], [458, 28], [528, 28], [445, 190], [445, 295], [385, 295], [385, 190]],
  [[575, 28], [800, 28], [800, 88], [658, 235], [800, 235], [800, 295], [575, 295], [575, 235], [715, 88], [575, 88]],
  [[855, 28], [1075, 28], [1075, 85], [855, 85]],
  [[855, 135], [1075, 135], [1075, 190], [912, 190], [912, 238], [1075, 238], [1075, 295], [855, 295]],
  [[1135, 28], [1200, 28], [1305, 215], [1305, 28], [1365, 28], [1365, 295], [1300, 295], [1195, 108], [1195, 295], [1135, 295]],
];
const RYZEN_BOX = {x: [35, 1365], y: [28, 295], u: [7.5, 31.9], v: [13.65, 18.68]};

// Its card's status, from the stream's `cpu` reading: its temperature now.
export function cpuStatus(reading) {
  const where = 'In the AM4 socket';
  if (!Number.isFinite(reading?.temperature_c)) return {state: 'unknown', text: 'Checking', where: reading ? 'Its temperature is not available' : where};
  return {state: 'connected', text: `${Math.round(reading.temperature_c)} °C now`, where};
}

export function createCaseCpu(T) {
  const root = new T.Group(); root.name = 'AMD Ryzen 9 5900XT';
  root.userData = {units: 'mm', device: 'cpu'};
  const markings = [], batches = new Map();
  const material = (name, options) => {const m = new T.MeshStandardMaterial(options); m.name = name; return m;};
  const substrate = material('Substrate', {color: 0x1d4a3e, roughness: .6, metalness: .1});
  const lid = material('Nickel lid', {color: 0xc2c4c4, roughness: .45, metalness: .85});
  const laser = material('Laser marking', {color: 0x55595d, roughness: .75, metalness: .4});
  const gold = material('Gold', {color: 0xc89b3c, roughness: .28, metalness: 1});
  const put = (m, geometry, matrix) => {if (!batches.has(m)) batches.set(m, []); batches.get(m).push({geometry, matrix});};
  const [cu, cv] = CENTRE, half = CPU_DIMENSIONS.lid / 2, u0 = cu - half, v0 = cv - half;
  // A board-millimeter outline [[u, v], …] standing from h0 to h1 above the socket's seat.
  const outline = (points, s = new T.Shape()) => {points.forEach(([u, v], i) => {const [x, y] = boardPoint(u, v); i ? s.lineTo(x, y) : s.moveTo(x, y);}); s.closePath(); return s;};
  const at = h => new T.Matrix4().makeTranslation(0, 0, boardPoint(0, 0, SEAT + h)[2]);
  const slab = (m, shape, h0, h1) => put(m, new T.ExtrudeGeometry(shape, {depth: h1 - h0, bevelEnabled: false, curveSegments: 6}), at(h0));
  const flat = (m, shapes, h) => put(m, new T.ShapeGeometry(shapes), at(h));
  const square = (size, r) => {const [x, y] = boardPoint(cu, cv); return roundedRectShape(T, new T.Shape(), x, y, size, size, r);};

  slab(substrate, square(CPU_DIMENSIONS.substrate, .4), 0, SUBSTRATE);
  // Pin 1's gold triangle in the substrate's lower-left corner.
  const c = cu - CPU_DIMENSIONS.substrate / 2 + .5, d = cv + CPU_DIMENSIONS.substrate / 2 - .5;
  flat(gold, outline([[c, d], [c + 2, d], [c, d - 2]]), SUBSTRATE + MARK);
  slab(lid, square(CPU_DIMENSIONS.lid, 3.4), SUBSTRATE, SUBSTRATE + LID);
  slab(lid, square(CPU_DIMENSIONS.lid - .8, 3), SUBSTRATE + LID, SUBSTRATE + LID + TOP);
  const face = SUBSTRATE + LID + TOP + MARK;

  // AMD's wordmark, scaled from its outlines (x right, y up) into its box.
  const points = AMD_LOGO.flat(2), xs = points.map(p => p[0]), ys = points.map(p => p[1]);
  const x0 = Math.min(...xs), y1 = Math.max(...ys), k = (LOGO.u[1] - LOGO.u[0]) / (Math.max(...xs) - x0);
  const logo = ([x, y]) => [u0 + LOGO.u[0] + (x - x0) * k, v0 + LOGO.top + (y1 - y) * k];
  flat(laser, AMD_LOGO.map(([outer, ...holes]) => {
    const s = outline(outer.map(logo));
    for (const h of holes) s.holes.push(outline(h.map(logo), new T.Path()));
    return s;
  }), face);
  // RYZEN, from the photograph's pixels into its box on the lid.
  const {x: [px0, px1], y: [py0, py1], u: [ru0, ru1], v: [rv0, rv1]} = RYZEN_BOX;
  const ryzen = ([x, y]) => [u0 + ru0 + (x - px0) / (px1 - px0) * (ru1 - ru0), v0 + rv0 + (y - py0) / (py1 - py0) * (rv1 - rv0)];
  flat(laser, RYZEN.map(letter => outline(letter.map(ryzen))), face);
  // The code square: a solid L along its left and bottom, a dotted edge
  // along its top and right, a fixed stand-in pattern inside.
  {
    const n = CODE.cells, cell = (CODE.u[1] - CODE.u[0]) / n, squares = [];
    let seed = 5900;
    const next = () => (seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648;
    for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) {
      const on = i === 0 || j === n - 1 ? true : j === 0 ? i % 2 === 0 : i === n - 1 ? j % 2 === 1 : next() < .5;
      if (!on) continue;
      const a = u0 + CODE.u[0] + i * cell, b = v0 + CODE.v[0] + j * cell;
      squares.push(outline([[a, b], [a + cell, b], [a + cell, b + cell], [a, b + cell]]));
    }
    flat(laser, squares, face);
  }
  const mark = (label, {u, v, em}, font) => markings.push({parent: root, label, width: u[1] - u[0], height: em, position: boardPoint(u0 + (u[0] + u[1]) / 2, v0 + v, SEAT + face + MARK), rotation: [0, 0, 0], color: '#55595d', font});
  mark('AMD Ryzen 9 5900XT', TITLE, 'italic 800 64px system-ui,sans-serif');
  mark('100-000001581', PART, '600 64px ui-monospace,monospace');

  for (const [m, parts] of batches) {
    const mesh = new T.Mesh(mergeGeometries(T, parts), m);
    mesh.name = `Ryzen 9 5900XT · ${m.name}`; mesh.castShadow = m === lid || m === substrate; mesh.receiveShadow = true;
    root.add(mesh);
  }
  return {root, markings};
}
