/**
 * The other PC's graphics card, Gigabyte's AORUS Radeon RX 9070 XT ELITE
 * (case-gpu-aorus9070xt.js has its shape and what that is traced from),
 * standing in that PC's drawn Corsair 7000D AIRFLOW: upright on the case's
 * own vertical bracket, its fans toward the glass, its bracket at the back.
 *
 * Units: the case's own millimetres, as case-7000d.js (+X front, +Y up, +Z the
 * glass side, the floor's middle under the case at 0). `root` stands at the
 * case's origin, to be added to the case's root. createCase7000D must be told
 * `verticalMount: true`, so that it keeps only its top two level covers and
 * leaves the opening below them (VERTICAL_MOUNT_7000D) to the bracket drawn
 * here.
 *
 * The mount. Corsair's quick start guide for the case (49-002326, page 11,
 * "Vertical mount GPU") draws the slots two ways: the "shipping configuration",
 * eight level covers, and the "optional vertical configuration", the top two
 * level covers and upright slots below them, a card on Corsair's PCIe
 * extension cable ("sold separately") standing on the power supply's shroud.
 * Reviews (Tom's Hardware, WePC, LatestinTech) say the vertical bracket comes
 * in the box. That is the one drawn: Corsair's vertical GPU mount kits are for
 * its 2500 and 6500 cases, and the bracket in a photograph of a real one has the
 * case's own triangle covers and the same ledge of upright thumbscrews as the
 * case's three vertical slots beside it, and fills the pocket below the two
 * level covers as the guide draws it.
 *
 * Traced from two photographs of a real one, each through a
 * pinhole camera fitted to points the models already have. The back one (a
 * phone's main lens: 1499 px across its 1512) on twelve: four screws and three
 * rivets on the back face, the vertical slots' pressed plate, the floor's two
 * ribs between the level covers and two of the board's audio jacks (5.1 px
 * rms, about 0.6 mm). Through it:
 * - five upright openings 20.32 mm apart (the posts' middles within 0.5 mm of
 *   an even step), each about 16.9 mm wide; the posts between them narrow,
 *   each pressed into a rounded rib, and one past the fifth; the openings'
 *   run up the back and the ledge's top (270.0, to about a millimetre);
 * - a thumbscrew upright on the ledge over each opening's post on the board's
 *   side (four seen; the fifth is off the picture's edge);
 * - the case's own triangle covers in the three openings on the board's side
 *   and the card's black bracket in the two on the glass side: two
 *   DisplayPorts and two HDMI ports one under another in the first, the vent
 *   in the second, the post between them over the vent's edge;
 * - where the card stands: its four ports and their two screws put its PCB's
 *   middle at z -16.5 (within about a millimetre) and its fingers' edge at
 *   y 165 (165.1 on average, 164.2 to 165.9), and its bracket's top on the
 *   ledge's top, as a bracket's fold sits on its rail. It stands at 166, the
 *   least that keeps its bracket's tongues off the shroud's top (149.1).
 * The inside one (a wide lens: 1041 px across its 2576, 4.8 px rms) on the
 * four G.SKILL prints and the board's "01." (as the cooler's hoses were laid
 * over the same photograph) and the drawn card's three hubs and clear fin.
 * The card stands where those agree best: moved 5 mm toward or away from the
 * glass it fits worse (5.6 and 5.7 px rms). The card on its long edge, its
 * fans to the glass, RADEON on its top edge toward the back and the AORUS
 * logo toward the front, land on the photograph's within about 2 mm. The
 * support under its front end is read off it: a dark block on the shroud
 * under the third fan and the card's end, 98 mm along the case, its corners
 * rounded seen from above, its front 72 mm toward the glass from the case's
 * middle (34 mm past the card's fans).
 *
 * Estimates. The bracket's plate is drawn at the pocket's floor, in its
 * plane (the photograph cannot tell its depth to better than a few
 * millimetres); the ribs' and the covers' look (the case's own vertical
 * slots'), the ledge's depth (7 mm) and the thumbscrews' size (the case's);
 * the first thumbscrew, moved 2.4 mm from its post so that its head clears
 * the pocket's wall; the covers' folded tops and feet. Not seen at all, drawn
 * as such a mount is made: the base under the card (a shelf off the bracket's
 * foot), the extension cable's slot on two of the case's motherboard
 * standoffs (the guide lists two with this page), the cable itself (a flat
 * ribbon behind the card, up the board to its plug in the x16 slot PCI_E1;
 * the inside photograph shows a CORSAIR plug there), and how far back under
 * the card the support reaches. Not drawn: the card's power cables, the HDMI
 * cable at its back.
 *
 * Its lights: five parts, each lit alone on a real one and seen by eye
 * (docs/windows/card.md, "Its lights, tried"). The
 * model's six lit meshes map onto them as SECOND_CARD_LIGHTS says; the sixth,
 * the clear fin by the far fan, catches some of part 4's light (seen with
 * part 4 lit alone), and comes with part 4 as `catches`.
 * Every lit mesh stays dark here: case-second-lights.js paints them. Nothing turns.
 * Pure geometry: three.js comes in as T; no DOM, network, storage or hardware.
 */
