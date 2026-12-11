/**
 * The ASUS Turbo Radeon AI PRO R9700 32GB (TURBO-AI-PRO-R9700-32G), a
 * two-slot blower card, in its card frame (case-gpus.js): x along the card
 * from the shroud's bracket end, y up from the PCB's mid-plane (the backplate
 * up, the blower's face down), z up from the gold fingers' edge. Millimeters.
 *
 * Sources: ASUS's product gallery, 2400 px renders, each scaled from the
 * card's 266.7 × 111.1 × 40 mm (or from the fingers' run). Traced from the
 * straight-on fan side (7.96 px/mm): the face's raised band along the top
 * and bottom, the 18 ribs over a diagonal on the bracket end, the fan housing
 * with its 32 grooves, the chamfer down its top and round its far end, the
 * opening and the impeller's 40 blades, the hub badge's rings and logo, the
 * PCB's tabs and notches and the fingers. From the straight-on top edge
 * (8.1 px/mm): the seam along the backplate side, the ASUS panel, the two
 * panels and the narrow one between them, RADEON and the corner screw; both
 * logos are traced outlines of that photograph. From the straight-on
 * backplate (7.79 px/mm): its edges, the two fine-ribbed fields, the GPU's
 * plate and spring screws, every small screw and hole, and the intake's four
 * openings between the arms round the fan. From the straight-on bracket (16.6 px/mm,
 * stainless, ports on the PCB's slot): three DisplayPorts and an HDMI port,
 * nine vents over the heatsink's fins, eight screws, the tongues and the fold
 * along the shroud side. It ends flat at its top, z 106.4: the real one folds
 * a screw tab outward there, where the case's PCI carrier and screw rail
 * stand, so the tab is left off (as on the PowerColor card). The far end's
 * 12V-2x6 socket in its pocket and the three threaded holes come from the
 * angled end photographs: placed to about 2 mm. Every photograph is placed
 * with x 0 at the shroud's end and the far end at 266.7; the fingers then
 * fall 44.9 mm from the shroud's end, as the frame has them.
 *
 * Estimates: relief depths (the ribs and grooves, 0.5–0.6 mm), the depth of
 * the impeller's blades and its hub behind the badge, the fan motor's board
 * seen through the intake, how far the PCB runs under the shroud, and the
 * 6 mm the fins and the ports sit back from the shroud's end behind the bracket.
 * Pure geometry: no DOM, network or hardware access.
 */
import { mergeGeometries } from './case-model.js';

const LENGTH = 266.7, HEIGHT = 111.1;
// The bracket's outer face (case-gpus.js CARD_FRAME.bracket) and its steel;
// behind it the fins and the ports' backs sit SINK into the shroud's end.
const BRACKET = -1.8, STEEL = .8, INNER = BRACKET + STEEL, SINK = 6;
// The shroud: its face (the raised band and the ribs' tops), the panel
// between the bands, its back edge on the top face (the seam beside the
// backplate) and its bottom edge; the bands' steps on the face.
const FACE = -36.5, PANEL = -35.9, BACK = -1.85, BOTTOM = 13, BANDS = [18.3, 105.2];
// The fan housing from x 151.9: its land face, the grooves' floor, and the
// grooves themselves (centres down from the top, 2.795 mm apart, 0.45 wide).
const FAN_X = 151.9, LAND = -35.9, FLOOR = -35.4, GROOVES = {top: 104.94, pitch: 2.795, count: 32, width: .45};
// The chamfer along the housing's top and the one round its far end: both
// start 6.8 mm behind the land face, the top's at z 98.3 behind a slanted
// wall at x 172.4–176.9, the end's at x 253.8.
const CHAMFER = {depth: 6.8, z: 98.3, wall: [172.4, 176.9], x: 253.8};
// The fan: its centre (the front and back photographs agree to 0.5 mm), the
// opening and the lip round it, and the impeller.
const FAN = {x: 217.1, z: 60.15, opening: 35.2, lip: 36, blades: 40, inner: 27, outer: 33.7, hub: 19.2};
// The 18 ribs on the bracket end: from x 2.35, ending on a diagonal.
const RIBS = {count: 18, top: 101.17, pitch: 4.568, height: 1.5, x: 2.35, end: 29.4, step: 2.121, slant: .462};
// The PCB, the backplate (its plate and its raised GPU plate) and where both
// start at the bracket end (the backplate photograph: the PCB's copper edge
// at 1.4, the backplate's at 2).
const PCB = .8, PLATE = [1.9, 3.3], RAISED = 3.5, PCB_X = 1.4, PCB_END = 180, BACKPLATE_X = 2;