import { mergeGeometries, perforation } from './case-model.js';
import { ATX_DATUM_7000D, VERTICAL_MOUNT_7000D, TRIANGLE_MESHES_7000D, triangleHoleDistance } from './case-7000d.js';
import { createAorus9070XT, AORUS_9070XT_FRAME } from './case-gpu-aorus9070xt.js';
import { B550_PCIE_SLOTS, B550_PCIE_START, b550Point } from './case-board-b550tomahawk.js';

// ---- where the card stands ---------------------------------------------------------------
// Its PCB's middle plane across the back (z) and its fingers' edge (y), from
// the back photograph (see the header). Its bracket's outer face is on the
// slot plane, ATX's 2.1 mm behind the board's rear edge, as every card's.
export const SECOND_CARD_SEAT = Object.freeze({pcb: -16.5, edge: 166});
// The card's own frame (case-gpus.js) turned upright: its x along the case,
// its y (backplate up, fans down) across toward the board, its z (fingers to
// top edge) up. A quarter turn about x.
export const SECOND_CARD_TURN = Object.freeze([-Math.PI / 2, 0, 0]);
// The middle of the card's bracket across its two slots, from its PCB: its
// plate runs from 3.5 to -35.3 in the card's frame (case-gpu-aorus9070xt.js).
const BRACKET_MIDDLE = -15.9;

// ---- the mount -----------------------------------------------------------------------------
// Its five openings: the middle of each across the back (the card's bracket in
// the last two), their width and run up (to the ledge, as the photograph shows
// the top DP's name under it); the posts' ribs (one between each two openings
// and one past the last); a thumbscrew on the post on the board's side of each
// opening (the first, off the photograph's edge, where its head clears the
// pocket's wall, KNURL from it); the ledge the screws stand on: its top, its
// height, how far it stands out behind the plate; which openings carry the
// case's covers and which the card's bracket.
const PITCH = 20.32, KNURL = 4.75, WALL = VERTICAL_MOUNT_7000D.z[0] - .4, LEDGE = Object.freeze({top: 270, height: 3.8, out: 7});
const FIRST = SECOND_CARD_SEAT.pcb - BRACKET_MIDDLE - PITCH / 2 - 3 * PITCH;
export const SECOND_CARD_MOUNT = Object.freeze({
  openings: Object.freeze(Array.from({length: 5}, (_, k) => +(FIRST + k * PITCH).toFixed(2))),
  width: 16.9, run: Object.freeze([166.6, +(LEDGE.top - LEDGE.height).toFixed(2)]), rib: 3.4,
  ribs: Object.freeze(Array.from({length: 5}, (_, k) => +(FIRST + (k + .5) * PITCH).toFixed(2))),
  screws: Object.freeze(Array.from({length: 5}, (_, k) => +Math.max(FIRST + (k - .5) * PITCH, WALL + KNURL + .6).toFixed(2))),
  ledge: LEDGE, covers: Object.freeze([0, 1, 2]), card: Object.freeze([3, 4]),
});
// The extension cable's slot under the card: its run along the case (from the
// card's frame: 2 mm past each end of the fingers), its walls' width either
// side of the PCB, its height, the groove's floor, the seat (the fingers' edge
// over the slot's board, as case-gpus.js seats a card); the standoffs under
// its board.
const SLOT = {ends: 2, wall: 3.75, groove: 1, height: 11, floor: 2, seat: 2.5, board: 1.6, key: .8};
const STANDOFF = 6.35;
// The support under the card's front end, in the case's millimetres: its run
// along the case (x) and across it (z), and the round of its corners seen
// from above. Its front and sides are read off the inside photograph through
// its fitted camera (see the header); how far back it reaches under the card
// is an estimate.
export const SECOND_CARD_SUPPORT = Object.freeze({x: Object.freeze([-5, 93]), z: Object.freeze([4, 72]), round: 10});
const SUPPORT = SECOND_CARD_SUPPORT;

// ---- its lights ----------------------------------------------------------------------------
// The card's five lit parts (docs/windows/card.md), in order, and
// the model's lit mesh for each: the fans counted from the bracket (part 1 is
// the one closest to the HDMI ports), the logo on the top edge, the logo on the
// backplate. The clear fin by the far fan catches some of part 4's light.
export const SECOND_CARD_LIGHTS = Object.freeze([
  Object.freeze({part: 1, name: 'the fan nearest the HDMI port', model: 'Fan 1 ring'}),
  Object.freeze({part: 2, name: 'the middle fan', model: 'Fan 2 ring'}),
  Object.freeze({part: 3, name: 'the far fan', model: 'Fan 3 ring'}),
  Object.freeze({part: 4, name: 'the AORUS logo on its top edge', model: 'Side logo',
    catches: Object.freeze([Object.freeze({name: 'the clear fin by the far fan', model: 'End fin'})])}),
  Object.freeze({part: 5, name: 'the AORUS logo on its backside', model: 'Backplate logo'}),
]);

export function createSecondCard(T, {datum = ATX_DATUM_7000D, anisotropy = 4} = {}) {
  const root = new T.Group(); root.name = 'The other PC\'s graphics card on its vertical mount';
  root.userData = {units: 'mm', seat: SECOND_CARD_SEAT, accuracy: 'Placed from photographs of a real one through a fitted camera; the base and the cable are estimates'};
  const SLOT_PLANE = +(datum.rear - 2.1).toFixed(2), FLOOR = SLOT_PLANE - .9;

  // ---- the card ---------------------------------------------------------------------------
  const built = createAorus9070XT(T);
  const card = built.root;
  card.position.set(SLOT_PLANE - AORUS_9070XT_FRAME.bracket, SECOND_CARD_SEAT.edge, SECOND_CARD_SEAT.pcb);
  card.rotation.set(...SECOND_CARD_TURN);
  root.add(card);
  // From the card's frame to the case's.
  const X0 = card.position.x, inCase = (x, y, z) => [X0 + x, SECOND_CARD_SEAT.edge + z, SECOND_CARD_SEAT.pcb - y];
  const [fingers0, fingers1] = AORUS_9070XT_FRAME.fingers;

  // ---- the mount ----------------------------------------------------------------------------
  const mount = new T.Group(); mount.name = 'The 7000D\'s vertical bracket';
  root.add(mount);
  const material = (name, options) => {const m = new T.MeshStandardMaterial(options); m.name = name; return m;};
  // The case's steel, its perforation's own steel and its thumbscrews' (case-7000d.js).
  const steel = material('Bracket steel', {color: 0x15171a, roughness: .5, metalness: .3});
  const head = material('Thumbscrews', {color: 0x23262a, roughness: .3, metalness: .55});
  const dark = material('Pressed ribs', {color: 0x000000, roughness: 1});
  const plastic = material('Extension cable', {color: 0x0d0e10, roughness: .6, metalness: .05});
  const felt = material('Support', {color: 0x16171a, roughness: .95, metalness: 0});
  // The covers' triangles, the case's 'slot' perforation.
  const spec = TRIANGLE_MESHES_7000D.slot, pitch = 2 * spec.d;
  const pattern = perforation(T, {pitch, period: spec.a / pitch, res: Math.round(pitch * 7.5 / 8) * 8, anisotropy,
    distance: (x, y) => triangleHoleDistance(spec, x * pitch, y * pitch) / pitch});
  const holes = material('Bracket covers\' perforation', {color: 0x15171a, roughness: .5, metalness: .3, alphaMap: pattern.alpha, alphaTest: .5, alphaToCoverage: true,
    side: T.DoubleSide});
  const batches = new Map(), put = (m, geometry) => {if (!batches.has(m)) batches.set(m, []); batches.get(m).push({geometry});};
  const box = (m, [x0, x1], [y0, y1], [z0, z1]) => {const g = new T.BoxGeometry(x1 - x0, y1 - y0, z1 - z0); g.translate((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2); put(m, g);};
  // A rounded rectangle's corners in (u, v), anticlockwise.
  const rounded = (u0, u1, v0, v1, r = 0, n = 4) => {
    r = Math.min(r, (u1 - u0) / 2, (v1 - v0) / 2);
    if (r <= 0) return [[u0, v0], [u1, v0], [u1, v1], [u0, v1]];
    const arc = (cu, cv, a0) => Array.from({length: n + 1}, (_, i) => {const a = a0 + Math.PI / 2 * i / n; return [cu + r * Math.cos(a), cv + r * Math.sin(a)];});
    return [...arc(u1 - r, v0 + r, -Math.PI / 2), ...arc(u1 - r, v1 - r, 0), ...arc(u0 + r, v1 - r, Math.PI / 2), ...arc(u0 + r, v0 + r, Math.PI)];
  };
  // A sheet in the back's plane: an outline and holes in (z, y), from x0 to x1.
  const ACROSS = new T.Matrix4().makeBasis(new T.Vector3(0, 0, -1), new T.Vector3(0, 1, 0), new T.Vector3(1, 0, 0));
  const sheet = (m, outline, cuts, x0, x1) => {
    const shape = new T.Shape(outline.map(([z, y]) => new T.Vector2(-z, y)));
    for (const c of cuts) shape.holes.push(new T.Path(c.map(([z, y]) => new T.Vector2(-z, y))));
    const g = new T.ExtrudeGeometry(shape, {depth: x1 - x0, bevelEnabled: false, curveSegments: 4});
    g.applyMatrix4(ACROSS.clone().setPosition(x0, 0, 0)); put(m, g);
  };
  // A flat patch facing the back at x, an outline in (z, y).
  const patch = (m, outline, x) => {
    const g = new T.ShapeGeometry(new T.Shape(outline.map(([z, y]) => new T.Vector2(z, y))));
    g.applyMatrix4(ACROSS.clone().multiply(new T.Matrix4().makeRotationY(Math.PI)).setPosition(x, 0, 0)); put(m, g);
  };
  const M = SECOND_CARD_MOUNT, [run0, run1] = M.run, half = M.width / 2, [mz0, mz1] = VERTICAL_MOUNT_7000D.z, [my0, my1] = VERTICAL_MOUNT_7000D.y;
  {
    // The plate: the floor's opening filled, in the floor's plane, its five openings cut in it.
    sheet(steel, rounded(mz0, mz1, my0, my1), M.openings.map(z => rounded(z - half, z + half, run0, run1, .5)), FLOOR, SLOT_PLANE);
    // The posts between the openings, each pressed into a rib: a dark groove
    // round a rounded ridge.
    for (const z of M.ribs) {
      const w = M.rib / 2;
      patch(dark, rounded(z - w, z + w, run0 + 1.6, run1 - 1.6, w), FLOOR - .08);
      const g = new T.ExtrudeGeometry(new T.Shape(rounded(.3 - w, w - .3, run0 + 1.9, run1 - 1.9, w - .3).map(([u, v]) => new T.Vector2(u, v))), {depth: .5, bevelEnabled: false, curveSegments: 4});
      g.applyMatrix4(new T.Matrix4().makeBasis(new T.Vector3(0, 0, 1), new T.Vector3(0, 1, 0), new T.Vector3(-1, 0, 0)).setPosition(FLOOR, 0, z)); put(steel, g);
    }
    // The ledge along the plate's top, standing out behind it, and a thumbscrew
    // over each opening's post on the board's side: its knurled head on the
    // fold of what it holds, a threaded end under the ledge.
    const {top, height, out} = M.ledge, SCREW_X = FLOOR - 5;
    box(steel, [FLOOR - out, FLOOR], [top - height, top], [mz0, mz1]);
    const knurl = new T.CylinderGeometry(KNURL, KNURL, 7.9, 24), stub = new T.CylinderGeometry(1.75, 1.75, 3.8, 12);
    for (const z of M.screws) {
      put(head, knurl.clone().translate(SCREW_X, top + .8 + 3.95, z));
      put(head, stub.clone().translate(SCREW_X, top - height - 1.9, z));
      // The fold under it (a cover's, or the card bracket's own).
      box(steel, [FLOOR - out, FLOOR], [top, top + .8], [Math.max(z - 4.5, mz0), Math.min(z + 13, mz1)]);
    }
    // The case's own triangle covers in the three openings on the board's side,
    // on the plate's inner face: a field of triangles in two columns, a foot out
    // through the plate's foot.
    for (const k of M.covers) {
      const z = M.openings[k], field = rounded(z - 6.3, z + 6.3, 172, 258);
      sheet(steel, rounded(z - 9.2, z + 9.2, my0 + .4, top - 2, .3), [field], SLOT_PLANE, SLOT_PLANE + .8);
      const g = new T.PlaneGeometry(12.6, 86).rotateY(-Math.PI / 2).translate(SLOT_PLANE + .2, 215, z), p = g.attributes.position, uv = g.attributes.uv;
      for (let i = 0; i < p.count; i++) uv.setXY(i, (p.getZ(i) - z) / pitch, (p.getY(i) - 1.4) / spec.a);
      put(holes, g);
      box(steel, [FLOOR - .4, FLOOR], [VERTICAL_MOUNT_7000D.y[0] - 3.3, run0 - 1], [z - 5.3, z + 5.3]);
    }
  }
  // ---- what the card stands in: the cable's slot on its board, on two
  // standoffs, on a shelf off the bracket's foot; the cable up to the board.
  {
    const pcb = SECOND_CARD_SEAT.pcb, face = SECOND_CARD_SEAT.edge - SLOT.seat, [sx0] = inCase(fingers0 - SLOT.ends, 0, 0), [sx1] = inCase(fingers1 + SLOT.ends, 0, 0);
    const boardY = [face - SLOT.board, face], boardX = [sx0 - 3.2, sx1 + 4.4], boardZ = [pcb - 12, pcb + 12];
    // The slot: its foot, its two walls either side of the groove, its ends, the key.
    box(plastic, [sx0, sx1], [face, face + SLOT.floor], [pcb - SLOT.wall, pcb + SLOT.wall]);
    for (const s of [-1, 1]) box(plastic, [sx0, sx1], [face + SLOT.floor, face + SLOT.height], s < 0 ? [pcb - SLOT.wall, pcb - SLOT.groove] : [pcb + SLOT.groove, pcb + SLOT.wall]);
    box(plastic, [sx0, sx0 + 1.8], [face + SLOT.floor, face + SLOT.height], [pcb - SLOT.groove, pcb + SLOT.groove]);
    box(plastic, [sx1 - 1.8, sx1], [face + SLOT.floor, face + SLOT.height], [pcb - SLOT.groove, pcb + SLOT.groove]);
    const [kx] = inCase(56.55, 0, 0);
    box(plastic, [kx - SLOT.key, kx + SLOT.key], [face + SLOT.floor, face + 8.5], [pcb - .9, pcb + .9]);
    // Its board, and the shelf under it on two standoffs.
    box(plastic, boardX, boardY, boardZ);
    const shelf = [boardY[0] - STANDOFF - 1.2, boardY[0] - STANDOFF];
    const hex = new T.CylinderGeometry(3.3, 3.3, STANDOFF, 6);
    for (const x of [boardX[0] + 3.6, boardX[1] - 3.6]) put(head, hex.clone().translate(x, shelf[1] + STANDOFF / 2, pcb + 8));
    box(steel, [SLOT_PLANE + 1.2, boardX[1] + 4], shelf, [pcb - 14, pcb + 14]);
    // The shelf's web up to the bracket's foot, beside the card's bracket (whose
    // plate reaches 3.5 mm past the PCB on the backplate's side).
    box(steel, [SLOT_PLANE, SLOT_PLANE + 1.2], [shelf[0], VERTICAL_MOUNT_7000D.y[0]], [pcb - 14, pcb - 3.5 - 1]);
    // The cable: a flat ribbon from the slot's board toward the board, up past
    // its parts to the plug in PCI_E1, and the plug on the slot (on its steel,
    // 11.6 mm up). The ribbon runs RIBBON off the board's face, clear of the
    // tallest part on its way (the second M.2 cover's screw, 15.4).
    const RIBBON = 17;
    const [px0, py, pz] = b550Point(datum, B550_PCIE_START - 1.2, B550_PCIE_SLOTS.PCI_E1, 11.65), [px1] = b550Point(datum, B550_PCIE_START + 88.8, 0, 0);
    const plug = {x: [px0, px1], y: [py - 7, py + 7], z: [pz, pz + 13.35]}, RZ = datum.face + RIBBON + 1, rx = [sx0 + 1.5, sx1 - 1.5];
    box(plastic, plug.x, plug.y, plug.z);
    box(plastic, rx, [boardY[0] + .3, boardY[0] + 1.3], [RZ - 1, boardZ[0]]);
    box(plastic, rx, [boardY[0] + .3, plug.y[0]], [RZ - 1, RZ]);
  }
  // ---- the support under the card's front end, on the shroud ---------------------------------
  // A block rounded at its corners, standing on the shroud's top (149.1, as
  // case-7000d.js draws it) under the third fan and the card's end, its top
  // just under the card's lowest edge (its shroud's skirt, 12 mm up its
  // frame), reaching out toward the glass.
  {
    const SHROUD = 149.1, under = SECOND_CARD_SEAT.edge + 12 - .3, [x0, x1] = SUPPORT.x, [z0, z1] = SUPPORT.z;
    const g = new T.ExtrudeGeometry(new T.Shape(rounded(x0, x1, -z1, -z0, SUPPORT.round, 6).map(([u, v]) => new T.Vector2(u, v))),
      {depth: under - SHROUD, bevelEnabled: false, curveSegments: 5});
    g.applyMatrix4(new T.Matrix4().makeBasis(new T.Vector3(1, 0, 0), new T.Vector3(0, 0, -1), new T.Vector3(0, 1, 0)).setPosition(0, SHROUD, 0)); put(felt, g);
  }
  for (const [m, parts] of batches) {
    const mesh = new T.Mesh(mergeGeometries(T, parts), m);
    mesh.name = `${mount.name} · ${m.name}`; mesh.castShadow = mesh.receiveShadow = true;
    mount.add(mesh);
  }

  // ---- its lights, by its parts ----------------------------------------------------------------
  const lit = new Map(built.lights.map(light => [light.name, light.mesh]));
  const lights = SECOND_CARD_LIGHTS.map(({part, name, model, catches}) => ({part, name, model, mesh: lit.get(model),
    ...catches ? {catches: catches.map(other => ({...other, mesh: lit.get(other.model)}))} : {}}));
  return {root, card, mount, lights, rotors: built.rotors, markings: built.markings};
}