// ASUS's wordmark and the RADEON lettering, traced from the top-edge
// photograph: glyph outlines (and their holes) in half pixels, y up, each
// from its own box's lower left. The wordmark's box is 500 × 102, RADEON's 818 × 116.
const ASUS_LOGO = {w: 500, h: 102, glyphs: [[[48,73,8,13,3,3,1,1,1,-1,32,-1,55,33,58,39,64,46,77,69,72,71]],[[205,103,145,102,132,94,124,83,123,83,123,101,121,102,71,102,65,99,64,97,62,96,51,79,50,75,245,75,247,77,247,87,246,101,245,102]],[[253,73,251,71,251,41,248,41,247,45,240,53,229,58,125,66,126,59,129,54,138,46,148,42,223,36,225,33,224,27,215,25,123,26,122,66,120,67,95,68,94,10,95,-1,98,-2,226,-2,233,0,235,2,240,4,249,15,251,21,258,8,265,2,276,-2,348,-2,358,2,363,6,367,10,371,17,372,17,372,-2,477,-2,487,3,495,10,501,25,500,38,496,45,490,52,480,57,405,62,403,63,371,63,364,65,345,66,343,65,343,32,340,26,335,24,320,25,288,25,283,26,280,29,279,70]],[[253,102,251,101,251,75,253,74,278,75,279,77,279,100,277,102]],[[457,103,439,101,397,102,383,96,378,91,373,83,371,84,371,101,345,101,343,100,343,89,343,75,349,74,499,74,502,77,501,96,499,102]]]};
const RADEON_LOGO = {w: 818, h: 116, glyphs: [[[12,115,0,113,-1,101,1,92,87,92,90,90,90,70,17,70,1,69,-1,57,0,2,3,1,21,1,23,7,22,39,23,45,45,47,64,46,66,44,74,27,91,1,115,1,114,5,109,15,93,43,93,46,101,48,107,52,113,63,114,96,107,108,102,112,92,115]],[[183,114,181,113,172,94,159,62,148,39,142,23,140,21,133,1,134,0,155,0,160,6,166,22,192,23,217,23,220,20,221,15,228,0,251,0,252,4,250,9,246,15,244,24,238,34,238,38,224,67,222,75,220,77,216,89,212,95,206,111,204,114],[193,80,205,54,206,47,179,46,178,50,180,51,186,68]],[[277,114,275,113,274,108,274,92,276,91,357,91,365,89,365,30,365,25,360,23,299,23,298,66,294,69,277,69,274,67,275,1,291,-1,368,-1,377,2,386,11,389,23,389,93,388,99,385,104,376,111,367,114]],[[457,114,420,113,419,111,418,93,421,90,531,89,533,91,533,110,531,113]],[[421,68,418,66,419,0,433,-1,492,-1,496,-2,507,-1,527,-2,532,-1,533,19,531,22,461,22,442,23,442,44,531,44,533,45,532,67]],[[591,113,578,112,574,110,567,103,563,95,562,19,566,9,575,0,585,-2,656,-2,667,3,674,11,677,22,677,89,676,97,672,104,665,110,655,113],[591,90,641,90,651,89,653,88,653,43,652,22,587,22,586,23,586,88]],[[710,113,706,111,706,-1,728,-2,729,0,730,74,732,74,744,59,748,56,754,47,767,33,768,31,782,14,786,11,794,0,799,-3,819,-2,821,19,820,112,798,112,797,111,797,48,797,37,795,36,730,112]]]};

// The top face's panels as [x0, x1, y0, y1, corner]: the two broad ones, the
// narrow one between them (a double outline), and the groove lines of the
// ASUS and RADEON panels.
const TOP_PANELS = [[36.2, 86.3, -32.8, -2.7, 1.5], [86.7, 97.4, -32.6, -2.9, 1.2], [87.6, 96.5, -31.7, -3.8, .8], [97.7, 147.4, -32.8, -2.7, 1.5]];
const TOP_LINES = [[0, 35.8, -2.7], [0, 35.8, -32.8], [147.9, 258.5, -2.7], [147.4, 174.5, -32.8]];
// The backplate: its two fine-ribbed fields [x0, x1, z0, z1] (ribs along x,
// 0.95 mm apart), the GPU's raised plate, its screws [x, z] (black, the
// spring screws round the GPU and the two silver ones at the far end) and the
// two eyelets.
const FIELDS = [[6.2, 55, 25.4, 97.3], [129.6, 176.1, 25.4, 96.8]];
const GPU_PLATE = [[58.2, 31.1], [126.4, 31.1], [126.4, 71.9], [107.9, 71.9], [107.9, 85.6], [75.8, 85.6], [75.8, 71.9], [58.2, 71.9]];
const BLACK_SCREWS = [[29.9, 16.3], [92.4, 16.3], [175.2, 16], [10.6, 106.2], [92.4, 106.2], [154.5, 105.6], [227.2, 41.45], [195.2, 60.65], [227.8, 78.65]];
const SPRING_SCREWS = [[64.7, 20.3], [118.4, 20.3], [64.7, 76], [118.4, 76]], END_SCREWS = [[262.3, 26.2], [262.3, 73.6]];
const EYELETS = [[187.7, 89.1], [207.3, 100]], DIMPLES = [[51.8, 105.6], [123.7, 105.6]];
// The intake round the fan, four openings between the arms: each an arc of
// the 34.3 mm circle [from, to] in degrees (x–z plane), closed by the arm's
// edge back to its start, [dx, dz] from the fan's centre.
const INTAKE = {r: 34.3, openings: [
  {arc: [-170.1, -72.4], edge: [[-.4, -23.2], [-14.1, -15], [-26.1, -9.5]]},
  {arc: [-53.9, 51.6], edge: [[16.9, 14.4], [15.7, .5], [15.7, -13.2]]},
  {arc: [68.6, 108.5], edge: [[-3.2, 18]]},
  {arc: [131.1, 168.4], edge: [[-14.6, 12.1]]},
]};
// The bracket: its top, the tongues' tips and the fold along the shroud
// side, from z −3.5 to 97.7. Ports (y on the PCB side, z): three
// DisplayPorts (the corner nearest the PCB and top cut) and the HDMI port
// below them. Vents [y0, z0, z1], all to y −31.9: the broad ones beside the
// ports, the short ones beside the screws.
const TOP = 106.4, TIP = -16, FOLD = [-3.5, 97.7];
const PORTS = [[77.3, 94.2], [56.2, 73.1], [35.1, 52]].map(z => ({kind: 'dp', y: [-5.5, .37], z})).concat({kind: 'hdmi', y: [-5.5, .25], z: [15, 30.3]});
// The same ports as sockets for a cable, in the card's frame: the middle of
// each opening on the bracket's outer face, from the one nearest the glass to
// the one nearest the board.
export const DISPLAY_SOCKETS = Object.freeze(PORTS.map(p => Object.freeze({kind: p.kind === 'dp' ? 'DP' : 'HDMI-A',
  position: Object.freeze([BRACKET, (p.y[0] + p.y[1]) / 2, (p.z[0] + p.z[1]) / 2])})));
const VENTS = [[-8.25, 89.6, 95.6], [-14.15, 81.5, 87.7], [-8.25, 70.5, 79.7], [-14.15, 60.3, 68.6], [-8.25, 49.3, 58.6], [-14.15, 39.2, 47.4], [-8.25, 28.2, 37.5]];
// The last vent, an L round the screw below it: [y, z] corners.
const LAST_VENT = [[-13.8, 26.3], [-31, 26.3], [-31, 21.2], [-27.3, 21.2], [-27.3, 14.2], [-8.4, 14.2], [-8.4, 21.2], [-13.8, 21.2]];
const BRACKET_SCREWS = [[-10.4, 85.9], [-10.4, 64.5], [-10.4, 43.5], [-10.4, 22.6], [-10.7, 100.7], [-26, 100.7], [-3.9, 8.9], [-30, 16.9]];
// The far end: the power socket's pocket [y0, y1, z0, z1] and its 2 × 6
// pins at 3 mm, and the three threaded holes (y, z).
const POWER = {pocket: [-16, -4.5, 83, 106.2], pins: {y: [-11.2, -8.2], z: 94.6, pitch: 3}}, THREADS = {y: -4, z: [76.4, 48.7, 21.1]};

const X = [1, 0, 0], Y = [0, 1, 0], Z = [0, 0, 1], neg = v => v.map(n => -n);
// Planes for flat and extruded shapes: which way they face, how a point's
// two in-plane coordinates map to the shape's, and its third coordinate's sign.
const PLANES = {
  front: {U: X, V: Z, map: ([x, z]) => [x, z], sign: -1},          // x–z, facing −y
  back: {U: X, V: neg(Z), map: ([x, z]) => [x, -z], sign: 1},     // x–z, facing +y
  top: {U: X, V: Y, map: ([x, y]) => [x, y], sign: 1},             // x–y, facing +z
  end: {U: Y, V: Z, map: ([y, z]) => [y, z], sign: 1},             // y–z, facing +x
  rear: {U: neg(Y), V: Z, map: ([y, z]) => [-y, z], sign: -1},     // y–z, facing −x
};
const arcPoints = (cx, cy, r, a0, a1, n) => Array.from({length: n + 1}, (_, i) => {const a = a0 + (a1 - a0) * i / n; return [cx + r * Math.cos(a), cy + r * Math.sin(a)];});
const circlePoints = (cx, cy, r, n = 24) => arcPoints(cx, cy, r, 0, Math.PI * 2, n).slice(0, -1);
// A traced logo's glyphs as loops of points, fitted to a width round a centre.
const glyphs = (data, [cu, cv], width) => data.glyphs.map(glyph => glyph.map(l =>
  Array.from({length: l.length / 2}, (_, i) => [cu + (l[2 * i] - data.w / 2) * width / data.w, cv + (l[2 * i + 1] - data.h / 2) * width / data.w])));
function roundRect(x0, x1, y0, y1, r, n = 4) {
  r = Math.min(r, (x1 - x0) / 2, (y1 - y0) / 2);
  if (r <= 0) return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]];
  return [...arcPoints(x1 - r, y0 + r, r, -Math.PI / 2, 0, n), ...arcPoints(x1 - r, y1 - r, r, 0, Math.PI / 2, n),
    ...arcPoints(x0 + r, y1 - r, r, Math.PI / 2, Math.PI, n), ...arcPoints(x0 + r, y0 + r, r, Math.PI, Math.PI * 1.5, n)];
}
// A smooth run through points (Catmull–Rom), ends included.
function smooth(points, n = 4) {
  const out = [];
  for (let i = 0; i < points.length - 1; i++) {
    const p0 = points[Math.max(0, i - 1)], p1 = points[i], p2 = points[i + 1], p3 = points[Math.min(points.length - 1, i + 2)];
    for (let k = 0; k < n; k++) {
      const t = k / n, t2 = t * t, t3 = t2 * t;
      out.push([0, 1].map(j => .5 * (2 * p1[j] + (p2[j] - p0[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2 + (3 * p1[j] - p0[j] - 3 * p2[j] + p3[j]) * t3)));
    }
  }
  return [...out, points.at(-1)];
}

export function createTurboR9700(T) {
  const root = new T.Group(); root.name = 'ASUS Turbo Radeon AI PRO R9700 32GB';
  root.userData = {units: 'mm', accuracy: 'Traced from ASUS\'s straight-on renders; relief depths and hidden internals are estimates'};
  const material = (name, options) => {const m = new T.MeshStandardMaterial(options); m.name = name; return m;};
  const shroud = material('Die-cast shroud', {color: 0x1d2024, roughness: .45, metalness: .45});
  const backplate = material('Backplate', {color: 0xffffff, vertexColors: true, roughness: .55, metalness: .4});
  const steel = material('Stainless steel', {color: 0xa9b3bc, roughness: .32, metalness: .85});
  const gold = material('Gold', {color: 0xc89b3c, roughness: .28, metalness: 1});
  const dark = material('PCB and openings', {color: 0xffffff, vertexColors: true, roughness: .62, metalness: .05, envMapIntensity: .3});
  // What is printed or drawn on a face a hair off it (the lines, the openings
  // on the faces, the logos) is drawn with a polygon offset, as the other
  // models' decals are: from a phone's distance a hundredth or two of a
  // millimetre is one or two steps of the depth buffer (the corner screw's
  // head, 0.01 mm off the top face, broke up into specks of it). The offset
  // is in the buffer's steps only, with no share of the face's slope: a
  // screw's head stands 0.14 mm over the dark under it, and from the PC tab's
  // angle a slope share of two drew the dark over the head. Anything solid
  // stands 0.05 mm or more off a face.
  const decal = (name, options) => material(name, {...options, polygonOffset: true, polygonOffsetFactor: 0, polygonOffsetUnits: -2});
  const lines = decal('Lines and openings', {color: 0xffffff, vertexColors: true, roughness: .62, metalness: .05, envMapIntensity: .3});
  const print = decal('Print', {color: 0xd2d5d8, roughness: .45, metalness: .05});
  const lin = hex => new T.Color(hex).toArray();
  const VOID = lin(0x020203), BOARD = lin(0x111316), PLASTIC = lin(0x1b1c1f), GROOVE = lin(0x070809), MOTOR = lin(0x1b5e3c);
  // The backplate's black, and its fine-ribbed fields a shade lighter, as photographed.
  const PLATE_BLACK = lin(0x17191d), FIELD = lin(0x25282c), DEFAULT = new Map([[dark, VOID], [lines, VOID], [backplate, PLATE_BLACK]]);
  const batches = new Map(), put = (m, geometry, color = DEFAULT.get(m)) => {if (!batches.has(m)) batches.set(m, []); batches.get(m).push({geometry, color});};
  const shapeOf = (plane, outer, holes = []) => {
    const shape = new T.Shape(outer.map(p => new T.Vector2(...plane.map(p))));
    for (const h of holes) shape.holes.push(new T.Path(h.map(p => new T.Vector2(...plane.map(p)))));
    return shape;
  };
  const place = (g, plane, w) => {
    const W = new T.Vector3(...plane.U).cross(new T.Vector3(...plane.V));
    g.applyMatrix4(new T.Matrix4().makeBasis(new T.Vector3(...plane.U), new T.Vector3(...plane.V), W).setPosition(W.multiplyScalar(w)));
    return g;
  };
  // A shape extruded from c0 to c1 in its plane's third coordinate, with an
  // optional bevel round its edges so they catch the light.
  const slab = (m, plane, outer, holes, c0, c1, {bevel = 0, color} = {}) => {
    const p = PLANES[plane], [w0, w1] = [c0 * p.sign, c1 * p.sign].sort((a, b) => a - b);
    const g = new T.ExtrudeGeometry(shapeOf(p, outer, holes), {depth: w1 - w0 - 2 * bevel, bevelEnabled: bevel > 0, bevelThickness: bevel, bevelSize: bevel, bevelSegments: 1});
    put(m, place(g, p, w0 + bevel), color);
  };
  const flat = (m, plane, outer, holes, c, color) => {const p = PLANES[plane]; put(m, place(new T.ShapeGeometry(shapeOf(p, outer, holes)), p, c * p.sign), color);};
  const box = (m, [x0, x1], [y0, y1], [z0, z1], color) => {
    const g = new T.BoxGeometry(x1 - x0, y1 - y0, z1 - z0); g.translate((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2); put(m, g, color);
  };
  // A cylinder along x, y or z (r0 at the low end, r1 at the high end).
  const cylinder = (m, axis, [cx, cy, cz], r0, r1, length, n, color) => {
    const g = new T.CylinderGeometry(r1, r0, length, n);
    if (axis === 'x') g.rotateZ(-Math.PI / 2); else if (axis === 'z') g.rotateX(Math.PI / 2);
    g.translate(cx, cy, cz); put(m, g, color);
  };
  // Triangles from a list of [a, b, c] corner triples, flat-shaded.
  const triangles = (m, tris, color) => {
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(tris.flat(2), 3));
    g.computeVertexNormals(); put(m, g, color);
  };
  // A logo flat on a plane, fitted to a width and centred on a point of it.
  const logo = (m, plane, data, centre, width, c, color) => {for (const [outer, ...holes] of glyphs(data, centre, width)) flat(m, plane, outer, holes, c, color);};
  const fanHole = (r, n = 72) => circlePoints(FAN.x, FAN.z, r, n).reverse();

  // ---- the shroud, bracket end to the fan housing -----------------------------
  // Its section along x: the top face, the rounded top edge and the raised
  // band, the panel between the bands, the bottom band and edge.
  const section = [[BACK, HEIGHT], ...arcPoints(FACE + 3, HEIGHT - 3, 3, Math.PI / 2, Math.PI, 6), [FACE, BANDS[1]], [PANEL, BANDS[1]], [PANEL, BANDS[0]],
    [FACE, BANDS[0]], ...arcPoints(FACE + 2.5, BOTTOM + 2.5, 2.5, Math.PI, Math.PI * 1.5, 5), [BACK, BOTTOM]];
  slab(shroud, 'end', section, [], SINK, FAN_X);
  // Its first SINK millimeters are open behind the bracket: onto the fins
  // behind the vents, and a notch along the PCB side for the ports.
  slab(shroud, 'end', [...section, [BACK, 14.5], [-5.6, 14.5], [-5.6, 95], [BACK, 95]], [roundRect(-32.4, -7.8, 14, 97, .5)], 0, SINK);
  // The foot under the bracket end, below the face.
  slab(shroud, 'front', [[0, 4.4], ...arcPoints(12.8, 5.9, 1.5, -Math.PI / 2, 0, 3), [14.3, BOTTOM], [0, BOTTOM]], [], FACE, -2);
  for (let k = 0; k < RIBS.count; k++) {
    const zc = RIBS.top - k * RIBS.pitch, z0 = zc - RIBS.height / 2, z1 = zc + RIBS.height / 2, end = RIBS.end + k * RIBS.step;
    const rib = grow => [[end + grow, z0 - grow], [end - RIBS.height * RIBS.slant + grow, z1 + grow], ...arcPoints(RIBS.x + .75, zc, .75 + grow, Math.PI / 2, Math.PI * 1.5, 4)];
    slab(shroud, 'front', rib(0), [], FACE, PANEL, {bevel: .18});
    flat(lines, 'front', rib(.3), [], PANEL - .01, GROOVE);
  }
  // The bands' steps read as dark lines on the face.
  for (const z of BANDS) flat(lines, 'front', [[.2, z - .18], [FAN_X, z - .18], [FAN_X, z + .18], [.2, z + .18]], [], PANEL - .01, GROOVE);

  // ---- the fan housing ----------------------------------------------------------
  // Lofted back from the groove floor through the rounded bottom edge and the
  // two chamfers: each ring is its outline in x–z at a depth behind the land face.
  const ring = d => {
    const k = Math.min(1, d / CHAMFER.depth), top = d >= 3 ? HEIGHT : HEIGHT - 3 + Math.sqrt(9 - (3 - d) ** 2);
    const bottom = d >= 2.5 ? BOTTOM : BOTTOM + 2.5 - Math.sqrt(6.25 - (2.5 - d) ** 2);
    const zt = CHAMFER.z + (HEIGHT - CHAMFER.z) * k, xw = CHAMFER.wall[0] + (CHAMFER.wall[1] - CHAMFER.wall[0]) * k, xe = CHAMFER.x + (LENGTH - CHAMFER.x) * k;
    return [[FAN_X, bottom], [xe, bottom], [xe, zt], [xw, zt], [xw, top], [FAN_X, top]];
  };
  {
    const depths = [FLOOR - LAND, .8, 1.3, 2, 2.5, 3, 4.5, CHAMFER.depth], hole = fanHole(FAN.opening);
    const rings = depths.map(d => ({y: LAND + d, loops: [ring(d), hole]})), tris = [];
    const at = (y, [x, z]) => [x, y, z];
    for (let i = 0; i < rings.length - 1; i++) {
      const a = rings[i], b = rings[i + 1];
      a.loops.forEach((loop, l) => loop.forEach((p, j) => {
        const q = loop[(j + 1) % loop.length], p1 = b.loops[l][j], q1 = b.loops[l][(j + 1) % loop.length];
        tris.push([at(a.y, p), at(b.y, q1), at(a.y, q)], [at(a.y, p), at(b.y, p1), at(b.y, q1)]);
      }));
    }
    // The face: the floor between the lands, round the opening.
    const [outer, inner] = rings[0].loops, faces = T.ShapeUtils.triangulateShape(outer.map(p => new T.Vector2(...p)), [inner.map(p => new T.Vector2(...p))]), all = [...outer, ...inner];
    for (const [i, j, k] of faces) {
      const [a, b, c] = [all[i], all[j], all[k]], ccw = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) > 0;
      tris.push(ccw ? [at(FLOOR, a), at(FLOOR, b), at(FLOOR, c)] : [at(FLOOR, a), at(FLOOR, c), at(FLOOR, b)]);
    }
    triangles(shroud, tris);
    slab(shroud, 'front', [[FAN_X, BOTTOM], [LENGTH, BOTTOM], [LENGTH, HEIGHT], [FAN_X, HEIGHT]], [hole], LAND + CHAMFER.depth, BACK);
    // Past the PCB's end the housing closes the gap to the backplate's lip.
    slab(shroud, 'front', [[PCB_END, BOTTOM], [LENGTH, BOTTOM], [LENGTH, HEIGHT - 1.2], [PCB_END, HEIGHT - 1.2]], [hole], BACK, PLATE[0]);
    // The lip round the opening.
    slab(shroud, 'front', circlePoints(FAN.x, FAN.z, FAN.lip, 72), [hole], LAND - .05, FLOOR);
  }
  // The lands between the grooves, clear of the opening and the chamfers,
  // and their run on round the far end's chamfer.
  {
    const g = GROOVES, half = g.width / 2, bands = [[GROOVES.top + half, HEIGHT - 3]];
    for (let k = 0; k < g.count - 1; k++) bands.push([g.top - (k + 1) * g.pitch + half, g.top - k * g.pitch - half]);
    bands.push([15, g.top - (g.count - 1) * g.pitch - half]);
    // A run from x0 to x1 between z0 and z1, or (cut −1 or 1) the part of it
    // left or right of the lip round the opening.
    const chord = z => {const d = Math.abs(z - FAN.z); return d < FAN.lip ? Math.sqrt(FAN.lip ** 2 - d * d) : 0;};
    const segment = (x0, x1, z0, z1, cut) => !cut ? [[x0, z0], [x1, z0], [x1, z1], [x0, z1]]
      : cut < 0 ? [[x0, z0], [FAN.x - chord(z0), z0], [FAN.x - chord(z1), z1], [x0, z1]] : [[FAN.x + chord(z0), z0], [x1, z0], [x1, z1], [FAN.x + chord(z1), z1]];
    const land = (x0, x1, z0, z1, cut) => {if (x1 - x0 >= 1) slab(shroud, 'front', segment(x0, x1, z0, z1, cut), [], LAND, FLOOR, {bevel: .15});};
    // The grooves' floors, dark.
    for (let k = 0; k < g.count; k++) {
      const zc = g.top - k * g.pitch, x1 = zc > CHAMFER.z ? CHAMFER.wall[0] : CHAMFER.x;
      for (const cut of Math.abs(zc - FAN.z) < FAN.lip ? [-1, 1] : [0]) flat(lines, 'front', segment(FAN_X, x1, zc - half, zc + half, cut), [], FLOOR - .01, GROOVE);
    }
    const along = new T.Vector3(LENGTH - CHAMFER.x, CHAMFER.depth, 0).normalize(), out = new T.Vector3(along.y, -along.x, 0), run = Math.hypot(LENGTH - CHAMFER.x, CHAMFER.depth);
    for (const [z0, z1] of bands) {
      const x0 = FAN_X + .5, wall = CHAMFER.wall[0] - .2, end = CHAMFER.x - .2;
      if (z0 >= CHAMFER.z) land(x0, wall, z0, z1);
      else {
        const crosses = Math.abs((z0 + z1) / 2 - FAN.z) < FAN.lip + .1;
        if (z1 > CHAMFER.z) {land(x0, wall, z0, z1); land(wall, end, z0, CHAMFER.z);}
        else if (crosses) {land(x0, end, z0, z1, -1); land(x0, end, z0, z1, 1);}
        else land(x0, end, z0, z1);
      }
      // On the far end's chamfer, below where the top chamfer meets it.
      const start = Math.max(0, (z1 - CHAMFER.z) / (HEIGHT - CHAMFER.z)) * run + .3;
      if (z1 <= HEIGHT - 3.5 && start < run - 1) {
        const g2 = new T.ExtrudeGeometry(new T.Shape([new T.Vector2(-.5, z0), new T.Vector2(0, z0), new T.Vector2(0, z1), new T.Vector2(-.5, z1)]),
          {depth: run - start - .5, bevelEnabled: true, bevelThickness: .12, bevelSize: .12, bevelSegments: 1});
        const U = out.clone().negate();
        g2.applyMatrix4(new T.Matrix4().makeBasis(U, new T.Vector3(0, 0, 1), along).setPosition(new T.Vector3(CHAMFER.x, LAND, 0).addScaledVector(along, start)));
        put(shroud, g2);
      }
    }
  }
  // The well behind the opening, dark to the backplate.
  {
    const g = new T.CylinderGeometry(FAN.opening - .05, FAN.opening - .05, PLATE[0] - FLOOR, 72, 1, true).toNonIndexed(), p = g.attributes.position, n = g.attributes.normal;
    for (let i = 0; i < p.count; i += 3) for (const attr of [p, n]) {const a = [attr.getX(i + 1), attr.getY(i + 1), attr.getZ(i + 1)]; attr.setXYZ(i + 1, attr.getX(i + 2), attr.getY(i + 2), attr.getZ(i + 2)); attr.setXYZ(i + 2, ...a);}
    for (let i = 0; i < n.count; i++) n.setXYZ(i, -n.getX(i), -n.getY(i), -n.getZ(i));
    g.translate(FAN.x, (FLOOR + PLATE[0]) / 2, FAN.z); put(dark, g, VOID);
    // The fan motor's board, seen through the intake.
    cylinder(dark, 'y', [FAN.x, 1.2, FAN.z], 19, 19, .5, 36, MOTOR);
  }

  // ---- the top face's panels, logo, lettering and corner screw -------------------
  {
    const z = HEIGHT + .02;
    for (const [x0, x1, y0, y1, r] of TOP_PANELS) flat(lines, 'top', roundRect(x0, x1, y0, y1, r), [roundRect(x0 + .35, x1 - .35, y0 + .35, y1 - .35, Math.max(.2, r - .35))], z, GROOVE);
    for (const [x0, x1, y] of TOP_LINES) flat(lines, 'top', [[x0, y - .17], [x1, y - .17], [x1, y + .17], [x0, y + .17]], [], z, GROOVE);
    logo(print, 'top', ASUS_LOGO, [17.9, -17.45], 30.9, z + .01);
    logo(print, 'top', RADEON_LOGO, [216.4, -16.6], 50.5, z + .01);
    // The seam, which the corner screw's head covers; the head 0.05 mm proud
    // of the face, its cross on it.
    for (const [x0, x1] of [[0, 260.4], [263.8, LENGTH - .3]]) flat(lines, 'top', [[x0, BACK - .2], [x1, BACK - .2], [x1, BACK + .2], [x0, BACK + .2]], [], z, GROOVE);
    const cap = HEIGHT + .05;
    cylinder(steel, 'z', [262.1, -3.2, cap - .15], 1.6, 1.4, .3, 16);
    box(lines, [261.2, 263], [-3.35, -3.05], [HEIGHT - .1, cap + .02], VOID); box(lines, [261.95, 262.25], [-4.1, -2.3], [HEIGHT - .1, cap + .02], VOID);
  }

  // ---- the backplate ------------------------------------------------------------------
  {
    const intake = INTAKE.openings.map(({arc: [a0, a1], edge}) => {
      const rad = Math.PI / 180, arc = arcPoints(FAN.x, FAN.z, INTAKE.r, a0 * rad, a1 * rad, Math.max(4, Math.round((a1 - a0) / 4)));
      const back = smooth([arc.at(-1), ...edge.map(([dx, dz]) => [FAN.x + dx, FAN.z + dz]), arc[0]]);
      return [...arc, ...back.slice(1, -1)];
    });
    const eyes = EYELETS.map(([x, z]) => circlePoints(x, z, 1.3, 14));
    slab(backplate, 'back', roundRect(BACKPLATE_X, LENGTH, 12.8, HEIGHT, 1), [...intake, ...eyes], PLATE[0], PLATE[1]);
    slab(backplate, 'back', GPU_PLATE, [], PLATE[1], RAISED, {bevel: .08});
    // Its top edge folds over the PCB's edge to the shroud's seam.
    box(backplate, [BACKPLATE_X, LENGTH], [BACK, PLATE[0]], [HEIGHT - 1.2, HEIGHT]);
    // The two fine-ribbed fields, their valleys 0.05 mm off the plate.
    for (const [x0, x1, z0, z1] of FIELDS) {
      const tris = [], n = Math.round((z1 - z0) / .95), p = (z1 - z0) / n, lo = PLATE[1] + .05, hi = PLATE[1] + .16;
      for (let i = 0; i < n; i++) for (const [za, ya, zb, yb] of [[z0 + i * p, lo, z0 + (i + .5) * p, hi], [z0 + (i + .5) * p, hi, z0 + (i + 1) * p, lo]])
        tris.push([[x0, ya, za], [x0, yb, zb], [x1, yb, zb]], [[x0, ya, za], [x1, yb, zb], [x1, ya, za]]);
      triangles(backplate, tris, FIELD);
    }
    const head = RAISED - .04, phillips = (x, z, r) => {box(lines, [x - r * .55, x + r * .55], [head - .1, head + .02], [z - r * .1, z + r * .1], VOID); box(lines, [x - r * .1, x + r * .1], [head - .1, head + .02], [z - r * .55, z + r * .55], VOID);};
    for (const [x, z] of BLACK_SCREWS) {
      flat(lines, 'back', circlePoints(x, z, 2.55, 20), [circlePoints(x, z, 2.2, 20).reverse()], PLATE[1] + .02, GROOVE);
      cylinder(backplate, 'y', [x, (PLATE[1] + head) / 2, z], 2.2, 1.8, head - PLATE[1], 16); phillips(x, z, 1.8);
    }
    for (const [x, z] of SPRING_SCREWS) {
      flat(lines, 'back', circlePoints(x, z, 4.3, 24), [], PLATE[1] + .02, VOID);
      cylinder(steel, 'y', [x, (PLATE[1] + head) / 2, z], 3, 2.5, head - PLATE[1], 20); phillips(x, z, 2.4);
    }
    for (const [x, z] of END_SCREWS) {
      flat(lines, 'back', circlePoints(x, z, 2.6, 18), [], PLATE[1] + .02, VOID);
      cylinder(steel, 'y', [x, (PLATE[1] + head) / 2, z], 1.8, 1.5, head - PLATE[1], 14); phillips(x, z, 1.4);
    }
    for (const [x, z] of EYELETS) slab(steel, 'back', circlePoints(x, z, 1.75, 14), [circlePoints(x, z, 1.3, 14).reverse()], PLATE[0], PLATE[1] + .1);
    for (const [x, z] of DIMPLES) flat(lines, 'back', circlePoints(x, z, 3.2, 24), [circlePoints(x, z, 2.9, 24).reverse()], PLATE[1] + .02, GROOVE);
    // The vent slots along its bracket end.
    for (let z = 16.5; z < 108; z += 2.2) flat(lines, 'back', [[BACKPLATE_X + .6, z], [BACKPLATE_X + 1.2, z], [BACKPLATE_X + 1.2, z + 1.2], [BACKPLATE_X + .6, z + 1.2]], [], PLATE[1] + .02, VOID);
  }

  // ---- the PCB and the fingers ---------------------------------------------------
  {
    const outline = [[PCB_X, 110.6], [PCB_END, 110.6], [PCB_END, 12.6], [142.1, 12.6], [142.1, 4.4], [140.7, 3], [130.6, 3],
      ...arcPoints(129.4, 7.6, 1.2, 0, Math.PI, 4), [128.2, .6], [127.6, 0], [58.5, 0], [57.9, .6], ...arcPoints(56.9, 7.5, 1, 0, Math.PI, 4), [55.9, .6], [55.3, 0],
      [45.6, 0], [44.9, .7], ...arcPoints(42.9, 10, 2, 0, Math.PI, 4), [40.9, 4.5], [34.1, 4.5], [34.1, 12.6], [14.3, 12.6], [14.3, 5], [4, 5], [4, 12.6], [PCB_X, 12.6]];
    slab(dark, 'front', outline, [], -PCB, PCB, {color: BOARD});
    for (const [x0, count, pitch] of [[45.4, 11, .91], [58.2, 71, .98]])
      for (let i = 0; i < count; i++) for (const y of [-PCB - .05, PCB]) box(gold, [x0 + i * pitch, x0 + i * pitch + .7], [y, y + .05], [.6, 5.9]);
    logo(gold, 'front', ASUS_LOGO, [136.7, 5.25], 11.5, -PCB - .05);
    slab(gold, 'back', circlePoints(7.4, 8.7, 2, 16), [circlePoints(7.4, 8.7, 1.2, 16).reverse()], PCB, PCB + .05);
  }

  // ---- the bracket -----------------------------------------------------------------
  {
    const dp = ({y: [y0, y1], z: [z0, z1]}, d = 0, c = 1.6) => [[y0 + d, z0 + d], [y1 - d, z0 + d], [y1 - d, z1 - d - c], [y1 - d - c, z1 - d], [y0 + d, z1 - d]];
    const hdmi = ({y: [y0, y1], z: [z0, z1]}, d = 0, c = 1.5) => [[y0 + d, z0 + d], [y1 - d - c, z0 + d], [y1 - d, z0 + d + c], [y1 - d, z1 - d - c], [y1 - d - c, z1 - d], [y0 + d, z1 - d]];
    const port = (p, d, c) => (p.kind === 'dp' ? dp : hdmi)(p, d, c);
    const vents = [...VENTS.map(([y0, z0, z1]) => roundRect(-31.9, y0, z0, z1, 1, 2)), LAST_VENT];
    // Its outline in y–z: the full width down to the tongues, narrower above the fold.
    const plate = [[3.5, TOP], [3.5, -4.4], [-.24, -7.8], [-.24, TIP + .8], [-1.04, TIP], [-9.4, TIP], [-10.2, TIP + .8], [-10.2, -7.8], [-12.9, -5], [-18, -5],
      [-20.7, -7.8], [-20.7, TIP + .8], [-21.5, TIP], [-29.9, TIP], [-30.7, TIP + .8], [-30.7, -7.8], [-37, FOLD[0]], [-37, FOLD[1]], [-34, FOLD[1] + .7], [-34, TOP]];
    slab(steel, 'end', plate, [...PORTS.map(p => port(p)), ...vents], BRACKET, INNER);
    // The fold runs in to the shroud's end.
    box(steel, [INNER, -.1], [-37, -37 + STEEL], FOLD);
    // Ports: steel shells inside the cut-outs, dark inside, a tongue in each.
    for (const p of PORTS) {
      slab(steel, 'end', port(p, .4), [port(p, .75, p.kind === 'dp' ? 1.3 : 1.2)], BRACKET + .1, SINK);
      flat(dark, 'rear', port(p, .75), [], SINK - .05, VOID);
      const ty = p.kind === 'dp' ? -2.05 : -2.4, [z0, z1] = p.z;
      box(dark, [SINK - 3, SINK - .05], [ty - .3, ty + .3], [z0 + 2.2, z1 - 2.2], PLASTIC);
    }
    // The heatsink's fins behind the vents, then the dark beyond.
    for (let z = 14.6; z < 96; z += 2) box(steel, [.2, SINK - .1], [-32.4, -7.8], [z - .15, z + .15]);
    flat(dark, 'rear', [[-32.4, 14], [-7.8, 14], [-7.8, 97], [-32.4, 97]], [], SINK - .05, VOID);
    for (const [y, z] of BRACKET_SCREWS) {
      cylinder(steel, 'x', [BRACKET - .3, y, z], 2.2, 2.7, .6, 20);
      box(dark, [BRACKET - .65, BRACKET - .5], [y - 1.2, y + 1.2], [z - .22, z + .22], VOID); box(dark, [BRACKET - .65, BRACKET - .5], [y - .22, y + .22], [z - 1.2, z + 1.2], VOID);
    }
  }

  // ---- the far end: the 12V-2x6 socket and the threaded holes --------------------------
  {
    // The pocket, the socket's plastic in it and the pins on that, each layer
    // 0.05 mm over the last; the threaded holes' rims 0.05 mm proud.
    const [y0, y1, z0, z1] = POWER.pocket, x = LENGTH + .02, {pins} = POWER;
    flat(lines, 'end', roundRect(y0, y1, z0, z1, 1.5), [], x, VOID);
    flat(lines, 'end', roundRect(-14.7, -5.4, z0 + 1.3, z1 - 1.3, .8), [], x + .05, PLASTIC);
    for (const y of pins.y) for (let k = -2.5; k <= 2.5; k++) flat(lines, 'end', roundRect(y - 1.1, y + 1.1, pins.z + k * pins.pitch - 1.1, pins.z + k * pins.pitch + 1.1, .3), [], x + .1, VOID);
    flat(lines, 'end', roundRect(-6.6, -5.9, pins.z - 7, pins.z + 7, .3), [], x + .1, VOID);
    flat(lines, 'end', [[-14.5, pins.z - 1.1], [-13, pins.z - 1.1], [-13, pins.z + 1.1], [-14.5, pins.z + 1.1]], [], x + .1, lin(0x6d7176));
    for (const z of THREADS.z) {slab(steel, 'end', circlePoints(THREADS.y, z, 1.5, 14), [circlePoints(THREADS.y, z, 1, 14).reverse()], LENGTH - .2, LENGTH + .05); flat(lines, 'end', circlePoints(THREADS.y, z, 1, 14), [], x, VOID);}
  }

  for (const [m, parts] of batches) {
    const mesh = new T.Mesh(mergeGeometries(T, parts), m);
    mesh.name = `Turbo R9700 · ${m.name}`; mesh.castShadow = mesh.receiveShadow = true;
    root.add(mesh);
  }

  // ---- the impeller --------------------------------------------------------------------
  // Its own mesh round its local z, which points out of the fan face (−y):
  // the hub badge with its two rings, ticks and logo, the skirt, the centre
  // disc and the blades. Drawn still.
  const rotor = new T.Group(); rotor.name = 'Blower impeller';
  rotor.position.set(FAN.x, FLOOR, FAN.z); rotor.rotation.x = Math.PI / 2;
  {
    const parts = [], add = (geometry, hex) => parts.push({geometry, color: lin(hex)});
    const disc = (r0, r1, z, hex, n = 48) => {const g = r0 > 0 ? new T.RingGeometry(r0, r1, n) : new T.CircleGeometry(r1, n); g.translate(0, 0, z); add(g, hex);};
    // The badge on the motor's cup, which runs back to the motor's board.
    const hub = new T.CylinderGeometry(FAN.hub, FAN.hub, 1.2, 48); hub.rotateX(Math.PI / 2); hub.translate(0, 0, -1); add(hub, 0x0c0d0f);
    const cup = new T.CylinderGeometry(FAN.hub - .3, FAN.hub - .3, 28, 40, 1, true); cup.rotateX(Math.PI / 2); cup.translate(0, 0, -15.6); add(cup, 0x0c0d0f);
    disc(16.1, 17.1, -.35, 0xe2e4e6); disc(18.6, 19.1, -.35, 0xe2e4e6);
    // The four ticks on the inner ring, pointing in.
    for (let i = 0; i < 4; i++) {
      const a = i * Math.PI / 2, [c, s] = [Math.cos(a), Math.sin(a)], r = 16.1, b1 = [c * r - s * .6, s * r + c * .6], b2 = [c * r + s * .6, s * r - c * .6];
      const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute([...b1, -.35, c * (r - .9), s * (r - .9), -.35, ...b2, -.35], 3));
      g.computeVertexNormals(); add(g, 0xe2e4e6);
    }
    for (const [outer, ...holes] of glyphs(ASUS_LOGO, [-.3, 0], 24.1)) {
      const shape = new T.Shape(outer.map(p => new T.Vector2(...p))); shape.holes.push(...holes.map(h => new T.Path(h.map(p => new T.Vector2(...p)))));
      const g = new T.ShapeGeometry(shape); g.translate(0, 0, -.35); add(g, 0xe2e4e6);
    }
    disc(FAN.hub, FAN.inner + .5, -2.6, 0x141518, 60);
    // The double-inlet impeller's centre disc, dark between the blades from
    // either side, as both photographs show.
    disc(19.4, FAN.outer + .2, -17.7, 0x0b0c0e, 60);
    {const g = new T.RingGeometry(19.4, FAN.outer + .2, 60); g.rotateX(Math.PI); g.translate(0, 0, -17.8); add(g, 0x0b0c0e);}
    // Each blade's outer end 3° ahead of its inner end, its back edge 1.2
    // pitches behind its front one: seen down the axis from either side, each
    // half's face covers 60% of its pitch, the centre disc's dark the rest.
    const pitch = Math.PI * 2 / FAN.blades, ahead = 3 * Math.PI / 180, front = -1, back = -34.3, twist = 1.2 * pitch, tris = [];
    const at = (r, a, z) => [r * Math.cos(a), r * Math.sin(a), z];
    for (let i = 0; i < FAN.blades; i++) {
      const a = i * pitch, q = [at(FAN.inner, a, front), at(FAN.outer, a + ahead, front), at(FAN.outer, a + ahead - twist, back), at(FAN.inner, a - twist, back)];
      tris.push([q[0], q[1], q[2]], [q[0], q[2], q[3]], [q[0], q[2], q[1]], [q[0], q[3], q[2]]);
    }
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(tris.flat(2), 3)); g.computeVertexNormals(); add(g, 0x55595f);
    const mesh = new T.Mesh(mergeGeometries(T, parts), material('Impeller', {color: 0xffffff, vertexColors: true, roughness: .45, metalness: .15}));
    mesh.name = 'Turbo R9700 · Impeller'; mesh.castShadow = mesh.receiveShadow = true;
    rotor.add(mesh);
  }
  root.add(rotor);

  const markings = [{parent: root, label: 'Stainless Steel 304', width: 23.7, height: 2.3, position: [BRACKET - .05, -15.65, -1.2],
    rotation: [Math.PI / 2, -Math.PI / 2, 0], color: '#eef0f2', font: '700 64px system-ui,sans-serif'}];
  return {root, markings, rotor, sockets: DISPLAY_SOCKETS};
}
