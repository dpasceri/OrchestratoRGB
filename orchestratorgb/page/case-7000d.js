/**
 * The black Corsair 7000D AIRFLOW (CC-9011218-WW), the full tower Corsair
 * sells as the 7000D (the 7000X RGB is its glass-fronted sibling), with a
 * power supply in its bay and nothing else: no board, cards, fans or
 * cooler, only the places they go. Units: millimeters. +X front, +Y up, +Z
 * the glass side; origin centred on the floor under the case, as
 * case-model.js.
 *
 * The power supply is a Corsair HX1200i SHIFT, built by
 * case-psu-hx1200i.js, whose header says what its shape is traced from. It
 * stands as a 7000D takes one: its back (the AC inlet) in the rear opening,
 * its four corner holes on the four oblong holes of the plate pressed in
 * round that opening (which sets its height and place across), its back
 * against that plate on the heads of its fan cover's two screws, which sit
 * below the opening's lower edge; its SHIFT sockets toward the cable side,
 * its printed side toward the glass, where the shroud's window shows
 * CORSAIR HX1200 (the logo's sails, the i and the boxed SHIFT fall behind
 * the shroud's steel). Fan down onto the floor's filter is the usual way and
 * an estimate: how a real one is fitted has not been seen. createCase7000D
 * leaves it out with supply: false.
 *
 * With verticalMount: true the slots are the case's other way, its "optional
 * vertical configuration" (Corsair's quick start guide, page 11; the bracket
 * comes in the box): the top two level covers stay and an upright bracket
 * takes the six below, as a photograph of a real one's back shows. The case
 * then keeps the floor's top two openings and the
 * bridges round them and leaves one opening below for the bracket
 * (VERTICAL_MOUNT_7000D); case-second-card.js draws the bracket. Without it
 * the case is as it comes, eight level covers.
 *
 * With cableCover: false the cable cover beside the board is off, as
 * Corsair's fan table has it for fans on the tray's bracket (the note on
 * CASE_7000D_MOUNTS.tray), and the tray's opening shows the bracket and what
 * stands on it. The tray the cover hid is drawn whole: no picture shows it
 * bare, so its cut-outs there are not traced. Without the option the case
 * is as it comes, the cover on.
 *
 * Sources. Corsair's product page for CC-9011218-WW: 550 × 248 × 600 mm, up
 * to 12 120 mm or 7 140 mm fans, the front I/O, 8 + 3 slots, a 225 mm power
 * supply. Corsair's quick start guide 49-002326 (7000D / 7000D AIRFLOW): the
 * fan and radiator table. Corsair's gallery renders of the black case, each
 * scaled from the case's 600 mm height: the front (7000D_AIRFLOW_BLACK_10,
 * 3.9267 px/mm), the glass side (_11, 3.9667), the glass side without its
 * glass (_12, 3.965), the back (_15, 3.9417) and the cable side (_16, 3.93);
 * the I/O close-up (_13) and the top's corners (_14) for shapes only.
 * Corsair's straight-on renders of the spare parts: the I/O panel
 * (CC-8900545, 6.766 px/mm from its 188 mm width), the top airflow panel
 * (CC-8900553, 4.631 px/mm from the same width), the front airflow panel
 * (CC-8900559), the front frame (CC-8900563), the glass panel (CC-8900547),
 * the steel side panel (CC-8900549), the feet (CC-8900571), the fan bracket
 * behind the tray (CC-8900576) and the top fan tray (CC-8900578). Reviews'
 * photographs for what the renders lack: Tom's Hardware (the cable side
 * with its panel off, the front), TechPowerUp (the glass, 4 mm thick),
 * Hexus, Igor's Lab. For the board's seat (below): the quick start guide's
 * side drawing (its first English page), the white case's renders
 * (CC-9011219-WW: 7000D_AIRFLOW_WHITE_12 without its glass, taken with the
 * black _12's camera, _15 from above the front corner, _16 the back), and
 * ATX 2.2 (Figure 3, the holes and the I/O aperture).
 *
 * The gallery renders are not flat pictures. Each is taken from far off,
 * square on: the glass-off render from about 1085 mm in front of the glass
 * side's face, level with x -3, y 300; the back's from about 1547 mm behind
 * the back at y 246 (both fitted to parts of known size seen at a known
 * depth). So the scale from the 600 mm height holds on the face nearest the
 * camera, and a part set back shows smaller: the tray at 0.84 of its size.
 * Every outer face is traced at its render's scale; every inside place is
 * turned back to its true depth. A part that stands nearer the camera than
 * the face (the hinges, in the back's render) reads about 1.2 % large there
 * and was taken from the side renders.
 *
 * Traced, each side laid over its render in close crops.
 * Front (_10): the bezel's pillars, their chamfers, end caps and L-shaped
 * top caps, the airflow panel's edges, its pattern (10.369 mm between webs,
 * 11.98 between crossings, webs 2.1 wide: every hole from y 62 to 556 within
 * a quarter of a millimeter) and its field of whole holes with the notch for
 * Corsair's sails, which are the emblem's own outlines; the I/O bar's lip.
 * The feet (all four renders): a bent channel with a round corner, pads, and
 * black combs of fins with open windows between them.
 * Top (the part renders): the panel, 497.9 long, its pattern (11.907 between
 * crossings) and field, its release tab with CORSAIR, the sunk channel along
 * each long edge; the I/O bar's seam, its sockets in their true order
 * (power, four USB 3.0, USB Type-C, the headset jack, reset, each within
 * 0.15 mm of the part's render), their rims and the printed signs.
 * Glass side (_11, _12): the pane (4 mm thick, drawn clear), its 20 mm
 * black border, its rolled channels along the top and
 * bottom, the two catches at its front edge, the dark strip that closes the
 * gap to the pillar.
 * Cable side (_16): the steel panel, its folded edges, hinge tabs and
 * strip, its catches, its vent strip (13.56 mm between webs; the holes lie
 * on the render's within 0.17 mm).
 * Back (_15): the top vent, the outline of the pocket the I/O window and the
 * eight covers are set in (see "The board's seat"), the fan grille's
 * pressed field with its four pads of two slots each (centre 40.8, 420.3),
 * the eight covers, 20.32 mm apart, the three vertical slots with their
 * plate, lip, thumbscrews and lock, the power supply's plate and opening,
 * every screw, rivet and stud; the hinges' plates and the case's own lower
 * knuckles (the upper half of each hinge is the panel's tab).
 * Inside (_12, turned back to depth): the tray up to the top fan tray, its
 * pressed plates, cut-outs, tie slots and foot slots, the CPU cut-out with
 * the plate behind it, the cable cover as one folded part, the PSU shroud
 * (top at 149.1, face at z 99.5) with its window, vent and three cut-outs,
 * the top fan tray, the slot covers' screw rail; behind the tray, the fan
 * bracket, the door and the drive cage's wall. The standoffs and the raised
 * rings round the holes for other boards: see "The board's seat".
 *
 * The board's seat. An ATX board stands on ten standoffs Corsair fits, dark
 * hexagons at ATX's holes A, B, C, F, G, H, J, K, L and M, as the white
 * glass-off render shows them clearly. Their middles, turned back to the
 * tray's depth through that render's camera and laid in this model's frame
 * by the five traced from the black render (G, H, K, L, M),
 * meet ATX's pattern to 0.2 mm with one rear edge and one top edge:
 * ATX_DATUM_7000D. The quick start drawing marks the same holes, nine of
 * them fitting ATX's pattern to 0.3 mm. The white render's other raised
 * rings, and the drawing's other round marks, are holes for other boards with
 * no standoff in them.
 * That rear edge stands 20.8 mm in front of the back face. So the I/O window
 * and the eight horizontal slots are set in one L-shaped pocket: its outline
 * on the back face is the back render's, its walls run
 * straight in, and its floor's inner face is ATX's 2.1 mm behind the board's
 * rear edge (SLOT_PLANE_7000D), 17.8 mm in from the face, with the covers on
 * it and ATX's aperture cut in it for the I/O window. Four pictures agree:
 * the drawing, laid on its own standoff marks, puts the covers' brackets
 * 2.1 mm behind the board's edge and the back face's outline 22 mm behind it
 * (that line is about 5 mm wide); the white render from above the front
 * corner shows the eight covers standing well in front of the vertical slots
 * beside them; the glass-off render's camera puts the covers' holes within a
 * millimetre of where they are drawn and 17 mm in front of where covers in
 * the back face would show; and the back render's covers measure 20.13 mm
 * apart, which at 18.9 mm behind the face its scale holds on is ATX's 20.32
 * (20.39). The white back render shows the floor round the window as ATX's
 * aperture leaves it: about 4 mm on the tray's side, 6.4 above, 2.2 on the
 * glass side. The vertical slots, the rear fan's grille, the top vent and the
 * power supply's plate stay in the back face.
 * The covers' thumbscrews stand on a rail beside the pocket, about 7 mm
 * behind the slot plane (the drawing and the black render), so each cover's
 * end reaches past the pocket's corner and folds back onto the rail.
 *
 * Where two of Corsair's pictures disagree, and what was kept. The covers
 * measure 20.13 mm apart in the back's render: they stand in the pocket, and
 * ATX's 20.32 stays (the middle of the eight agrees to 0.03 mm). The window
 * traced on the back renders, turned back to the floor's depth, stands 1.3
 * to 1.7 mm higher than ATX's aperture placed from the standoffs, and the
 * covers 0.6 mm higher than the X570 AORUS XTREME's offset to its covers
 * (case-board.js) would put them: the standoffs' datum and ATX's aperture
 * are kept. The
 * drawing's 550 mm line spans the body without the hinges, but laid on its
 * own standoff marks the body measures 542 mm (its outline 1.2 mm behind the
 * model's back face and 1.4 mm ahead of its front): the renders' 539.5 and
 * the 550 read as the case with its hinges stay. The steel side panel's own render shows
 * a finer vent pattern than the case's render: the case's stays, which the
 * holes lie on. The back's render shows three thumbscrews on the vertical
 * slots' lip, the cable side's shows none there: they are drawn. The front
 * render's scale puts the case's sides and the feet's outer walls, which
 * are flush, at 124.5 from the middle: both are drawn at 124, Corsair's
 * 248 mm width.
 *
 * Estimates. Every depth a square-on picture cannot show: how far the
 * airflow panel sits behind the bezel (8 mm), the pillar's chamfer, each
 * pressed field, the ribs, lips, hooks and tabs, the side panels' channels
 * and catches, the top's channel floors (583.5 rising to 593.2, to about
 * 1 mm) and its yellow latch. The pocket's walls (0.8 mm) and floor (0.9 mm,
 * the steel an ATX shield's flange rests on), its rim drawn square where the
 * renders show it a little rounded, the covers' folded ends; how high the
 * raised rings stand (0.8 mm). The floor's
 * vent (no bottom view). The compartment behind the tray (from a review
 * photograph, to about 5 mm). Where fans sit along each tray, but for the
 * two the renders show. Not drawn: the hole walls' thickness (the holes are
 * a texture), the slot covers' screws' fine detail, the six hard-drive
 * trays behind the door, the warning sticker on the spare glass, cables.
 * Pure geometry: no DOM, network, storage or hardware access.
 */
import { mergeGeometries, roundedRectShape, perforation } from './case-model.js';
import { createHX1200iShift, HX1200I_SHIFT_DIMENSIONS, HX1200I_SHIFT_TAB } from './case-psu-hx1200i.js';

// ---- the case's sizes and places ----------------------------------------------
// Corsair's published size. The 550 runs from the front to the tips of the
// side panels' hinges at the back; the box of the case itself is 539.5 long.
export const CASE_7000D_DIMENSIONS = Object.freeze({length: 550, width: 248, height: 600});
// The box of the case: its back face, front face (the bezel), underside
// (on the feet) and top, and its half width.
export const CASE_7000D_BODY = Object.freeze({rear: -264.5, front: 275, bottom: 21.5, top: 600, half: 124});
const {rear: REAR, front: FRONT, bottom: FLOOR, top: TOP, half: HALF} = CASE_7000D_BODY;
// The rear steel's inner face, where the vertical slots' covers and the power
// supply's plate sit.
const REAR_INNER = REAR + 1;
// Where an ATX board goes, traced (see "The board's seat" in the header): its
// rear edge and top edge where the ten standoffs Corsair fits put them (they
// meet ATX's holes to 0.2 mm with these two numbers); the tray's face, and the
// board's component face on the 6.35 mm standoffs.
export const ATX_DATUM_7000D = Object.freeze({rear: -243.7, top: 481.9, tray: -85, face: -85 + 6.35 + 1.6});
const DATUM = ATX_DATUM_7000D, INCH = 25.4;
// ATX's holes for a 12 × 9.6 in board (ATX 2.2, Figure 3), each from hole A,
// toward the board's front edge and up, in inches; hole A is 0.400 in from
// the rear edge and 0.650 in from the bottom edge. B, 3.1 in above A, is the
// one some ATX boards and every micro-ATX board have; Corsair fits a standoff
// there too.
const ATX_HOLES = Object.freeze({A: [0, 0], B: [0, 3.1], C: [0, 4.9], F: [.9, 11.1], G: [6.1, 0], H: [6.1, 4.9], J: [6.1, 11.1], K: [8.95, 0], L: [8.95, 4.9], M: [8.95, 11.1]});
const HOLE_A = [DATUM.rear + .4 * INCH, DATUM.top - 304.8 + .65 * INCH];
// The ten standoffs on the tray, by ATX's names: each one's (x, y).
export const STANDOFFS_7000D = Object.freeze(Object.fromEntries(Object.entries(ATX_HOLES).map(([name, [across, up]]) =>
  [name, Object.freeze([+(HOLE_A[0] + across * INCH).toFixed(2), +(HOLE_A[1] + up * INCH).toFixed(2)])])));
// The slot covers' plane, where the cards' brackets sit: ATX's 2.1 mm behind
// the board's rear edge. It is the inner face of the floor of the pocket the
// I/O window and the eight horizontal slots are set in, 18.7 mm in from the
// back face (see "The board's seat" in the header).
export const SLOT_PLANE_7000D = +(DATUM.rear - 2.1).toFixed(2);
// The eight horizontal slot covers, top to bottom: each one's centre (20.32 mm
// apart, as ATX), and the covers' run across the back.
export const SLOT_COVERS_7000D = Object.freeze(Array.from({length: 8}, (_, i) => +(313.2 - i * 20.32).toFixed(2)));
export const SLOT_COVER_SPAN = Object.freeze([-77, 25]);
// The covers' thumbscrews stand inside, beside the pocket, on a rail behind
// the slot plane: their middle along the case.
const SLOT_SCREW_X = -252.8;
// The three vertical slots beside them: each one's centre across the back, and
// their run up the back. They are in the back face itself.
export const VERTICAL_SLOTS_7000D = Object.freeze({z: Object.freeze([56, 76.5, 97]), y: Object.freeze([160, 266])});
// The pocket's floor has an opening at each cover: its run across the back,
// and how far it reaches up and down from the cover's middle.
const SLOT_OPENING = Object.freeze({z: Object.freeze([-84.45, 26.4]), half: 6.9});
// The case's other way with its slots (Corsair's quick start guide, "Vertical
// mount GPU": the "optional vertical configuration", its bracket in the box):
// the top two covers stay and an upright bracket takes the place of the six
// below. With it fitted (createCase7000D's `verticalMount`), the floor keeps
// the two openings and the bridges round them, and leaves one opening from the
// third cover's to the eighth's for the bracket, which case-second-card.js
// draws: its run across the back and up it, and how many level covers stay.
export const VERTICAL_MOUNT_7000D = Object.freeze({z: SLOT_OPENING.z,
  y: Object.freeze([+(SLOT_COVERS_7000D[7] - SLOT_OPENING.half).toFixed(2), +(SLOT_COVERS_7000D[2] + SLOT_OPENING.half).toFixed(2)]), covers: 2});
// The I/O window in the pocket's floor: bottom and top, and its run across the
// back. It is ATX's aperture (6.250 × 1.750 in; its lower end 5.196 in above
// hole A, its foot 0.150 in below the board's component face) where the datum
// puts it, which an ATX board's I/O shield fills.
const IO_FROM = HOLE_A[1] + 5.196 * INCH, IO_FOOT = DATUM.face - .15 * INCH;
export const IO_WINDOW_7000D = Object.freeze({y: Object.freeze([+IO_FROM.toFixed(2), +(IO_FROM + 6.25 * INCH).toFixed(2)]),
  z: Object.freeze([+IO_FOOT.toFixed(2), +(IO_FOOT + 1.75 * INCH).toFixed(2)])});
// The rear fan's centre on the back (across, up): the middle of its grille,
// pads and screws in the back's render.
export const REAR_FAN_7000D = Object.freeze([40.8, 420.3]);
// The glass side's pane, as the model draws it (see "glass side" below): its
// run along the case and up it, its outer face and its thickness. Exported so
// that whatever stands the case somewhere (case-second-pc.js turns its glass to
// the eyes of whoever sits at the desk) reads the pane's place here instead of
// keeping a copy.
export const GLASS_7000D = Object.freeze({x: Object.freeze([-266, 243.25]), y: Object.freeze([19.75, 599.5]), outer: 123.6, thickness: 4});
// The power supply's bay: the supply's back on the rear steel, centred on
// the rear opening, as long as Corsair allows (225 mm), as wide and tall as ATX.
export const PSU_BAY_7000D = Object.freeze({min: Object.freeze([REAR_INNER, 27.5, -75]), max: Object.freeze([REAR_INNER + 225, 113.5, 75])});
// The plate round the power supply's opening on the back is pressed in from
// the face (`depth`) and is `thickness` thick (estimates, as every depth on the
// back); a supply screws to it through its four oblong holes, `hole` wide
// and tall, each middle (z, y) as the back's render puts it.
const PSU_PLATE = Object.freeze({depth: 1.5, thickness: .8, hole: Object.freeze([7.3, 4]),
  holes: Object.freeze([[-69.1, 109.4], [69.1, 109.4], [-69.1, 34.9], [69.1, 34.9]].map(p => Object.freeze(p)))});
// Where the HX1200i SHIFT's middle sits. Up and across: its corner holes
// (ATX's, 74 mm apart up) on the plate's (74.5 apart as traced), each a
// quarter of a millimetre off its oblong's middle, which a 3.5 mm screw
// takes; that puts it 1.65 mm above the middle of PSU_BAY_7000D, whose height
// is ATX's centred on the opening, an estimate. Along: its back against the
// plate's inner face on the heads of its fan cover's two screws, which stand
// off its back by HX1200I_SHIFT_TAB.screws and sit below the opening's lower
// edge, so nothing of it is inside the plate. Its own frame is the case's
// moved there: fan down, sockets toward -Z.
export const PSU_SEAT_7000D = Object.freeze([REAR + PSU_PLATE.depth + PSU_PLATE.thickness + HX1200I_SHIFT_TAB.screws + HX1200I_SHIFT_DIMENSIONS.length / 2,
  (PSU_PLATE.holes[0][1] + PSU_PLATE.holes[2][1]) / 2, (PSU_PLATE.holes[0][0] + PSU_PLATE.holes[1][0]) / 2]);
// Every place the case takes a fan or a radiator, from Corsair's own table
// (quick start guide 49-002326): how many of each size, which way the mount
// faces (out of the case), each fan's centre, and the radiators it takes.
// Corsair gives counts and sizes. The front's two shipped 140s stand at
// 307.4 and 448.2 in the glass-off render, turned back to their depth (their
// hubs are 140.8 apart there), 25 mm thick behind the front tray; the row of
// three 140s is placed from them. The rest of each row is centred on its
// tray, an estimate (the trays slide).
const column = (n, pitch, centre, at) => Array.from({length: n}, (_, i) => at(centre + (i - (n - 1) / 2) * pitch));
export const CASE_7000D_MOUNTS = Object.freeze({
  front: Object.freeze({facing: [1, 0, 0], fans: {120: column(4, 120, 300, y => [204.5, y, 0]), 140: column(3, 140, 307.8, y => [204.5, y, 0])},
    radiators: [480, 420], note: 'the lowest fan reaches below the PSU shroud\'s top: Corsair ships an alternate shroud cover'}),
  top: Object.freeze({facing: [0, 1, 0], fans: {120: column(3, 120, -15, x => [x, 556, 0]), 140: column(3, 140, -15, x => [x, 556, 0])},
    radiators: [420, 360]}),
  rear: Object.freeze({facing: [-1, 0, 0], fans: {120: [[REAR + 13.5, REAR_FAN_7000D[1], REAR_FAN_7000D[0]]], 140: [[REAR + 13.5, REAR_FAN_7000D[1], REAR_FAN_7000D[0]]]},
    radiators: [140, 120]}),
  tray: Object.freeze({facing: [0, 0, -1], fans: {120: column(4, 120, 310.5, y => [153.2, y, -98.5])}, radiators: [480, 420],
    note: 'behind the motherboard tray; Corsair: requires removal of the cable cover'}),
});
// The front I/O on the top's front edge, from the glass side: power, four
// USB 3.0, USB 3.1 Type-C, the headset jack, reset. Each opening's centre on
// the top face and the way a cable goes in.
const IO_X = 253.3, IO_TOP = 599.5;
export const FRONT_IO_7000D = Object.freeze([
  {id: 'front-power', kind: 'button', z: 54.3}, {id: 'front-usb-a-1', kind: 'usb-a', z: 34.7}, {id: 'front-usb-a-2', kind: 'usb-a', z: 18.8},
  {id: 'front-usb-a-3', kind: 'usb-a', z: 2.8}, {id: 'front-usb-a-4', kind: 'usb-a', z: -13}, {id: 'front-usb-c', kind: 'usb-c', z: -28},
  {id: 'front-audio', kind: 'audio', z: -42}, {id: 'front-reset', kind: 'button', z: -57.7},
].map(port => Object.freeze({...port, position: Object.freeze([IO_X, IO_TOP, port.z]), outward: Object.freeze([0, 1, 0])})));

// ---- Corsair's triangle perforation -------------------------------------------
// Every vent on the case is one pattern: straight webs in three directions
// that leave triangular holes, one family of webs `d` apart, their crossings
// `a` apart along it (every second web's crossings shifted half that), the
// webs `web` wide and every hole's corners rounded by `round`. Measured on
// Corsair's straight-on renders (see the header).
export const TRIANGLE_MESHES_7000D = Object.freeze({
  front: Object.freeze({d: 10.369, a: 11.98, web: 2.1, round: 1}),
  top: Object.freeze({d: 10.369, a: 11.907, web: 1.9, round: 1}),
  side: Object.freeze({d: 13.56, a: 15.66, web: 3, round: 1.4}),
  rear: Object.freeze({d: 7.25, a: 8.372, web: 1.3, round: .8}),
  slot: Object.freeze({d: 6.87, a: 7.933, web: 1.6, round: .6}),
});
// The cell a point (U across the family, V along it, from a crossing) is in,
// and its distance to that cell's three edges.
function triangleCell(d, a, U, V) {
  const h = d * a / Math.hypot(d, a / 2), t = U / d, s = V / a - U / (2 * d);
  const k1 = Math.floor(t), k2 = Math.floor(s), f1 = t - k1, f2 = s - k2, F = f1 + f2;
  return F < 1 ? [f1 * d, f2 * h, (1 - F) * h] : [(1 - f1) * d, (1 - f2) * h, (F - 1) * h];
}
// Signed distance to the nearest hole's edge, negative inside the hole.
export function triangleHoleDistance({d, a, web, round}, U, V) {
  const inset = web / 2 + round, g = triangleCell(d, a, U, V);
  let outside = 0, inside = -Infinity;
  for (const gi of g) {const q = inset - gi; if (q > 0) outside += q * q; inside = Math.max(inside, q);}
  return Math.sqrt(outside) + Math.min(inside, 0) - round;
}
// The holes' outline where a field of whole cells ends: every cell whose
// centre `keep(U, V)` accepts, within `box` ([U0, U1, V0, V1]), joined into
// closed loops along the webs' middles. Outer loops run anticlockwise.
function cellLoops({d, a}, box, keep) {
  const P = (t, s) => [t * d, (s + t / 2) * a], key = (t, s) => `${t},${s}`;
  const [U0, U1, V0, V1] = box, t0 = Math.floor(U0 / d) - 1, t1 = Math.ceil(U1 / d) + 1;
  const directed = new Map(), points = new Map();
  for (let t = t0; t <= t1; t++) {
    const s0 = Math.floor(V0 / a - (t + 1) / 2) - 1, s1 = Math.ceil(V1 / a - t / 2) + 1;
    for (let s = s0; s <= s1; s++) for (const cell of [[[t, s], [t + 1, s], [t, s + 1]], [[t + 1, s], [t + 1, s + 1], [t, s + 1]]]) {
      const c = cell.map(([tt, ss]) => P(tt, ss)), cu = (c[0][0] + c[1][0] + c[2][0]) / 3, cv = (c[0][1] + c[1][1] + c[2][1]) / 3;
      if (cu < U0 || cu > U1 || cv < V0 || cv > V1 || !keep(cu, cv)) continue;
      for (let i = 0; i < 3; i++) {
        const p = cell[i], q = cell[(i + 1) % 3];
        directed.set(`${key(...p)}>${key(...q)}`, [key(...p), key(...q)]);
        points.set(key(...p), P(...p));
      }
    }
  }
  const next = new Map();
  for (const [name, [p, q]] of directed) {
    if (directed.has(`${q}>${p}`)) continue;
    if (!next.has(p)) next.set(p, []);
    next.get(p).push(q);
  }
  const loops = [];
  while (next.size) {
    const [start] = next.keys(), loop = [];
    let at = start, from = null;
    do {
      const out = next.get(at);
      if (!out) break;
      // At a corner where two cells only touch, turn the sharpest way right.
      let pick = 0;
      if (out.length > 1 && from) {
        const [ax, ay] = points.get(from), [bx, by] = points.get(at), angle = q => {const [cx, cy] = points.get(q); return Math.atan2((bx - ax) * (cy - by) - (by - ay) * (cx - bx), (bx - ax) * (cx - bx) + (by - ay) * (cy - by));};
        pick = out.reduce((best, q, i) => angle(q) < angle(out[best]) ? i : best, 0);
      }
      const to = out.splice(pick, 1)[0];
      if (!out.length) next.delete(at);
      loop.push(points.get(at)); from = at; at = to;
    } while (at !== start);
    // Drop the points where the outline runs straight on.
    loops.push(loop.filter((p, i) => {
      const o = loop[(i + loop.length - 1) % loop.length], q = loop[(i + 1) % loop.length];
      return Math.abs((p[0] - o[0]) * (q[1] - p[1]) - (p[1] - o[1]) * (q[0] - p[0])) > 1e-6;
    }));
  }
  return loops;
}
const loopArea = loop => loop.reduce((sum, [x, y], i) => {const [u, v] = loop[(i + 1) % loop.length]; return sum + x * v - u * y;}, 0) / 2;
function inside([x, y], loop) {
  let hit = false;
  for (let i = 0, j = loop.length - 1; i < loop.length; j = i++) {
    const [xi, yi] = loop[i], [xj, yj] = loop[j];
    if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / (yj - yi) + xi) hit = !hit;
  }
  return hit;
}

// ---- small kit ------------------------------------------------------------------
const TAU = Math.PI * 2;
const arc = (cx, cy, r, a0, a1, n) => Array.from({length: n + 1}, (_, i) => {const t = a0 + (a1 - a0) * i / n; return [cx + r * Math.cos(t), cy + r * Math.sin(t)];});
// A rounded rectangle's outline, anticlockwise.
function rectLoop(u0, u1, v0, v1, r = 0, n = 4) {
  r = Math.min(r, (u1 - u0) / 2, (v1 - v0) / 2);
  if (r <= 0) return [[u0, v0], [u1, v0], [u1, v1], [u0, v1]];
  return [...arc(u1 - r, v0 + r, r, -Math.PI / 2, 0, n), ...arc(u1 - r, v1 - r, r, 0, Math.PI / 2, n),
    ...arc(u0 + r, v1 - r, r, Math.PI / 2, Math.PI, n), ...arc(u0 + r, v0 + r, r, Math.PI, Math.PI * 1.5, n)];
}
const circleLoop = (cu, cv, r, n = 20) => arc(cu, cv, r, 0, TAU, n).slice(0, -1);
function dataTexture(T, data, w, h, anisotropy) {
  const t = new T.DataTexture(data, w, h, T.RGBAFormat, T.UnsignedByteType);
  Object.assign(t, {wrapS: T.RepeatWrapping, wrapT: T.RepeatWrapping, magFilter: T.LinearFilter, minFilter: T.LinearMipmapLinearFilter,
    generateMipmaps: true, anisotropy, needsUpdate: true});
  return t;
}
// The dust filters' fine mesh as an alpha texture: round holes on a square grid.
function filterMesh(T, anisotropy) {
  const n = 16, data = new Uint8Array(n * n * 4);
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) {
    const open = Math.hypot(x + .5 - n / 2, y + .5 - n / 2) < n * .34;
    data.set([255, 255, 255, open ? 0 : 255], (y * n + x) * 4);
  }
  return dataTexture(T, data, n, n, anisotropy);
}

// ---- seeing in ------------------------------------------------------------------
// Whether a line of sight from `from` reaches `to` through glass or mesh rather
// than solid steel. Approximate: the case as its box, each face open where the
// 7000D AIRFLOW has glass or perforation.
const OPEN = {
  px: (x, y, z) => Math.abs(z) < 73 && y > 55 && y < 552,
  nx: (x, y, z) => (Math.abs(z) < 80 && y > 506 && y < 553) || (Math.abs(z - 40.94) < 67 && Math.abs(y - 420.3) < 53) || (Math.abs(z - 40.94) < 50 && Math.abs(y - 420.3) < 71),
  pz: (x, y) => x > -245 && x < 222 && y > 43 && y < 578,
  nz: (x, y) => x > 86 && x < 221 && y > 55 && y < 566,
  py: (x, y, z) => x > -235.3 && x < 213.2 && Math.abs(z) < 71.6,
  ny: (x, y, z) => x > -258 && x < -50 && Math.abs(z) < 68,
};
const BOX_MIN = [REAR, FLOOR, -HALF], BOX_MAX = [FRONT, TOP, HALF], NEAR_FACE = ['nx', 'ny', 'nz'], FAR_FACE = ['px', 'py', 'pz'];
const origin = [0, 0, 0], ray = [0, 0, 0];
export function case7000DSeeThrough(from, to) {
  const o = origin, d = ray;
  o[0] = from.x; o[1] = from.y; o[2] = from.z; d[0] = to.x - from.x; d[1] = to.y - from.y; d[2] = to.z - from.z;
  let enter = -Infinity, exit = Infinity, face = null;
  for (let i = 0; i < 3; i++) {
    if (Math.abs(d[i]) < 1e-9) {if (o[i] < BOX_MIN[i] || o[i] > BOX_MAX[i]) return true; continue;}
    let t0 = (BOX_MIN[i] - o[i]) / d[i], t1 = (BOX_MAX[i] - o[i]) / d[i], f0 = NEAR_FACE[i];
    if (t0 > t1) {const t = t0; t0 = t1; t1 = t; f0 = FAR_FACE[i];}
    if (t0 > enter) {enter = t0; face = f0;}
    exit = Math.min(exit, t1);
  }
  if (enter > exit || enter <= 0 || enter >= 1) return true;
  return OPEN[face](o[0] + d[0] * enter, o[1] + d[1] * enter, o[2] + d[2] * enter);
}

// ---- the case ---------------------------------------------------------------------
export function createCase7000D(T, {anisotropy = 4, supply = true, verticalMount = false, cableCover = true} = {}) {
  const root = new T.Group(); root.name = 'Corsair 7000D AIRFLOW';
  root.userData = {units: 'mm', dimensions: CASE_7000D_DIMENSIONS, accuracy: 'Outside traced from Corsair\'s straight-on renders; inside partly estimated'};
  const markings = [], sockets = {};
  // The level covers in the pocket: all eight as the case comes, the top two
  // with the vertical mount fitted (VERTICAL_MOUNT_7000D).
  const COVERS = verticalMount ? SLOT_COVERS_7000D.slice(0, VERTICAL_MOUNT_7000D.covers) : SLOT_COVERS_7000D;
  // Smooth satin black steel, the FRAME 5000D's in case-model.js: no grain, a soft sheen.
  const SATIN = {roughness: .36, metalness: .55};
  const coat = new T.MeshStandardMaterial({color: 0x15171a, ...SATIN});
  const inner = new T.MeshStandardMaterial({color: 0x101215, ...SATIN, side: T.DoubleSide});
  const trim = new T.MeshStandardMaterial({color: 0x0e1012, roughness: .45, metalness: .45});
  const rubber = new T.MeshStandardMaterial({color: 0x070809, roughness: .95});
  const plastic = new T.MeshStandardMaterial({color: 0x5d6166, roughness: .7, metalness: 0});
  const yellow = new T.MeshStandardMaterial({color: 0xc6b02c, roughness: .45, metalness: 0, emissive: 0x161402});
  const head = new T.MeshStandardMaterial({color: 0x23262a, roughness: .3, metalness: .55});
  const slot = new T.MeshStandardMaterial({color: 0x000000, roughness: 1});
  const print = new T.MeshStandardMaterial({color: 0x8c9399, roughness: .6, metalness: 0});
  // The steel round every perforated field: as the holes' own material, so the
  // field's edge, which follows the holes, does not show.
  const PERF = {color: 0x15171a, roughness: .5, metalness: .3};
  const perfSteel = new T.MeshStandardMaterial(PERF);
  const filterMap = filterMesh(T, anisotropy);
  const filter = new T.MeshStandardMaterial({color: 0x0b0d0f, roughness: .85, alphaMap: filterMap, transparent: true, opacity: .6,
    depthWrite: false, side: T.DoubleSide});
  filter.userData.tile = [1.1, 1.1];
  // The PSU window: tinted acrylic.
  const acrylic = new T.MeshStandardMaterial({color: 0x0b0f11, roughness: .08, metalness: 0, transparent: true, opacity: .5, depthWrite: false, side: T.DoubleSide});
  // The glass side's pane: clear tempered glass. Clear glass 4 mm
  // thick lets about nine tenths of the light through, every colour alike.
  // The shader takes off what the near face reflects, which grows at a
  // glancing angle (Fresnel: Schlick, F0 0.04); the opacity takes the rest,
  // the far face's reflection and the little the glass itself holds back:
  // (1 - .06) × .96, about .90 straight on. The reflections add light on top
  // of the inside (premultiplied) instead of veiling it, and the pane's own
  // colour is a neutral grey, so it casts no hue. The shader and the polish
  // are case-model.js's glass's; this material is the pane's alone.
  const glass = new T.MeshStandardMaterial({color: 0x101010, roughness: .03, metalness: 0, transparent: true, opacity: .06,
    premultipliedAlpha: true, depthWrite: false, side: T.DoubleSide, envMapIntensity: .62});
  glass.onBeforeCompile = shader => {
    shader.fragmentShader = shader.fragmentShader.replace('#include <opaque_fragment>', `
float glassF = .04 + .96 * pow( 1. - saturate( dot( normal, geometryViewDir ) ), 5. );
float glassThrough = ( 1. - diffuseColor.a ) * ( 1. - glassF );
gl_FragColor = vec4( totalDiffuse * diffuseColor.a + totalSpecular, 1. - glassThrough );`)
      .replace('#include <premultiplied_alpha_fragment>', '');
  };
  // A perforated surface's material: the steel, a little less mirror-like, so
  // the hole edges do not sparkle.
  const meshes = {};
  const holesOf = name => {
    if (meshes[name]) return meshes[name];
    const spec = TRIANGLE_MESHES_7000D[name], pitch = 2 * spec.d;
    const pattern = perforation(T, {pitch, period: spec.a / pitch, res: Math.round(pitch * 7.5 / 8) * 8, anisotropy,
      distance: (x, y) => triangleHoleDistance(spec, x * pitch, y * pitch) / pitch});
    const material = new T.MeshStandardMaterial({...PERF, alphaMap: pattern.alpha, alphaTest: .5, alphaToCoverage: true, side: T.DoubleSide});
    material.userData.tile = pattern.tile; material.userData.spec = spec;
    return (meshes[name] = material);
  };

  // Parts are gathered by material into batches; a batch per group (the case
  // and each panel a view may hide) becomes one mesh.
  const groups = new Map();
  const euler = new T.Euler(), quaternion = new T.Quaternion();
  let current = root;
  function put(material, geometry, position = [0, 0, 0], rotation = [0, 0, 0], scale = 1) {
    const matrix = new T.Matrix4().compose(new T.Vector3(...position), quaternion.setFromEuler(euler.set(...rotation)), new T.Vector3(scale, scale, scale));
    if (!groups.has(current)) groups.set(current, new Map());
    const batches = groups.get(current);
    if (!batches.has(material)) batches.set(material, []);
    batches.get(material).push({geometry, matrix});
  }
  const box = (material, [x0, x1], [y0, y1], [z0, z1]) => put(material, new T.BoxGeometry(x1 - x0, y1 - y0, z1 - z0), [(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2]);
  function rounded(material, [x0, x1], [y0, y1], [z0, z1], radius, axis = 'y') {
    const size = {x: x1 - x0, y: y1 - y0, z: z1 - z0}, [a, b] = {x: ['z', 'y'], y: ['x', 'z'], z: ['x', 'y']}[axis];
    const g = new T.ExtrudeGeometry(roundedRectShape(T, new T.Shape(), 0, 0, size[a], size[b], radius), {depth: size[axis], bevelEnabled: false, curveSegments: 5});
    g.translate(0, 0, -size[axis] / 2);
    if (axis === 'y') g.rotateX(Math.PI / 2); else if (axis === 'x') g.rotateY(Math.PI / 2);
    put(material, g, [(x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2]);
  }
  const FACING = {'+x': [0, Math.PI / 2, 0], '-x': [0, -Math.PI / 2, 0], '+y': [-Math.PI / 2, 0, 0], '-y': [Math.PI / 2, 0, 0], '+z': [0, 0, 0], '-z': [0, Math.PI, 0]};
  // Each facing's local axes as world axes and signs.
  const AXES = {'+x': [['z', -1], ['y', 1]], '-x': [['z', 1], ['y', 1]], '+y': [['x', 1], ['z', -1]], '-y': [['x', 1], ['z', 1]], '+z': [['x', 1], ['y', 1]], '-z': [['x', -1], ['y', 1]]};
  const at = (facing, w) => {const p = [0, 0, 0]; p['xyz'.indexOf(facing[1])] = w; return p;};
  const local = (facing, loop) => {const [[, su], [, sv]] = AXES[facing]; return loop.map(([u, v]) => new T.Vector2(u * su, v * sv));};
  // A sheet in a plane: an outline and its holes in the plane's world
  // coordinates (the facing's two axes in AXES order); `w` is its outer face.
  function sheet(material, facing, w, outline, holes = [], thickness = 0) {
    const shape = new T.Shape(local(facing, outline));
    for (const h of holes) shape.holes.push(new T.Path(local(facing, h)));
    const g = thickness ? new T.ExtrudeGeometry(shape, {depth: thickness, bevelEnabled: false, curveSegments: 4}) : new T.ShapeGeometry(shape, 4);
    if (thickness) g.translate(0, 0, -thickness);
    put(material, g, at(facing, w), FACING[facing]);
    return g;
  }
  // Texture coordinates in millimeters from a lattice origin: `toLattice`
  // takes the plane's world coordinates to the pattern's own (U across the
  // webs, V along them).
  function latticeUV(geometry, facing, spec, toLattice) {
    const [[, su], [, sv]] = AXES[facing], p = geometry.attributes.position, uv = geometry.attributes.uv;
    for (let i = 0; i < p.count; i++) {
      const [U, V] = toLattice(p.getX(i) / su, p.getY(i) / sv);
      uv.setXY(i, U / (2 * spec.d), V / spec.a);
    }
    uv.needsUpdate = true;
  }
  // A field of whole holes: the sheet around it and the perforated plane in it.
  // `frame` is the sheet's outline, `box` the cells' bounds and `keep` their
  // test, both in the pattern's own coordinates, `place` its origin and axes.
  // A point `by` millimeters in from a face at `w`.
  const inward = (facing, w, by) => w + (facing[0] === '-' ? by : -by);
  // The perforated planes of a field's loops (from cellLoops, in the pattern's
  // own coordinates): anticlockwise loops are fields, clockwise ones the steel
  // islands left in them. Returns the fields' outlines and the islands, in
  // the plane's world coordinates.
  function fieldPlanes(name, facing, w, loops, toWorld, toLattice) {
    const material = holesOf(name), spec = material.userData.spec;
    const fields = loops.filter(l => loopArea(l) > 0), islands = loops.filter(l => loopArea(l) < 0);
    const world = l => l.map(([U, V]) => toWorld(U, V));
    for (const field of fields) {
      const shape = new T.Shape(local(facing, world(field)));
      for (const h of islands.filter(isle => inside(isle[0], field))) shape.holes.push(new T.Path(local(facing, world(h))));
      const g = new T.ShapeGeometry(shape, 1);
      latticeUV(g, facing, spec, toLattice);
      put(material, g, at(facing, inward(facing, w, .3)), FACING[facing]);
    }
    return {fields: fields.map(world), islands: islands.map(world)};
  }
  // A field of whole holes in a sheet: `frame` is the sheet's outline in the
  // plane's world coordinates; `box` the cells' bounds and `keep` their test,
  // both in the pattern's own coordinates, which `toWorld` and `toLattice`
  // turn to and from the plane's.
  function holeField(name, facing, w, {frame, frameHoles = [], toWorld, toLattice, box, keep = () => true, thickness = 0, sheetMaterial = perfSteel}) {
    const {fields, islands} = fieldPlanes(name, facing, w, cellLoops(holesOf(name).userData.spec, box, keep), toWorld, toLattice);
    for (const isle of islands) sheet(sheetMaterial, facing, w, isle, [], thickness);
    sheet(sheetMaterial, facing, w, frame, [...fields, ...frameHoles], thickness);
  }
  const marking = (text, width, height, position, rotation, style = {}) => markings.push({parent: root, label: text, width, height, position, rotation, ...style});
  // Screws: a pan head with a cross; a thumbscrew's knurled head.
  const pan = new T.CylinderGeometry(2.6, 2.9, 1.3, 16).rotateX(Math.PI / 2).translate(0, 0, .65);
  const cross = [new T.BoxGeometry(3.1, .5, .5), new T.BoxGeometry(.5, 3.1, .5)].map(g => g.translate(0, 0, 1.25));
  const knurl = new T.CylinderGeometry(4.6, 4.6, 5.5, 24).rotateX(Math.PI / 2).translate(0, 0, 2.75);
  function screw(position, facing, scale = 1) {
    put(head, pan, position, FACING[facing], scale);
    for (const g of cross) put(slot, g, position, FACING[facing], scale);
  }
  const thumbscrew = (position, facing) => put(head, knurl, position, FACING[facing]);
  // A six-faced solid from its corners: the lower four, then the upper four
  // above them in the same order.
  function hexahedron(corners) {
    const quads = [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7]], position = [];
    const c = corners.reduce((s, p) => s.map((v, i) => v + p[i] / 8), [0, 0, 0]);
    for (const q of quads) {
      // Wind each face outward, whichever way the corners were listed.
      const [a, b, d] = [q[0], q[1], q[3]].map(i => new T.Vector3(...corners[i]));
      const n = new T.Vector3().subVectors(b, a).cross(new T.Vector3().subVectors(d, a)), out = new T.Vector3(...corners[q[0]]).sub(new T.Vector3(...c));
      const order = n.dot(out) >= 0 ? q : [...q].reverse();
      for (const i of [0, 1, 2, 0, 2, 3]) position.push(...corners[order[i]]);
    }
    const g = new T.BufferGeometry();
    g.setAttribute('position', new T.Float32BufferAttribute(position, 3));
    g.setAttribute('uv', new T.Float32BufferAttribute(new Float32Array(position.length / 3 * 2), 2));
    g.computeVertexNormals();
    return g;
  }

  // ---- feet: a stamped bar under the front and one under the back, each bent
  // down at both ends into a steel channel on a rubber pad, a black plastic comb
  // in each channel (Corsair's case feet, CC-8900571). Traced from the front
  // (_10) and back (_15) renders across the case, and the cable side (_16) and
  // glass side (_11) along it; the glass side's picture sits about 0.8 mm
  // further back than the cable side's, so the front foot's lengths are the
  // cable side's.
  {
    // Across the case (z, the front view): the bar under the case's floor out
    // to z 64.5; the bend down to the channel's floor at z 96 (its lower edge
    // from y 18 to 2.5, 3 thick); the floor 1.8 thick out to a round corner
    // (radius 5) and the outer wall, 1.8 thick, up to y 17.5. The front render
    // puts the wall's outer face at 124.5, and the case's own side with it:
    // the wall is flush with the side, which Corsair's 248 mm width puts at 124.
    const BAR = [18, FLOOR], BEND = [64.5, 96], LOW = 2.5, SHEET = 1.8, BENT = 3, CORNER = 5, WALL = HALF, WALL_TOP = 17.5;
    const bendLow = z => LOW + (BEND[1] - z) * (BAR[0] - LOW) / (BEND[1] - BEND[0]), bendUp = z => bendLow(z) + BENT;
    // The channel's section across the case: floor, corner and outer wall.
    const channelSection = (() => {
      const r0 = CORNER, r1 = CORNER - SHEET, cz = WALL - CORNER, cy = LOW + CORNER, pts = [[BEND[1], LOW]];
      for (let i = 0; i <= 6; i++) {const t = -Math.PI / 2 + i * Math.PI / 12; pts.push([cz + r0 * Math.cos(t), cy + r0 * Math.sin(t)]);}
      pts.push([WALL, WALL_TOP], [WALL - SHEET, WALL_TOP]);
      for (let i = 6; i >= 0; i--) {const t = -Math.PI / 2 + i * Math.PI / 12; pts.push([cz + r1 * Math.cos(t), cy + r1 * Math.sin(t)]);}
      pts.push([BEND[1], LOW + SHEET]);
      return pts;
    })();
    // A section in the z-y plane (z of this side), drawn along x from x0 to x1.
    const alongX = (material, section, sz, [x0, x1]) => {
      const g = new T.ExtrudeGeometry(new T.Shape(section.map(([z, y]) => new T.Vector2(sz * z, y))), {depth: x1 - x0, bevelEnabled: false, curveSegments: 4});
      put(material, g.rotateY(-Math.PI / 2).translate(x1, 0, 0));
    };
    // The comb: fins 2.5 thick, 6.5 apart, from the floor or the bend up to
    // the case's underside, windows between them down to y 11 (to 4 above
    // the bend over it), the comb's lighter base below the windows.
    const FINS = [[120, 123.5], [113.5, 116], [107, 109.5], [100.5, 103], [94, 96.5], [87.5, 90], [81, 83.5], [74.5, 77]];
    const floorUnder = z => z >= BEND[1] ? LOW + SHEET : bendUp(z);
    const finSection = ([z0, z1]) => z0 >= 120 ? [[z0, 7], [z1, 9], [z1, FLOOR - .2], [z0, FLOOR - .2]]
      : [[z0, floorUnder(z0)], [z1, floorUnder(z1)], [z1, FLOOR - .2], [z0, FLOOR - .2]];
    const BASE_TOP = 11, baseZ = BEND[1] - (BASE_TOP - 4 - BENT - LOW) * (BEND[1] - BEND[0]) / (BAR[0] - LOW);
    const baseSection = [[120, LOW + SHEET], [BEND[1], LOW + SHEET], [74.5, bendUp(74.5)], [74.5, bendUp(74.5) + 4], [baseZ, BASE_TOP], [120, BASE_TOP]];
    // Along the case (x), each foot from its outer end: the bar's two edges,
    // the channel's run, where the bend's inner edge stands at the bar, at
    // y 9.5 and at the floor, the pad's run, the comb's run (the comb's is an
    // estimate: inside the channel, under the bar).
    const FEET = [
      {bar: [236, 267], channel: [243.5, 274.5], inner: [236, 237.5, 243.5], pad: [244.5, 271.5], comb: [245, 266]},
      {bar: [-257.8, -228.2], channel: [-265.4, -235.2], inner: [-228.2, -230.4, -235.5], pad: [-261.8, -236.1], comb: [-257, -236.5]},
    ];
    for (const foot of FEET) {
      const out = foot.channel[0] < 0 ? foot.channel[0] : foot.channel[1], barOut = foot.bar[0] < 0 ? foot.bar[0] : foot.bar[1];
      box(trim, foot.bar, BAR, [-BEND[0], BEND[0]]);
      // The bend's inner edge at height y: near upright down to y 9.5, then a
      // 45-degree corner to the floor.
      const [i0, i1, i2] = foot.inner, innerAt = y => y >= 9.5 ? i1 + (i0 - i1) * (y - 9.5) / (FLOOR - 9.5) : i2 + (i1 - i2) * (y - LOW) / (9.5 - LOW);
      for (const sz of [-1, 1]) {
        // The bend as three slabs across the case; the outer edge is the bar's
        // until the bend drops below the channel's wall, then the channel's end.
        for (const [za, zb, edge] of [[BEND[0], 72, barOut], [72, 84, out], [84, BEND[1], out]]) {
          const corner = (z, y) => [[innerAt(y), y, sz * z], [edge, y, sz * z]];
          const [a0, a1] = corner(za, bendLow(za)), [b0, b1] = corner(zb, bendLow(zb)), [c0, c1] = corner(za, bendUp(za)), [d0, d1] = corner(zb, bendUp(zb));
          put(trim, hexahedron([a0, a1, b1, b0, c0, c1, d1, d0]));
        }
        alongX(trim, channelSection, sz, foot.channel);
        rounded(rubber, foot.pad, [0, LOW], sz > 0 ? [97.5, 116.5] : [-116.5, -97.5], 1);
        for (const fin of FINS) alongX(rubber, finSection(fin), sz, foot.comb);
        alongX(plastic, baseSection, sz, [foot.comb[0] + 1, foot.comb[1] - 1]);
      }
    }
  }

  // ---- floor: steel, its vent under the power supply (estimated) ----------------
  holeField('rear', '-y', FLOOR, {
    frame: rectLoop(REAR + 1, 245.5, -HALF + 1, HALF - 1), toWorld: (U, V) => [V - 150, U], toLattice: (x, z) => [z, x + 150],
    box: [-68, 68, -256 + 150, -52 + 150], keep: () => true, thickness: 1,
  });

  // ---- front: the bezel's two pillars with their chamfers and end caps, the
  // airflow panel between them, its filter, the sails, the I/O bar on top.
  // From the front render: each pillar's flat outer strip to z 116.25, its
  // front edge rounded off (the thin highlight up it, about 1 mm), the chamfer
  // in to z 95, where a dark gap shows the panel's edge (94.3 in the render). How deep the
  // chamfer goes (to the panel's face, 8 mm) is an estimate.
  const PANEL = 267, BEZEL = 245.5, STRIP = 116.25, INNER = 95, EDGE = 1;
  // The end caps stop at z 96, their inner corner rounded, a dark slot to the
  // panel. The top cap is an L-shaped flange (Corsair's close-up _13): one leg
  // over the outer strip, one across the front, the chamfer's triangular top
  // lower down inside it; the front leg's depth (7 mm) is an estimate.
  const CAP_END = 96, CAP_TOP = 593, CAP_BOTTOM = 31.6, CAP_LEG = 7;
  for (const sz of [-1, 1]) {
    const section = [[BEZEL, 124], [FRONT - EDGE, 124], [FRONT, 124 - EDGE], [FRONT, STRIP], [PANEL, INNER], [BEZEL, INNER]].map(([x, z]) => new T.Vector2(x, -sz * z));
    const g = new T.ExtrudeGeometry(new T.Shape(section), {depth: CAP_TOP - CAP_BOTTOM, bevelEnabled: false});
    g.rotateX(-Math.PI / 2); g.translate(0, CAP_BOTTOM, 0);
    put(coat, g);
    // A cap's face across the pillar (z, y), its corner at the slot rounded,
    // drawn along x.
    const cap = ([y0, y1], low, [x0, x1]) => {
      const r = 1.5, outline = low
        ? [[124, y0], [124, y1], [CAP_END, y1], ...arc(CAP_END + r, y0 + r, r, Math.PI, Math.PI * 1.5, 4)]
        : [[124, y1], [124, y0], [CAP_END, y0], ...arc(CAP_END + r, y1 - r, r, Math.PI, Math.PI / 2, 4)];
      const geometry = new T.ExtrudeGeometry(new T.Shape(outline.map(([z, y]) => new T.Vector2(sz * z, y))), {depth: x1 - x0, bevelEnabled: false, curveSegments: 4});
      put(coat, geometry.rotateY(-Math.PI / 2).translate(x1, 0, 0));
    };
    cap([CAP_TOP, TOP], true, [FRONT - CAP_LEG, FRONT]);
    box(coat, [BEZEL, FRONT - CAP_LEG], [CAP_TOP, TOP], sz > 0 ? [STRIP, 124] : [-124, -STRIP]);
    cap([FLOOR, CAP_BOTTOM], false, [BEZEL, FRONT]);
    // The slot between each cap and the panel reads black in the render.
    for (const y of [[CAP_TOP - 2, TOP], [FLOOR, CAP_BOTTOM + 2]]) box(slot, [PANEL - 9, PANEL - 8], y, sz > 0 ? [94.5, CAP_END] : [-CAP_END, -94.5]);
  }
  // The I/O bar: its top face, the front lip over the panel, the sockets.
  // From Corsair's straight-on render of the I/O panel (CC-8900545), scaled
  // by its width to the bar's 188 mm in the front render (_10): the face is
  // 37 mm deep, so it meets the top panel at 238; the sockets' centres stand
  // 15.5 mm in from that seam, the printed signs 29.6 mm. In a plane facing
  // up, `sheet` takes (x, z). The same steel as the top panel, which it
  // matches in every picture.
  const IO_SEAM = 238, IO_SIGNS = IO_SEAM + 29.6;
  box(perfSteel, [IO_SEAM, PANEL], [593, IO_TOP], [-94, 94]);
  // The seam with the top panel: a dark hairline.
  sheet(slot, '+y', IO_TOP + .02, rectLoop(IO_SEAM, IO_SEAM + .6, -94, 94));
  // Its front lip (the front's part): the bar's top runs forward over the
  // panel to x 274.5 and turns down 6.2 mm, as wide as the panel (front
  // render; the close-ups _13 and _14 show it standing forward, nearly level
  // with the caps). A 1 mm black line under it, y 592.3 to 593.3 in the front
  // render. The bar's own steel, so the top reads as one piece.
  box(perfSteel, [PANEL - 1.5, 274.5], [593.3, IO_TOP], [-94.5, 94.5]);
  box(slot, [PANEL - 4, PANEL - 3], [591, 594.5], [-94.5, 94.5]);
  // A printed sign, made of strokes: each [x0, x1, z0, z1] from the sign's centre.
  const sign = (strokes, x, z) => {for (const [x0, x1, z0, z1] of strokes) sheet(print, '+y', IO_TOP + .03, rectLoop(x + x0, x + x1, z + z0, z + z1));};
  const arcStroke = (x, z, r, w, a0, a1, n = 10, y = IO_TOP + .03) => {
    const outer = arc(x, z, r + w / 2, a0, a1, n), innerArc = arc(x, z, r - w / 2, a1, a0, n);
    sheet(print, '+y', y, [...outer, ...innerArc]);
  };
  // A straight stroke `w` wide from (x0, z0) to (x1, z1).
  const segment = (x0, z0, x1, z1, w) => {
    const l = Math.hypot(x1 - x0, z1 - z0), nx = -(z1 - z0) / l * w / 2, nz = (x1 - x0) / l * w / 2;
    sheet(print, '+y', IO_TOP + .03, [[x0 + nx, z0 + nz], [x1 + nx, z1 + nz], [x1 - nx, z1 - nz], [x0 - nx, z0 - nz]]);
  };
  // The USB sign, read from the front: a line across with a ring at its
  // start and an arrow at its end, two short branches off it.
  const usbSign = (x, z) => {
    sign([[-.25, .25, -3.9, 3.2], [-1.25, -.25, -1.3, -1.0], [.25, 1.25, .4, .7], [-1.25, -1, -1.3, .3], [1, 1.25, .4, 1.9]], x, z);
    sheet(print, '+y', IO_TOP + .03, circleLoop(x, z + 3.3, .55, 10));
    sheet(print, '+y', IO_TOP + .03, [[x - .8, z - 3.4], [x + .8, z - 3.4], [x, z - 4.3]]);
  };
  for (const port of FRONT_IO_7000D) {
    const [x, y, z] = port.position;
    if (port.kind === 'usb-a') {
      // 13.3 by 6 mm with a bright metal rim; the yellow tongue toward the glass side.
      sheet(print, '+y', y + .01, rectLoop(x - 6.65, x + 6.65, z - 3, z + 3, .5));
      sheet(slot, '+y', y + .02, rectLoop(x - 6.3, x + 6.3, z - 2.65, z + 2.65, .3));
      sheet(yellow, '+y', y + .03, rectLoop(x - 5.4, x + 5.8, z - .7, z + 1.5));
      usbSign(IO_SIGNS, z);
    } else if (port.kind === 'usb-c') {
      sheet(print, '+y', y + .01, rectLoop(x - 4.5, x + 4.5, z - 1.9, z + 1.9, 1.85));
      sheet(slot, '+y', y + .02, rectLoop(x - 4.1, x + 4.1, z - 1.45, z + 1.45, 1.4));
      usbSign(IO_SIGNS, z);
    } else if (port.kind === 'audio') {
      sheet(head, '+y', y + .01, circleLoop(x, z, 3.2));
      sheet(slot, '+y', y + .02, circleLoop(x, z, 1.7));
      // The headset sign: a microphone leaning toward the back, a slash, headphones.
      segment(IO_SIGNS + 1.3, z + 3.6, IO_SIGNS - .5, z + 1.9, .5);
      sheet(print, '+y', IO_TOP + .03, circleLoop(IO_SIGNS - .9, z + 1.6, .75, 10));
      segment(IO_SIGNS + 1.4, z + .6, IO_SIGNS - 1.4, z - .4, .45);
      arcStroke(IO_SIGNS + .3, z - 2.6, 1.6, .55, Math.PI * .1, Math.PI * 1.9, 12);
    } else {
      // Power: a 13.2 mm black key; reset: a 6.7 mm one.
      const s = port.id === 'front-power' ? 6.6 : 3.35;
      rounded(rubber, [x - s, x + s], [y - .5, y + .5], [z - s, z + s], port.id === 'front-power' ? 1.5 : 1);
      if (port.id === 'front-power') {
        // The power sign on the key: a ring 7.8 mm across, open toward the
        // back, and its bar from the gap to the middle.
        arcStroke(x, z, 3.5, .8, -Math.PI * .75, Math.PI * .75, 16, y + .52);
        sheet(print, '+y', y + .52, rectLoop(x - 4.3, x + .5, z - .45, z + .45));
      } else {
        // The reset sign: an arrow bent round, in front of the key.
        arcStroke(IO_SIGNS, z, 1.9, .5, -Math.PI * .95, Math.PI * .65, 12);
        const [hx, hz] = [IO_SIGNS + 1.9 * Math.cos(Math.PI * .65), z + 1.9 * Math.sin(Math.PI * .65)];
        sheet(print, '+y', IO_TOP + .03, [[hx - .9, hz + .2], [hx + .5, hz + .9], [hx + .3, hz - .8]]);
      }
    }
    const words = {'usb-a': 'USB-A port', 'usb-c': 'USB-C port', audio: 'headset jack'}[port.kind];
    if (words) sockets[port.id] = {position: [x, y, z], outward: [0, 1, 0], kind: port.kind, name: `the front ${words}${port.id.match(/\d$/) ? ' ' + port.id.slice(-1) : ''}`};
  }
  // The airflow panel, its own group so a view can take it off.
  const front = new T.Group(); front.name = 'Front airflow panel'; root.add(front);
  current = front;
  {
    // The field of whole holes, laid over the front render and the panel's own
    // render (CC-8900559): a crossing on the middle at y PHASE, rows down to
    // y 53.5, and a house-shaped gap over the sails (no cell whose centre is
    // within 11 of the middle and below y 71).
    const PHASE = 2.55, TOP_EDGE = 592.3;
    holeField('front', '+x', PANEL, {
      frame: rectLoop(-94.5, 94.5, 22.2, TOP_EDGE), toWorld: (U, V) => [U, V + PHASE], toLattice: (z, y) => [z, y - PHASE], thickness: 1,
      box: [-72.6, 72.6, 53 - PHASE, 552 - PHASE], keep: (U, V) => !(Math.abs(U) < 11 && V + PHASE < 71),
    });
    // Its folded sides, so no gap shows past the chamfers.
    for (const sz of [-1, 1]) box(perfSteel, [PANEL - 9, PANEL - 1], [22.2, TOP_EDGE], sz > 0 ? [93.7, 94.5] : [-94.5, -93.7]);
    // Corsair's sails, the emblem of its logo, traced from the same emblem as
    // case-fans.js's (a box one wide, centred, y up): three pennants, then the
    // hull with its three sails. Laid over the front render: 13.6 wide, its
    // hull's point at z 7.2, y 56.6; printed a soft grey, about twice the
    // panel's shade there, not white.
    const SAIL_PATHS = [
      'M.035,.474C.035,.474 .113,.315 .099,.249C.099,.249 .303,.183 .325,.074C.325,.074 .437,.221 .035,.474',
      'M-.044,.236C-.026,.193 -.013,.148 -.003,.103L-.119,.147C-.108,.217 -.177,.324 -.177,.324',
      'M-.25,.126C-.236,.089 -.224,.051 -.215,.012L-.32,.038C-.309,.109 -.376,.194 -.376,.194',
      'M-.022,.296C-.022,.296 .446,-.032 .477,-.16C.5,-.256 .432,-.344 .432,-.344C.432,-.344 .396,-.094 -.5,-.474'
        + 'C-.407,-.374 -.361,-.24 -.373,-.104C-.378,-.048 -.393,.006 -.417,.057L-.207,-.055C-.207,-.058 -.207,-.061 -.206,-.065'
        + 'C-.199,-.147 -.205,-.23 -.225,-.31C-.18,-.216 -.161,-.112 -.171,-.009C-.176,.054 -.192,.116 -.217,.173L.007,.024'
        + 'C.008,.016 .008,.009 .009,.001C.018,-.089 .01,-.181 -.015,-.268C.081,-.091 .078,.122 -.022,.296',
    ];
    const sailShapesFront = SAIL_PATHS.map(path => {
      const shape = new T.Shape();
      for (const [, op, args] of path.matchAll(/([MLC])([^MLC]+)/g)) {
        const v = args.trim().split(/[ ,]/).map(Number);
        if (op === 'M') shape.moveTo(...v); else if (op === 'L') shape.lineTo(...v); else shape.bezierCurveTo(...v);
      }
      return shape;
    });
    const sailPrint = new T.MeshStandardMaterial({color: 0x3a3e42, roughness: .6, metalness: 0});
    put(sailPrint, new T.ShapeGeometry(sailShapesFront, 8), [PANEL + .06, 63, .24], FACING['+x'], 13.6);
    sheet(filter, '+x', 262, rectLoop(-93, 93, 24, 590));
  }
  current = root;

  // ---- top: the airflow panel behind the I/O bar, its filter, its release
  // tab; the sunk channel along each long edge, its mesh, the yellow latch.
  // The panel from Corsair's straight-on render of it (CC-8900553), 4.631
  // px/mm from its 188.3 mm width (the front render _10 and the back _15
  // agree to 0.3 mm): 497.9 mm long, from the I/O bar's seam back to 4.6 mm
  // short of the back face (in _15 the inside shows under its rear edge).
  // Its holes: 14 whole bands, ends 24.8 and 24.6 mm in from the panel's,
  // the crossings on the middle web at 197.53 + k * a. The channels from the
  // angled renders (_13, _14, the white _15) and the straight-on front (the
  // pillar cap's wedge, _10) and back (their rear walls, _15). Estimates:
  // the channels' floor and its slope (to about 1 mm), where their mesh
  // starts at the back, the latch's place and shape, how proud the tab stands.
  // Its face is level with the bar's, 0.5 mm under the side panels' edges
  // (_10, _15).
  const TOP_PANEL = [IO_SEAM - 497.9, IO_SEAM], TOP_HALF = 94.15, TOP_FACE = IO_TOP, TOP_CROSS = 197.53 - 18 * TRIANGLE_MESHES_7000D.top.a;
  const top = new T.Group(); top.name = 'Top airflow panel'; root.add(top);
  current = top;
  holeField('top', '+y', TOP_FACE, {
    frame: rectLoop(TOP_PANEL[0], TOP_PANEL[1], -TOP_HALF, TOP_HALF), toWorld: (U, V) => [V + TOP_CROSS, -U], toLattice: (x, nz) => [-nz, x - TOP_CROSS], thickness: 1,
    box: [-72.5, 72.5, -18 * TRIANGLE_MESHES_7000D.top.a - .3, 19 * TRIANGLE_MESHES_7000D.top.a + .3], keep: () => true,
  });
  // Its folded sides and rear edge.
  for (const sz of [-1, 1]) box(perfSteel, TOP_PANEL, [593, TOP_FACE - 1], sz > 0 ? [TOP_HALF - .8, TOP_HALF] : [-TOP_HALF, -TOP_HALF + .8]);
  sheet(filter, '+y', 597, rectLoop(TOP_PANEL[0] + 4, TOP_PANEL[1] - 4, -90, 90));
  // The release tab: grey plastic over the glass-side edge near the back,
  // CORSAIR printed along it; a shade lighter than the steel in _14.
  const TAB = [TOP_PANEL[0] + 33.9, TOP_PANEL[0] + 83];
  rounded(head, TAB, [TOP_FACE - .2, TOP], [82.4, 95.1], 2);
  marking('CORSAIR', 23, 2.6, [(TAB[0] + TAB[1]) / 2, TOP + .02, 87.8], [-Math.PI / 2, 0, 0], {color: '#c9ced3', font: '500 64px system-ui,sans-serif'});
  current = root;
  // The channels: the panel's side and the bar's end inside, a floor rising
  // outward, a low wall outside under the side panel's edge, a wall at full
  // height at the back; down the floor a fine mesh strip on black.
  const CH = [94.8, 115.4], FLOOR_Y = [583.5, 593.2], CH_ENDS = [REAR, BEZEL], slope = Math.atan2(FLOOR_Y[1] - FLOOR_Y[0], CH[1] - CH[0]);
  const floorAt = z => FLOOR_Y[0] + (z - CH[0]) * Math.tan(slope);
  const plate = (material, [z0, z1], lift, x0 = CH_ENDS[0], x1 = CH_ENDS[1], sz = 1) => {
    const width = Math.hypot(z1 - z0, floorAt(z1) - floorAt(z0)), g = new T.BoxGeometry(x1 - x0, .8, width);
    put(material, g, [(x0 + x1) / 2, (floorAt(z0) + floorAt(z1)) / 2 - .4 + lift, sz * (z0 + z1) / 2], [-sz * slope, 0, 0]);
  };
  for (const sz of [-1, 1]) {
    const zs = (a, b) => sz > 0 ? [a, b] : [-b, -a];
    box(coat, CH_ENDS, [FLOOR_Y[0] - 1, TOP - 1], zs(CH[0] - .6, CH[0]));
    box(coat, CH_ENDS, [FLOOR_Y[1] - 1, TOP - 1], zs(CH[1] - .5, CH[1]));
    box(coat, [REAR, REAR + 1.2], [FLOOR_Y[0] - 1, TOP - .5], zs(CH[0], CH[1]));
    plate(coat, CH, 0, undefined, undefined, sz);
    plate(slot, [CH[0] + 2.2, CH[1] - 2.2], .05, REAR + 14, BEZEL - 2, sz);
    plate(filter, [CH[0] + 2.2, CH[1] - 2.2], .25, REAR + 14, BEZEL - 2, sz);
  }
  // The yellow latch: a small lever lying in the glass-side channel beside the tab.
  {
    const z0 = 107, z1 = 111, x0 = TAB[0] + 8, x1 = TAB[0] + 22;
    put(yellow, hexahedron([[x0, floorAt(z0), z0], [x1, floorAt(z0), z0], [x1, floorAt(z1), z1], [x0, floorAt(z1), z1],
      [x0, floorAt(z0) + 2.5, z0], [x1, floorAt(z0) + 5.5, z0], [x1, floorAt(z1) + 5.5, z1], [x0, floorAt(z1) + 2.5, z1]]));
  }

  // ---- glass side: the clear pane on its rear hinges, its black border ---------
  // From the glass-side render (_11): the pane runs from -266 to 243.25 and
  // from 19.75 (it hangs below the steel frame, whose bottom is at 22 in _12)
  // to 599.5, corners rounded 1 mm; its black border is 20 mm on every edge,
  // its inner corners nearly sharp. Corsair's panel render (CC-8900547) seen
  // from inside: a rolled steel channel along the top (about 14 mm tall) and
  // the bottom (about 12.5 mm), and on the front edge two steel strips with a
  // ball stud each, the catch it closes on. Nothing on the outside: no handle,
  // no thumbscrew. The glass is 4 mm thick (TechPowerUp). Estimates: how deep
  // the channels reach into the case (4 mm), the strips' thickness and the
  // studs' length.
  const glassPanel = new T.Group(); glassPanel.name = 'Tempered glass side panel'; root.add(glassPanel);
  current = glassPanel;
  const GLASS = GLASS_7000D.x, GLASS_Y = GLASS_7000D.y, FRIT = 20, PANE_OUT = GLASS_7000D.outer, PANE_IN = PANE_OUT - GLASS_7000D.thickness;
  const paneLoop = rectLoop(GLASS[0], GLASS[1], GLASS_Y[0], GLASS_Y[1], 1);
  sheet(glass, '+z', PANE_OUT, paneLoop);
  // The pane's polished edge, all round, so it reads in an angled view; the
  // face stays one layer of glass.
  {
    const p = [];
    paneLoop.forEach(([x0, y0], i) => {
      const [x1, y1] = paneLoop[(i + 1) % paneLoop.length];
      p.push(x0, y0, PANE_IN, x1, y1, PANE_IN, x1, y1, PANE_OUT, x0, y0, PANE_IN, x1, y1, PANE_OUT, x0, y0, PANE_OUT);
    });
    const edge = new T.BufferGeometry();
    edge.setAttribute('position', new T.Float32BufferAttribute(p, 3));
    edge.setAttribute('uv', new T.Float32BufferAttribute(new Float32Array(p.length / 3 * 2), 2));
    edge.computeVertexNormals();
    put(glass, edge);
  }
  // The border, printed on the pane's inner face: thick enough to show from inside too.
  sheet(trim, '+z', PANE_IN - .05, paneLoop, [rectLoop(GLASS[0] + FRIT, GLASS[1] - FRIT, GLASS_Y[0] + FRIT, GLASS_Y[1] - FRIT, 1)], .3);
  // The rolled channels along the top and the bottom, behind the glass, the
  // pane's length; their outer edge is rounded where it shows from above.
  for (const [y0, y1, up] of [[586, TOP, 1], [GLASS_Y[0], 32.25, -1]]) {
    const z0 = PANE_IN - 4, z1 = PANE_IN - .05, r = 3.5, s = new T.Shape();
    const [yb, ye] = up > 0 ? [y0, y1] : [y1, y0];
    s.moveTo(z1, yb); s.lineTo(z1, ye - up * .8); s.quadraticCurveTo(z1, ye, z1 - .8, ye);
    s.lineTo(z0 + r, ye); s.quadraticCurveTo(z0, ye, z0, ye - up * r); s.lineTo(z0, yb); s.lineTo(z1, yb);
    const length = GLASS[1] - GLASS[0] - 2;
    put(trim, new T.ExtrudeGeometry(s, {depth: length, bevelEnabled: false, curveSegments: 4}).rotateY(-Math.PI / 2), [GLASS[1] - 1, 0, 0]);
  }
  // The catch: two strips inside the front edge, a ball stud on each.
  for (const [y0, y1, stud] of [[411.2, 511.3, 454.6], [108.7, 205.5, 167.2]]) {
    sheet(trim, '+z', PANE_IN - .35, rectLoop(224.85, 241.95, y0, y1, 8), [], 1);
    put(trim, new T.CylinderGeometry(2.4, 2.4, 4, 12).rotateX(Math.PI / 2), [235.7, stud, PANE_IN - 3.35]);
  }
  current = root;
  // The dark recess between the pane's front edge and the bezel pillar
  // (_11: near black from 243.5 to the pillar; _12: the frame ends at 239.5).
  box(slot, [239.5, BEZEL], [FLOOR, 599], [113, 114]);

  // ---- cable side: solid steel, its vent strip over the tray's fan mount -------
  // The panel's edges from the case's render (_16): front 243.5, back -265,
  // bottom 20.7, top 599.5 (the top's own edge shows above it). Its folds,
  // hinge tabs and inner face from Corsair's renders of the panel itself
  // (CC-8900549, outer and inner face, 3.976 px/mm from its outline).
  // Estimates: how deep the folds and the tabs reach in (to the top fold's
  // 7.3 mm), and how far the catches and the strips stand off the inner face.
  const cablePanel = new T.Group(); cablePanel.name = 'Solid steel side panel'; root.add(cablePanel);
  current = cablePanel;
  {
    const F = 243.5, R = -265, B = 20.7, U = 599.5, OUT = -HALF, IN = -116.7, BEND = .8;
    // The vent: the lattice's crossing at 207.45, 560.6, the holes fitted to
    // the render's.
    const VENT = [207.45, 560.6];
    holeField('side', '-z', OUT, {
      frame: rectLoop(R + BEND, F - BEND, B + BEND, U - BEND), toWorld: (u, v) => [u + VENT[0], v + VENT[1]], toLattice: (x, y) => [x - VENT[0], y - VENT[1]],
      box: [85.5 - 207.45, 220.9 - 207.45, 57 - 561.45, 564 - 561.45], keep: () => true, thickness: 1,
    });
    // The rounded bends at the four edges, as a narrow slope each (the
    // render's shaded band just in from every edge), and the folds back
    // from them into the case.
    const slope = Math.SQRT2 * BEND, off = .15 / Math.SQRT2, mid = OUT + BEND / 2, len = (a, b) => b - a;
    put(perfSteel, new T.BoxGeometry(slope, len(B, U), .3), [F - BEND / 2 - off, (B + U) / 2, mid + off], [0, -Math.PI / 4, 0]);
    put(perfSteel, new T.BoxGeometry(slope, len(B, U), .3), [R + BEND / 2 + off, (B + U) / 2, mid + off], [0, Math.PI / 4, 0]);
    put(perfSteel, new T.BoxGeometry(len(R, F), slope, .3), [(R + F) / 2, B + BEND / 2 + off, mid + off], [-Math.PI / 4, 0, 0]);
    put(perfSteel, new T.BoxGeometry(len(R, F), slope, .3), [(R + F) / 2, U - BEND / 2 - off, mid + off], [Math.PI / 4, 0, 0]);
    box(perfSteel, [F - 1, F], [B, U], [OUT + BEND, IN]);
    box(perfSteel, [R, R + 1], [B, U], [OUT + BEND, IN]);
    box(perfSteel, [R, F], [B, B + 1], [OUT + BEND, IN]);
    box(coat, [R, F], [U - 1.2, U], [OUT + BEND, IN]);
    // The inner face's hems: a flat one along the top, a strip down the front.
    box(perfSteel, [R, F], [U - 7.8, U - 1.2], [OUT + 1, OUT + 1.6]);
    box(perfSteel, [F - 3, F - 1], [51, U - 7.8], [OUT + 1, OUT + 1.6]);
    // The hinge strip down the back of the inner face, its screw by the top
    // tab, and the two tabs: steel bent into a hook round each hinge pin,
    // standing 9.6 mm behind the back edge.
    box(perfSteel, [R, R + 20.1], [59.8, 557], [OUT + 1, OUT + 2]);
    put(coat, pan, [R + 15.6, 542.8, OUT + 2], FACING['+z'], .6);
    const r0 = (IN - OUT) / 2, cx = -274.6 + r0, cz = (IN + OUT) / 2;
    const hook = [[R, OUT], ...arc(cx, cz, r0, -Math.PI / 2, -Math.PI * 1.5, 10), [cx + 2.5, IN], [cx + 2.5, IN - 1],
      ...arc(cx, cz, r0 - 1, Math.PI / 2, Math.PI * 1.5, 10), [R, OUT + 1]];
    for (const [y0, y1] of [[528.4, 556.8], [61.1, 88.8]]) sheet(perfSteel, '+y', y1, hook, [], y1 - y0);
    // The front's two catches on the inner face: a strip with rounded ends,
    // a block and a ball on it at each.
    rounded(perfSteel, [222.9, 239.3], [113, 505], [OUT + 1, OUT + 2], 8, 'z');
    for (const y of [451, 164.5]) {
      box(coat, [223.5, 238.7], [y - 9, y + 9], [OUT + 2, OUT + 4]);
      put(coat, new T.SphereGeometry(2.2, 10, 6), [235.5, y, OUT + 4.6]);
    }
    // The filter behind the strip, lowered with the holes; its size is an
    // estimate (a review photo shows it reaching further, but only at an angle).
    sheet(filter, '-z', -121.5, rectLoop(84, 223, 51, 569));
  }
  current = root;
  // Behind the gap between the panel and the bezel, the case's front flange
  // in shadow: black in the render.
  box(slot, [243.5, BEZEL], [20.7, 599.5], [-119, -118.6]);

  // ---- hinges: both side panels swing on two hinges at the back ----------------
  // On the back, a plate under each hinge with its three screws (drawn with
  // the rear, below). Behind the back the case's half of each hinge: a knuckle, the
  // lower part only (the upper part is the side panel's own bent tab, drawn
  // with the panel), and above it an upright rib that ends in a hook (the
  // glass side render without its glass). Heights from the side renders,
  // which show the knuckles straight on; the back render reads about 1.2 %
  // taller there. Estimates: how far the rib and the bumps stand out.
  {
    const KZ = 111.7, KX = -270.4, KR = 4.5;
    const hinges = [{knuckle: [500, 529.5], hook: 559}, {knuckle: [34.5, 63.3], hook: 92.7}];
    const barrel = new T.CylinderGeometry(KR, KR, 1, 24), ring = new T.CylinderGeometry(3, 3, .8, 16);
    for (const sz of [-1, 1]) for (const {knuckle: [k0, k1], hook} of hinges) {
      const zs = (a, b) => sz > 0 ? [a, b] : [-b, -a];
      put(trim, barrel.clone().scale(1, k1 - k0, 1), [KX, (k0 + k1) / 2, sz * KZ]);
      put(plastic, ring, [KX, k0 - .4, sz * KZ]);
      // Two small bumps on the knuckle's back, toward the middle.
      for (const f of [.31, .69]) rounded(trim, [KX - KR - .1, KX - 1], [k0 + f * (k1 - k0) - 1.65, k0 + f * (k1 - k0) + 1.65], zs(KZ - 4.6, KZ + .7), 1.2, 'x');
      // The web from the knuckle to the back, the rib above it and its hook.
      box(coat, [KX, REAR], [k0, k1], zs(KZ - 4.2, KZ));
      box(coat, [-273, REAR], [k1, hook], zs(104.7, 108));
      box(coat, [-275, -273], [hook - 4, hook], zs(104.7, 108));
    }
  }

  // ---- rear, from the straight-on rear render ---------------------------------
  // Measured on the render's pixels: every edge by a profile across it, the
  // patterns by fitting them to the holes. The steel is pressed: the fan
  // grille, its pads, the vent, the vertical slots' plate and the power
  // supply's plate sit a little in from the face, each behind a sloped rim
  // that reads as a crease; the I/O window and the eight slots are deeper, in
  // their pocket. Estimates: every depth but the pocket's (how far each field
  // is pressed in, how far the ribs, the bracket's lip and the thumbscrews
  // stand out).
  {
    const X = REAR, IN = by => X + by;
    // A sloped strip between two lines of points on the back, `outer` at the
    // face `w0` and `inner` at `w1` (each point [z, y]); closed when asked.
    const band = (material, outer, inner, w0, w1, closed = true) => {
      const p = [], n = outer.length, last = closed ? n : n - 1;
      for (let i = 0; i < last; i++) {
        const j = (i + 1) % n, a = [w0, outer[i][1], outer[i][0]], b = [w0, outer[j][1], outer[j][0]], c = [w1, inner[j][1], inner[j][0]], d = [w1, inner[i][1], inner[i][0]];
        for (const tri of [[a, b, c], [a, c, d]]) {
          const [u, v, w] = tri, nx = (v[1] - u[1]) * (w[2] - u[2]) - (v[2] - u[2]) * (w[1] - u[1]);
          p.push(...(nx > 0 ? [u, w, v] : tri).flat());
        }
      }
      const g = new T.BufferGeometry();
      g.setAttribute('position', new T.Float32BufferAttribute(p, 3));
      g.setAttribute('uv', new T.Float32BufferAttribute(new Float32Array(p.length / 3 * 2), 2));
      g.computeVertexNormals();
      put(material, g);
    };
    // A pressed field: its crease `outer` (a hole in the face), the slope in to
    // `inner` at depth `depth`, and the field's floor with its own holes.
    const pressed = (outer, inner, depth, holes = [], material = perfSteel) => {
      band(material, outer, inner, X, IN(depth));
      sheet(material, '-x', IN(depth), inner, holes, .8);
    };
    // Round a polygon's corners (each corner its own radius, inside corners too).
    const roundCorners = (pts, radii, n = 4) => pts.flatMap((P, i) => {
      const A = pts[(i + pts.length - 1) % pts.length], B = pts[(i + 1) % pts.length], r = radii[i];
      const l1 = Math.hypot(P[0] - A[0], P[1] - A[1]), l2 = Math.hypot(B[0] - P[0], B[1] - P[1]);
      const d1 = [(P[0] - A[0]) / l1, (P[1] - A[1]) / l1], d2 = [(B[0] - P[0]) / l2, (B[1] - P[1]) / l2];
      if (r <= 0) return [P];
      const C = [P[0] - d1[0] * r + d2[0] * r, P[1] - d1[1] * r + d2[1] * r];
      return Array.from({length: n + 1}, (_, k) => {const t = k / n * Math.PI / 2, c = Math.cos(t), s = Math.sin(t); return [C[0] - d2[0] * r * c + d1[0] * r * s, C[1] - d2[1] * r * c + d1[1] * r * s];});
    });
    // A plus: a band `a` half wide and `b` half tall over one `c` half wide and
    // `e` half tall, its outer corners rounded `r`, its inner ones `ri`.
    const plus = (cz, cy, a, b, c, e, r, ri) => roundCorners([[a, b], [-a, b], [-a, e], [-c, e], [-c, -e], [-a, -e], [-a, -b], [a, -b], [a, -e], [c, -e], [c, e], [a, e]].map(([z, y]) => [cz + z, cy + y]),
      [r, r, ri, r, r, ri, r, r, ri, r, r, ri]);
    // A perforated plane: the pattern `name` over `loop`, `toLattice` taking
    // the back's (z, y) to the pattern's own (U across the webs, V along them).
    const perf = (name, loop, w, toLattice) => {
      const material = holesOf(name), g = new T.ShapeGeometry(new T.Shape(local('-x', loop)), 1);
      latticeUV(g, '-x', material.userData.spec, toLattice);
      put(material, g, at('-x', w), FACING['-x']);
    };
    const rivet = (z, y) => put(perfSteel, new T.CylinderGeometry(2.9, 3.2, .5, 20).rotateZ(Math.PI / 2), [X - .25, y, z]);

    // The fan grille: a plus-shaped field pressed in, its holes cut by straight
    // edges; the pattern has a crossing on (40.8, 420.4). Its centre is the
    // render's, which the rear mount is placed from too.
    const fan = REAR_FAN_7000D;
    const grilleHoles = plus(...fan, 35.75, 67.2, 64.8, 40.5, 1.5, 1.5);
    pressed(plus(...fan, 42.15, 72.95, 69.25, 42.2, 5, 4), plus(...fan, 40.65, 71.45, 67.75, 40.7, 3.5, 5.5), 1, [grilleHoles]);
    perf('rear', grilleHoles, IN(1.3), (z, y) => [z - 40.8, y - 420.4]);
    // Its four pressed corner pads, each with an upright slot for a 120 mm
    // fan's screw and one for a 140 mm fan's, the screw in the outer slot.
    const pads = [[-1, 1], [1, 1], [-1, -1], [1, -1]].map(([su, sv]) => ({su, sv, z: fan[0] + su * 57.65, y: fan[1] + sv * 59.5}));
    for (const {su, sv, z, y} of pads) {
      const [s0, s1] = sv > 0 ? [fan[1] + 50, fan[1] + 69] : [fan[1] - 69, fan[1] - 50];
      const slots = [52.55, 62.55].map(o => rectLoop(fan[0] + su * o - 2.25, fan[0] + su * o + 2.25, s0, s1, 2.25));
      pressed(rectLoop(z - 11.15, z + 11.15, y - 13, y + 13, 5), rectLoop(z - 9.95, z + 9.95, y - 11.8, y + 11.8, 3.8), .8, slots);
      const at_ = [X - .6, fan[1] + sv * 62.5, fan[0] + su * 62.6];
      if (su > 0) {put(plastic, pan, at_, FACING['-x'], 1.3); for (const g of cross) put(slot, g, at_, FACING['-x'], 1.3);} else screw(at_, '-x', 1.3);
    }

    // The top vent: a field pressed in, the holes cut square; a crossing on (0, 530).
    const ventHoles = rectLoop(-79.25, 79.25, 506.4, 553.5, .8);
    pressed(rectLoop(-82.1, 82.1, 503.4, 556.9, 3, 3), rectLoop(-80.6, 80.6, 504.9, 555.4, 1.5, 3), 1, [ventHoles]);
    perf('rear', ventHoles, IN(1.3), (z, y) => [z, y - 530]);

    // The I/O window and the eight horizontal slots are set in one L-shaped
    // pocket (see "The board's seat" in the header): its outline on the back
    // face, as the back's renders show it; its walls, 0.8 mm steel outside
    // that outline, straight in to its floor; the floor, its inner face on
    // the slot plane and 0.9 thick, with the I/O window cut in it and an
    // opening the L's width at each cover, a bridge between each two
    // openings with a rounded rib along it. With the vertical mount fitted,
    // the openings and bridges below the second cover make way for the
    // mount's one opening (VERTICAL_MOUNT_7000D).
    const lOutline = [[-84.85, 160.6], [26.8, 160.6], [26.8, 326], [-34.2, 326], [-34.2, 490.7], [-84.85, 490.7]], lRadii = [3, 3, 3, 2, 6, 6];
    const lCrease = roundCorners(lOutline, lRadii);
    {
      const W = .8, grown = [[-W, -W], [W, -W], [W, W], [W, W], [W, W], [-W, W]], inside = [false, false, false, true, false, false];
      sheet(perfSteel, '-x', X, roundCorners(lOutline.map(([z, y], i) => [z + grown[i][0], y + grown[i][1]]), lRadii.map((r, i) => inside[i] ? r - W : r + W)),
        [lCrease], SLOT_PLANE_7000D - X);
      const FLOOR_FACE = SLOT_PLANE_7000D - .9, [wy0, wy1] = IO_WINDOW_7000D.y, [wz0, wz1] = IO_WINDOW_7000D.z, [oz0, oz1] = SLOT_OPENING.z, oh = SLOT_OPENING.half;
      const allRibs = SLOT_COVERS_7000D.map((yc, k) => ((k ? SLOT_COVERS_7000D[k - 1] - oh : 326) + yc + oh) / 2);
      const ribs = verticalMount ? allRibs.slice(0, COVERS.length + 1) : allRibs;
      const ribLoops = ribs.map(ym => rectLoop(-62.7, 15.4, ym - 1.8, ym + 1.8, 1.8));
      const openings = COVERS.map(yc => rectLoop(oz0, oz1, yc - oh, yc + oh));
      if (verticalMount) openings.push(rectLoop(...VERTICAL_MOUNT_7000D.z, ...VERTICAL_MOUNT_7000D.y));
      sheet(perfSteel, '-x', FLOOR_FACE, lCrease, [rectLoop(wz0, wz1, wy0, wy1, 1), ...openings, ...ribLoops], .9);
      ribs.forEach((ym, k) => {
        sheet(slot, '-x', FLOOR_FACE + 1, ribLoops[k]);
        rounded(perfSteel, [FLOOR_FACE - .7, FLOOR_FACE + .8], [ym - 1.5, ym + 1.5], [-62.4, 15.1], 1.45, 'x');
      });
    }
    // The slot covers on the floor's inner face, darker than the steel: two
    // rows of big triangles on each (a web on its middle line, a crossing on
    // that web at z 3.37), a light grey tab at the left end and a dark lip
    // beyond it. Each one's end on the glass side reaches past the pocket's
    // corner and folds back onto the rail inside, under its thumbscrew (both
    // drawn with the inside, below).
    COVERS.forEach(yc => {
      const holes = rectLoop(-66.1, 17.4, yc - 6.87, yc + 6.87);
      sheet(perfSteel, '-x', SLOT_PLANE_7000D + .2, rectLoop(-75, 25.5, yc - 10.1, yc + 10.1), [holes], .8);
      perf('slot', holes, SLOT_PLANE_7000D + .4, (z, y) => [y - yc, z - 3.37]);
      box(plastic, [SLOT_PLANE_7000D - .2, SLOT_PLANE_7000D + .2], [yc - 4.9, yc + 4.9], [-78.8, -74.5]);
      box(trim, [SLOT_PLANE_7000D - .2, SLOT_PLANE_7000D + .2], [yc - 5.6, yc + 5.6], [-82.3, -78.8]);
      box(perfSteel, [SLOT_PLANE_7000D + .2, SLOT_PLANE_7000D + 1], [yc + 3.4, yc + 13.4], [25.5, 33.6]);
      box(perfSteel, [SLOT_SCREW_X - 4.7, SLOT_PLANE_7000D + .2], [yc + 3.4, yc + 13.4], [33, 33.6]);
    });

    // The vertical slots: three covers in the steel's shade, each with two
    // columns of big triangles (a web on its middle line), a narrow foot over
    // a notch below it, a rounded rib between each two.
    const vWindows = [], vNotches = [];
    VERTICAL_SLOTS_7000D.z.forEach(z => {
      vWindows.push(rectLoop(z - 7.05, z + 7.05, 163.2, 263.1, .5));
      vNotches.push(rectLoop(z - 7.6, z + 7.6, 157.3, 160.4));
      const holes = rectLoop(z - 6.3, z + 6.3, 170.6, 255.2);
      sheet(perfSteel, '-x', IN(.3), rectLoop(z - 6.65, z + 6.65, 163.6, 262.7, .3), [holes], .8);
      sheet(slot, '-x', IN(1.2), vWindows.at(-1));
      perf('slot', holes, IN(.5), (u, v) => [u - z, v - 1.4]);
      box(trim, [X - .4, X], [159.4, 164], [z - 5.3, z + 5.3]);
    });
    const vRibs = [[63.8, 68.3], [84.4, 88.8]].map(([z0, z1]) => rectLoop(z0, z1, 158.4, 259.4, 2.25));
    for (const [z0, z1] of [[63.8, 68.3], [84.4, 88.8]]) rounded(perfSteel, [X - .5, IN(.6)], [158.7, 259.1], [z0 + .3, z1 - .3], 1.9, 'x');
    for (const r of vRibs) sheet(slot, '-x', IN(1.2), r);
    // Above them a pressed plate and the bracket's lip, which stands out
    // behind the back with its end forked; three upright thumbscrews through it.
    const vPlate = rectLoop(40.8, 105.8, 265.2, 286.3, 1.5, 3);
    pressed(vPlate, rectLoop(41.8, 104.8, 266.2, 285.3, .5, 3), .6);
    box(coat, [-270.5, X], [265.25, 269.2], [40.8, 105.8]);
    for (const y of [[265.25, 266.8], [267.8, 269.2]]) box(coat, [-272.8, -270.5], y, [40.8, 105.8]);
    const knurled = new T.CylinderGeometry(4.75, 4.75, 7.9, 24), shank = new T.CylinderGeometry(2, 2, 1.3, 12), nut = new T.CylinderGeometry(1.75, 1.75, 3.2, 12);
    for (const z of [47, 67.4, 87.8]) {
      put(head, knurled, [-270.2, 274.45, z]);
      put(head, shank, [-270.2, 269.85, z]);
      put(head, nut, [-270.2, 263.65, z]);
    }
    // The vertical slots' lock: an upright slot with a slotted pan head under it.
    const lock = rectLoop(71.2, 74.9, 300.1, 316.5, 1.85);
    sheet(slot, '-x', IN(1.2), lock);
    put(head, pan, [X, 296.1, 73], FACING['-x'], 1.4);
    box(slot, [X - 2.2, X - 1.7], [295.8, 296.4], [70.6, 75.4]);

    // The power supply's pressed plate and its opening: the corners stepped,
    // round notches and a round tab, four oblong holes round it.
    // Corners, then the round tab on the bottom edge (steel reaching in), the
    // round notch out of the right side and the one up out of the top edge.
    const corner = p => [p, .8], round = pts => pts.map(p => [p, 0]);
    const psuEdge = [corner([-61.8, 33.2]), ...round(arc(44.3, 33.2, 2.7, Math.PI, 0, 8)), corner([61.8, 33.2]), corner([61.8, 37.2]), corner([71.6, 37.2]),
      ...round(arc(71.6, 99, 2.4, -Math.PI / 2, Math.PI / 2, 8)), corner([71.6, 104.2]), corner([61.8, 104.2]), corner([61.8, 108.4]), ...round(arc(-45.8, 108.4, 2, 0, Math.PI, 8)),
      corner([-61.8, 108.4]), corner([-61.8, 104.2]), corner([-71.6, 104.2]), corner([-71.6, 37.2]), corner([-61.8, 37.2])];
    const psuOpen = roundCorners(psuEdge.map(([p]) => p), psuEdge.map(([, r]) => r), 2);
    const [holeW, holeH] = PSU_PLATE.hole, psuHoles = PSU_PLATE.holes.map(([z, y]) => rectLoop(z - holeW / 2, z + holeW / 2, y - holeH / 2, y + holeH / 2, 2));
    pressed(rectLoop(-82.3, 82.3, 29.8, 119.3, 5, 3), rectLoop(-79.7, 79.7, 32.4, 116.7, 2.4, 3), PSU_PLATE.depth, [psuOpen, ...psuHoles]);
    for (const [z, y] of [[-87.4, 79.4], [87.4, 79.4], [-100.1, 61.1], [100.1, 61.1], [-87.4, 44.9], [87.4, 44.9]]) screw([X - 1, y, z], '-x', 1.25);

    // The face itself, with every pressed field and opening cut from it. Its
    // top edge stops at 593.7 between the top's two channels, under the top
    // panel's rear edge.
    sheet(perfSteel, '-x', X, [[-115.8, FLOOR], [115.8, FLOOR], [115.8, TOP], [94.8, TOP], [94.8, 593.7], [-94.8, 593.7], [-94.8, TOP], [-115.8, TOP]], [
      plus(...fan, 42.15, 72.95, 69.25, 42.2, 5, 4), ...pads.map(({z, y}) => rectLoop(z - 11.15, z + 11.15, y - 13, y + 13, 5)),
      rectLoop(-82.1, 82.1, 503.4, 556.9, 3, 3), lCrease, ...vWindows, ...vNotches, ...vRibs, vPlate, lock, rectLoop(-82.3, 82.3, 29.8, 119.3, 5, 3),
    ], 1);
    // The hinges' plates, raised, their edges bevelled.
    for (const sz of [-1, 1]) for (const [y0, y1] of [[502.5, 558], [34.5, 89.9]]) {
      const [z0, z1] = sz > 0 ? [82.8, 107.7] : [-107.7, -82.8];
      band(perfSteel, rectLoop(z0, z1, y0, y1, 2, 2), rectLoop(z0 + .7, z1 - .7, y0 + .7, y1 - .7, 1.3, 2), X, X - 1);
      sheet(perfSteel, '-x', X - 1, rectLoop(z0 + .7, z1 - .7, y0 + .7, y1 - .7, 1.3, 2));
    }
    // The bottom band under its crease.
    sheet(perfSteel, '-x', X - .5, rectLoop(-115.8, 115.8, FLOOR, 29.2), [], .5);
    // Three rubber rings down the board's side, flush with the steel.
    for (const y of [462.9, 315, 177.7]) put(rubber, new T.RingGeometry(2.5, 4.4, 24).rotateY(-Math.PI / 2), [X - .05, y, -92.8]);
    // Screws and flat rivets: the top band's, round the vent (on the hinge
    // plates), by the slots, on the bottom band.
    for (const z of [-69.6, 69.6]) screw([X, 585.4, z], '-x', 1.1);
    for (const z of [-100, -39.2, 39.2, 100]) rivet(z, 585.4);
    for (const [z, y] of [[-88, 547.7], [88, 547.7], [-100.2, 530.5], [100.2, 530.5], [-88, 512.9], [88, 512.9]]) screw([X - 1, y, z], '-x', 1.25);
    for (const [z, y] of [[34.2, 266.3], [34.2, 176.4]]) screw([X, y, z], '-x', 1.2);
    for (const [z, y] of [[-59.7, 498.3], [-.6, 333], [33.4, 308.2], [33.7, 145.5], [99.4, 128.4], [-95.2, 26.2], [95.2, 26.2]]) rivet(z, y);
  }

  // ---- inside: the side frame behind the glass, the tray, the PSU shroud, the
  // fan trays, the cable covers; behind the tray the hinged steel door, the
  // tray's fan bracket and three drive trays.
  // Traced from Corsair's render with the glass off (_12, 3.965 px/mm at the
  // glass-side face). That render is drawn in perspective: the camera stands
  // 1085 mm in front of the glass-side face, level with x -3, y 300, so a part
  // at depth z shows scaled by 1085 / (1209 - z) about that point (0.84 on the
  // tray). Found from the cable side's vent seen through the tray (its pitch
  // shows at 0.8145 of the one the cable side's render gives), the two front
  // fans' hubs and the back's top vent seen from inside. Every place below is
  // the render's, turned back to its depth so. Corsair's line drawing in the
  // quick start guide (flat, but its own dimension lines disagree with its
  // outline by about 3 %) shows the same parts: the six slots along the big
  // panel's foot fall where these numbers put five of them, to about 1 mm
  // after a 7.4 mm shift of the whole drawing, and give the sixth, half hidden
  // in the render.
  // The shroud's top is 149.1 high: the render shows the tray's lit steel
  // down to it, and on that plane its vent comes out at the front and top
  // panels' own pattern (10.4 mm between webs, 11.8 between crossings, to
  // about 2 %), nine bands of it; its front edge is 99.5 from the middle,
  // where the PSU window lands on the drawing's.
  // The wall at the end of the power supply's bay is the drive cage's, seen
  // only through the power supply's opening in Corsair's back render (_15).
  // That render is in perspective too: its camera stands 1547 mm behind the
  // back, level with z 0 and y 246 (found from the three front fan screws
  // seen through the I/O window, to 3 to 6 mm, and the floor's vent, which
  // then lands where the render shows it). At Corsair's 225 mm for the
  // supply the wall's edges, slot and holes come out as drawn; that depth is
  // the estimate they rest on.
  // Estimates: every depth (the tray at z -85 from the I/O window and the ATX
  // board, which ATX's aperture placed from it matches across to 0.3 mm on
  // the back render; how proud the covers, the pressed panels and the raised
  // rings stand; the cover's face at -59), the vent's phase along the case,
  // its rear end (hidden in the render's shadow), the cage wall's top
  // (hidden).
  const door = new T.Group(); door.name = 'Rear compartment door'; root.add(door);
  {
    const Z = 117, TRAY = ATX_DATUM_7000D.tray, PANEL_UP = .6, ON_TRAY = TRAY + .05, ON_PANEL = TRAY + PANEL_UP + .05;
    const SHROUD = 149.1, FACE = 99.5;
    // The closed compartment behind the tray: light reaches it only through
    // the cut-outs, the vent and the openings, so its steel is drawn in its
    // shade (the cable side's render shows the fan bracket there near black,
    // the glass side's the door behind the CPU cut-out darker than the tray).
    const shade = new T.MeshStandardMaterial({color: 0x0b0c0d, roughness: .8, metalness: .2, side: T.DoubleSide});
    // A polygon's corners rounded, each by its own radius.
    const roundPoly = (pts, radii, n = 3) => pts.flatMap((P, i) => {
      const A = pts[(i + pts.length - 1) % pts.length], B = pts[(i + 1) % pts.length], r = radii[i];
      if (!r) return [P];
      const l1 = Math.hypot(P[0] - A[0], P[1] - A[1]), l2 = Math.hypot(B[0] - P[0], B[1] - P[1]);
      const a = [P[0] + (A[0] - P[0]) * r / l1, P[1] + (A[1] - P[1]) * r / l1], b = [P[0] + (B[0] - P[0]) * r / l2, P[1] + (B[1] - P[1]) * r / l2];
      return Array.from({length: n + 1}, (_, k) => {const t = k / n, u = 1 - t; return [u * u * a[0] + 2 * u * t * P[0] + t * t * b[0], u * u * a[1] + 2 * u * t * P[1] + t * t * b[1]];});
    });
    // A polygon grown by `w` all round (its corners mitred, at most 2 w).
    const grow = (pts, w) => {
      const area = pts.reduce((sum, [x, y], i) => {const [u, v] = pts[(i + 1) % pts.length]; return sum + x * v - u * y;}, 0), sw = area > 0 ? w : -w;
      return pts.map((P, i) => {
        const A = pts[(i + pts.length - 1) % pts.length], B = pts[(i + 1) % pts.length];
        const e1 = [P[0] - A[0], P[1] - A[1]], e2 = [B[0] - P[0], B[1] - P[1]], l1 = Math.hypot(...e1) || 1, l2 = Math.hypot(...e2) || 1;
        const n1 = [e1[1] / l1, -e1[0] / l1], n2 = [e2[1] / l2, -e2[0] / l2], m = [n1[0] + n2[0], n1[1] + n2[1]], lm = Math.hypot(...m) || 1;
        const k = sw / Math.max(.5, (m[0] * n1[0] + m[1] * n1[1]) / lm);
        return [P[0] + m[0] / lm * k, P[1] + m[1] / lm * k];
      });
    };
    // Marks on a face toward the glass: holes too small to cut, slots, the
    // standoffs' threads. `w` is the face they lie on.
    const mark = (loop, w, material = slot) => sheet(material, '+z', w, loop);
    const disc = (x, y, r, w, material = slot) => mark(circleLoop(x, y, r, 14), w, material);
    // A pressed panel standing a little proud of the tray, its step a thin
    // shadowed line round it, as the render draws every stamped edge.
    const panel = loop => {sheet(inner, '+z', TRAY + PANEL_UP, loop, [], PANEL_UP); sheet(shade, '+z', ON_TRAY, grow(loop, .7), [loop]);};

    // The side frame behind the glass: its four members, the corner screws,
    // the top rail's two slots and four holes, the front catches' blocks.
    box(inner, [REAR, BEZEL - 2], [580.5, TOP - 1], [Z - 2, Z + 1]);
    box(inner, [REAR, -254.6], [FLOOR, TOP - 1], [Z - 2, Z + 1]);
    box(inner, [223.4, BEZEL - 2], [FLOOR, TOP - 1], [Z - 2, Z + 1]);
    box(inner, [REAR, BEZEL - 2], [FLOOR, 41.3], [Z - 2, Z + 1]);
    for (const [x, y] of [[-254.8, 587.6], [230.9, 587.6], [-254.8, 33.1], [231, 33.1]]) screw([x, y, Z + 1], '+z');
    for (const [x0, x1] of [[-154, -126.8], [104.7, 132.9]]) mark(rectLoop(x0, x1, 584.3, 589.9, 2.5), Z + 1.05);
    for (const [x, y] of [[-173.1, 588.9], [-117.7, 587.8], [88.6, 587.8], [148, 586.8]]) disc(x, y, 2, Z + 1.05);
    for (const [y0, y1] of [[440, 470], [150, 180]]) box(rubber, [228, 236], [y0, y1], [Z + 1, Z + 2.5]);

    // The motherboard tray, from the shroud's top to the top tray. Cut through
    // it: the CPU cut-out (its right part a step lower at the top), the two
    // cable cut-outs along the top, three along its foot (they run on into the
    // shroud's top) and the opening at the front the tray's fans breathe
    // through, which two covers close (below).
    const cpu = roundPoly([[-217.7, 331.6], [-37.6, 331.6], [-37.6, 450.3], [-59.1, 450.3], [-59.1, 456.2], [-217.7, 456.2]], [7, 7, 6, 2, 2, 7]);
    const FOOT_CUTS = [[-208.2, -162.7], [-131.2, -85.8], [-54.3, -8.8]], CUT_TOP = 157;
    {
      const edge = [[-263.5, SHROUD]], radii = [0];
      for (const [x0, x1] of FOOT_CUTS) {edge.push([x0, SHROUD], [x0, CUT_TOP], [x1, CUT_TOP], [x1, SHROUD]); radii.push(0, 3, 3, 0);}
      edge.push([103, SHROUD], [103, 545], [214, 545], [214, SHROUD], [222, SHROUD], [222, 578], [-263.5, 578]);
      radii.push(0, 4, 4, 0, 0, 0, 0);
      sheet(inner, '+z', TRAY, roundPoly(edge, radii), [cpu, rectLoop(-234.4, -146.1, 511.1, 541.5, 5), rectLoop(5.3, 56.6, 511.1, 541.5, 5)], 1);
    }
    // Its pressed panels: three along the top (a keyhole slot on the outer
    // two, a round hole with a bridge on the middle one, a boss on the right
    // one), the stepped one beside the CPU cut-out and the big one at the
    // bottom, risen round its three standoffs.
    panel(rectLoop(-236.6, -144.9, 544.4, 568.2, 6));
    panel(rectLoop(-135.9, -.6, 510.4, 567.6, 3.6));
    panel(rectLoop(2.4, 76.9, 544.4, 567.4, 6));
    for (const [x0, x1] of [[-175.5, -162.5], [16.7, 29.5]]) mark(rectLoop(x0, x1, 553.6, 556.9, 1.6), ON_PANEL);
    disc(-67.7, 554.6, 6.6, ON_PANEL);
    mark(rectLoop(-74.4, -61, 553.3, 556.1), ON_PANEL + .05, inner);
    disc(65.3, 555.3, 6.2, ON_PANEL, inner);
    put(inner, new T.CylinderGeometry(6.2, 6.2, .8, 20).rotateX(Math.PI / 2), [65.3, 555.3, ON_PANEL + .4]);
    disc(65.3, 555.3, 1.7, ON_PANEL + .85);
    mark(rectLoop(58.4, 61.2, 515.9, 529, 1.4), ON_TRAY);
    disc(71.5, 523, 1.5, ON_TRAY);
    panel(roundPoly([[-64.3, 481.8], [-13.1, 481.8], [-11.7, 472.9], [-9, 471.2], [-2.4, 470.9], [-.6, 469.3], [-.6, 438.3], [-2.9, 435.4], [-29.3, 435.4],
      [-32.2, 437.7], [-32.2, 449], [-34, 452], [-39.6, 455], [-52.2, 455.3], [-54.3, 457.9], [-59, 461.6], [-64.4, 462.6], [-67.3, 465.5], [-67.3, 480]],
    [3, 2, 1.5, 1, 1, 2, 2, 2, 2, 2, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 2, 3]));
    for (const [x, y] of [[-17.1, 476.9], [-17.1, 442.1], [-48.1, 459.3]]) disc(x, y, 1.6, ON_PANEL);
    {
      const lobes = [-189.2, -110.8, -32.2], top = 286.9, r = 11.9, cy = 283.3, rise = Math.asin((top - cy) / r);
      const edge = [[-232.5, 177.2], [-.6, 177.2], [-.6, top]];
      for (const cx of [...lobes].reverse()) edge.push(...arc(cx, cy, r, rise, Math.PI - rise, 10));
      edge.push([-232.5, top]);
      panel(roundPoly(edge, edge.map((_, i) => i < 3 || i === edge.length - 1 ? 6 : 0)));
    }
    // Cable-tie points: three double slots across the big panel, six slots
    // along its foot (the third from the drawing), three hooks above it and
    // one by the CPU cut-out, two slots up the tray's rear edge; small holes.
    for (const [x0, x1] of [[-195.3, -182.4], [-116.8, -104.2], [-38.6, -25.8]]) {
      mark(rectLoop(x0, x1, 228.2, 231.3, 1.5), ON_PANEL);
      mark(rectLoop(x0 + 2.6, x0 + 7.6, 228, 231.5), ON_PANEL + .05, inner);
    }
    for (const [x0, x1] of [[-215.5, -199.7], [-178.6, -162.6], [-136.6, -120.6], [-100.1, -84.5], [-58.6, -42.6], [-21.6, -5.9]]) mark(rectLoop(x0, x1, 180.1, 184.9, 1.5), ON_PANEL);
    for (const [x, y, w, h] of [[-192.3, 321.5, 12.3, 6.3], [-142.2, 321.5, 12.3, 6.3], [-92.4, 321.5, 12.3, 6.3], [-228.3, 329.9, 14.8, 9.7]]) {
      mark(rectLoop(x - w / 2, x + w / 2, y - h / 2, y + h / 2, h / 2), ON_TRAY);
      mark(rectLoop(x - w / 2 + 2, x + w / 2 - 2, y - h / 2 + 1.6, y + h / 2, h / 2 - 1.6), ON_TRAY + .05, inner);
    }
    for (const [y0, y1] of [[479.4, 492.4], [228.6, 242.2]]) mark(rectLoop(-236.2, -233.2, y0, y1, 1.5), ON_TRAY);
    for (const [x, y] of [[-233.8, 158.9], [-150.3, 158.9], [-71.7, 158.9], [3.6, 158.9]]) disc(x, y, 1.2, ON_TRAY);
    // A pressed slot with a screw in it above the CPU cut-out.
    sheet(inner, '+z', TRAY + .5, rectLoop(-149.1, -129.5, 461.7, 471.6, 4.9), [], .5);
    screw([-138.9, 466, TRAY + .5], '+z', .8);
    // The standoffs: the ten Corsair fits (STANDOFFS_7000D), dark hexagons
    // 5.7 mm across their flats, a corner up, as the white glass-off render
    // shows them. The holes for other boards carry none: each is a raised
    // ring round a hole there, eight of them (two beside F and J, one between
    // those two, three on the big panel's lobes, two micro-ATX ones above G
    // and one right of L); how high the rings stand is an estimate.
    const hex = new T.CylinderGeometry(3.3, 3.3, 6.35, 6).rotateX(Math.PI / 2), STANDOFF = TRAY + 6.35 / 2;
    for (const [x, y] of Object.values(STANDOFFS_7000D)) {put(head, hex, [x, y, STANDOFF]); disc(x, y, 1.3, TRAY + 6.4);}
    const BOSS = .8, bosses = {large: new T.CylinderGeometry(3.95, 3.95, BOSS, 20).rotateX(Math.PI / 2), small: new T.CylinderGeometry(2.5, 2.5, BOSS, 16).rotateX(Math.PI / 2)};
    for (const [x, y, size, on] of [[-219.2, 468.4, 'large', TRAY], [-88, 475.3, 'large', TRAY], [-122.7, 475.3, 'small', TRAY], [-188.4, 288.2, 'large', TRAY + PANEL_UP],
      [-110.3, 288.1, 'large', TRAY + PANEL_UP], [-32.1, 288.1, 'large', TRAY + PANEL_UP], [-78.6, 272.1, 'large', TRAY + PANEL_UP], [-78.4, 251.8, 'large', TRAY + PANEL_UP],
      [8.4, 304.7, 'large', TRAY]]) {
      put(inner, bosses[size], [x, y, on + BOSS / 2]); disc(x, y, size === 'large' ? 1.6 : 1.2, on + BOSS + .05);
    }

    // Behind the CPU cut-out, the plate on the tray's back: its rim 6 mm in
    // from the cut-out's left edge, its pressed face and holes; between it
    // and the cut-out's right part the door shows, in the compartment's shade.
    sheet(inner, '+z', TRAY - 2, rectLoop(-211.6, -74.7, 326, 451.8, 3), [], 1);
    sheet(inner, '+z', TRAY - 1.5, rectLoop(-206.2, -79.5, 339.4, 450.9, 4), [], .5);
    sheet(shade, '+z', TRAY - 1.45, grow(rectLoop(-206.2, -79.5, 339.4, 450.9, 4), .5), [rectLoop(-206.2, -79.5, 339.4, 450.9, 4)]);
    for (const [x, y] of [[-193.7, 444.5], [-132.3, 444.6], [-147, 429.9], [-102.5, 429.9], [-193.7, 410.6], [-132.3, 410.6], [-156.8, 396.3], [-81.2, 397.2],
      [-156.8, 335], [-146.9, 334.9], [-102.5, 335], [-80.5, 335.1]]) disc(x, y, 1.6, TRAY - 1.45);

    // The cable cover beside the board's place, down to the shroud's top: a
    // face standing off the tray on a foot (a crease near its front edge, a
    // yellow square and CORSAIR printed up its foot), a fold slanting back to
    // the tray (the darker band between the two faces in the render, 20 mm
    // wide there), and a face on the tray over the fan opening. Left out with
    // `cableCover` false (see the header).
    if (cableCover) {
      sheet(inner, '+z', -59, roundPoly([[25.1, SHROUD + .5], [102.3, SHROUD + .5], [102.3, 488.3], [25.1, 488.3]], [1, 1, 8, 1]), [], 1);
      {
        const [a, b] = [[102.3, -59.5], [128.1, TRAY + .5]], len = Math.hypot(b[0] - a[0], b[1] - a[1]);
        put(inner, new T.BoxGeometry(len, 480 - SHROUD, 1), [(a[0] + b[0]) / 2, (SHROUD + 480) / 2, (a[1] + b[1]) / 2], [0, -Math.atan2(b[1] - a[1], b[0] - a[0]), 0]);
      }
      box(inner, [25.1, 102.3], [SHROUD, SHROUD + 1], [TRAY, -60]);
      mark(rectLoop(90.9, 91.5, SHROUD + 1, 487), -58.95);
      sheet(inner, '+z', -58.5, rectLoop(94.1, 101.1, SHROUD + 1, 482, 1), [], .5);
      mark(rectLoop(55.9, 59.7, 151.9, 155.7), -58.95, yellow);
      marking('CORSAIR', 31.6, 3.4, [57.8, 173.1, -58.9], [0, 0, Math.PI / 2], {color: '#9aa1a7', font: '500 64px system-ui,sans-serif'});
      sheet(inner, '+z', TRAY + 1, rectLoop(128.1, 214, SHROUD, 488.3, 1), [], 1);
    }

    // The PSU shroud: its glass-side face with the window and //7000D, its
    // front end, and its top. On the top: the vent across its glass-side part,
    // the three cut-outs running on from the tray, the notch under the cover;
    // past x 164.5 the top is open over the shroud's front part (its edge
    // there traced along the render's, straight to 1 mm), where the front
    // end's wall shows inside up to z 68.
    sheet(inner, '+z', FACE, rectLoop(REAR + 1, 222, FLOOR, SHROUD), [rectLoop(-238.2, -86.9, 49.5, 112.9, 5.1)], 1);
    sheet(acrylic, '+z', FACE - 1.5, rectLoop(-240, -85, 47.5, 114.9, 5));
    box(inner, [221, 222], [FLOOR, SHROUD], [TRAY, 68]);
    marking('//7000D', 45, 5.2, [214, 102.5, FACE + .05], [0, 0, -Math.PI / 2], {color: '#9aa1a7', font: '500 64px system-ui,sans-serif'});
    {
      const top = [[REAR + 1, TRAY]];
      for (const [x0, x1] of FOOT_CUTS) top.push([x0, TRAY], [x0, -55], [x1, -55], [x1, TRAY]);
      top.push([95, TRAY], [95, -50], [164.5, -50], [164.5, FACE], [REAR + 1, FACE]);
      const d = TRIANGLE_MESHES_7000D.top.d, WEB = 66.6;
      holeField('top', '+y', SHROUD, {frame: top, toWorld: (U, V) => [V, WEB - U], toLattice: (x, z) => [WEB - z, x],
        box: [0, 9 * d, -212, -2], thickness: 1, sheetMaterial: inner});
    }

    // The top fan tray under the top panel: a plate with a window and five
    // columns of slots in seven runs (Corsair's render of the tray, CC-8900578,
    // 4.766 px/mm from its 120 and 140 mm screw spacing), its walls up to
    // 582 with angled ends; on the glass-side wall two thumbscrews, on the
    // far one two nuts.
    {
      const X0 = -254, X1 = 231, ZT = 81.7, Y0 = 568.5, Y1 = 582;
      const runs = [[33.4, 82.7], [87.7, 147.3], [152.3, 206.9], [212.1, 276.5], [281.6, 336.4], [341.6, 401.2], [406.2, 456]];
      const slots = [];
      for (const [z0, z1] of [[-64.9, -59.5], [-55.1, -49.6], [39.8, 45.4], [49.8, 55.3], [59.7, 65.2]]) for (const [a, b] of runs) slots.push(rectLoop(X0 + a, X0 + b, z0, z1, 2.7));
      sheet(inner, '-y', Y0, rectLoop(X0, X1, -ZT, ZT), [rectLoop(X0 + 35.5, X1 - 30.9, -45.2, 35.4, 3), ...slots], 1.5);
      const wall = [[-226.7, Y0], [205, Y0], [219, Y1], [-250, Y1]];
      for (const z of [ZT, -ZT + 1]) sheet(inner, '+z', z, wall, [], 1);
      const knob = new T.CylinderGeometry(3.2, 3.2, 3, 20).rotateX(Math.PI / 2);
      for (const x of [-104.9, 51.1]) {put(head, knob, [x, 576.7, ZT + 1.5]); mark(rectLoop(x - 2.4, x + 2.4, 576.3, 577.1), ZT + 3.05);}
      mark(rectLoop(-99.8, -98.6, 573.2, 580.2, .6), ZT + .05);
      sheet(inner, '+z', ZT + .5, rectLoop(45.9, 59.4, 571.5, 581.9, 2), [], .5);
      const nut = new T.CylinderGeometry(3, 3, 2, 6).rotateX(Math.PI / 2);
      for (const x of [-95.2, 66.4]) put(head, nut, [x, 574.8, -ZT + 2]);
    }

    // The front fan tray behind the front filter, the fans on its inner face:
    // a window and five columns of slots in seven runs (CC-8900574, 4.677
    // px/mm the same way). Its height: the window centred on 307.4, where the
    // lower of the two shipped 140s stands in the render (their hubs at 307.4
    // and 448.2, 140.8 apart), the middle of a row of three; its face 25 mm
    // in front of their hubs' labels (x 222.5).
    {
      const YC = 307.4, Y0 = YC - 247.5, Y1 = YC + 247.5;
      const runs = [[16, 114.4], [120.2, 159.3], [165.3, 227.5], [233.5, 270.7], [276.5, 338.9], [344.7, 384.3], [390.2, 488.9]];
      const slots = [];
      for (const [z0, z1] of [[59.7, 65.1], [49.8, 55.1], [39.6, 45], [-55.1, -49.8], [-65.1, -59.7]]) for (const [a, b] of runs) slots.push(rectLoop(z0, z1, Y1 - b, Y1 - a, 2.7));
      sheet(inner, '+x', 249, rectLoop(-81, 81, Y0, Y1), [rectLoop(-44.3, 36.6, YC - 237.2, YC + 237.2, 3), ...slots], 1.5);
    }

    // The slot covers' screws, inside the back on a rail beside the pocket,
    // behind the slot plane: a knurled head facing the glass at each cover,
    // on the cover's folded end, a slot across it. With the vertical mount
    // fitted only the two covers left have one (the others would hold
    // nothing; an estimate: no picture of the vertical mount shows the rail).
    box(inner, [-259, -248], [160, 332], [30, 33]);
    {
      const knurled = new T.CylinderGeometry(4.3, 4.3, 3.5, 24).rotateX(Math.PI / 2);
      COVERS.forEach(yc => {
        const y = yc + 8.4;
        put(head, knurled, [SLOT_SCREW_X, y, 35.35]);
        mark(rectLoop(SLOT_SCREW_X - 3, SLOT_SCREW_X + 3, y - .4, y + .4), 37.15);
      });
    }

    // The drive cage's wall at the end of the power supply's bay (see above):
    // raised off the floor, a long slot, two holes, a pressed strip near its
    // glass-side edge.
    sheet(inner, '-x', PSU_BAY_7000D.max[0], rectLoop(-64, 77, 44.4, SHROUD - 1, 2),
      [rectLoop(-42.4, 44.1, 66.2, 73.6, 3.7), circleLoop(10.9, 84.1, 1.5, 12), circleLoop(10.9, 53, 1.5, 12)], 1);
    sheet(inner, '-x', PSU_BAY_7000D.max[0] - .5, rectLoop(53.2, 65.9, 44.4, SHROUD - 1, 2), [], .5);

    // Behind the tray: the hinged steel door over the cables, its inner face
    // in the compartment's shade, the tray's fan bracket and three drive trays.
    current = door;
    sheet(inner, '-z', -119.5, rectLoop(-239.5, 78, 25, 578, 3), [circleLoop(50.5, 301, 7)], 1);
    sheet(shade, '+z', -118.45, rectLoop(-239.5, 78, 25, 578, 3), [circleLoop(50.5, 301, 7)]);
    for (const y of [450, 52]) box(head, [-243, -239.5], [y - 14, y + 14], [-119.5, -116]);
    current = root;
    // The bracket for the tray's fans (CC-8900576), on the tray's back and
    // centred on its fans: a window, two columns of slots in runs. The cable
    // side's render, through the vent, shows its frame and bars a dark grey
    // (about half the vent's steel), its slots black, and through its window
    // the wide cover a dark grey and the gap beside it black (the cover's
    // back, drawn with the cover).
    {
      const XC = 152.5, runs = [[50, 124], [128, 202], [206, 280], [284, 358], [362, 436], [440, 540]];
      const slots = [];
      for (const s of [-1, 1]) for (const [y0, y1] of runs) slots.push(rectLoop(XC + s * 49.6 - (s > 0 ? 0 : 5.8), XC + s * 49.6 + (s > 0 ? 5.8 : 0), y0, y1, 2.9));
      sheet(shade, '-z', TRAY - 2.5, rectLoop(80, 222, 35, 555, 3), [rectLoop(XC - 46, XC + 46, 50, 540, 3), ...slots], 1);
      if (cableCover) sheet(shade, '-z', TRAY - .05, rectLoop(128.1, 214, SHROUD, 488.3, 1));
    }
    for (const y of [50, 83, 116]) {
      rounded(trim, [101, 195], [y, y + 30], [-121, -88], 2, 'y');
      box(rubber, [104, 110], [y + 8, y + 22], [-121.2, -121]);
    }
  }

  // ---- merge every group's parts by material ----------------------------------
  const named = new Map([[glass, 'Clear tempered glass'], [filter, 'Dust filter'], [acrylic, 'PSU window']]);
  for (const [name, material] of Object.entries(meshes)) named.set(material, `${name} perforation`);
  for (const [group, batches] of groups) for (const [material, parts] of batches) {
    const geometry = mergeGeometries(T, parts);
    if (material === filter) {
      // Filters: world-scale coordinates projected along each part's normal.
      const p = geometry.attributes.position.array, n = geometry.attributes.normal.array, uv = geometry.attributes.uv.array, [tw] = filter.userData.tile;
      for (let i = 0, j = 0; i < p.length; i += 3, j += 2) {
        const ax = Math.abs(n[i]), ay = Math.abs(n[i + 1]), az = Math.abs(n[i + 2]);
        const [u, v] = ax >= ay && ax >= az ? [p[i + 2], p[i + 1]] : ay >= az ? [p[i], p[i + 2]] : [p[i], p[i + 1]];
        uv[j] = u / tw; uv[j + 1] = v / tw;
      }
    }
    const mesh = new T.Mesh(geometry, material);
    mesh.castShadow = !material.transparent; mesh.receiveShadow = true;
    mesh.name = `${group === root ? 'Case' : group.name} · ${named.get(material) ?? material.uuid.slice(0, 4)}`;
    if (material === glass) mesh.renderOrder = 2;
    group.add(mesh);
  }
  // ---- the power supply in its bay (see the header) -------------------------------
  let psu = null;
  if (supply) {
    psu = createHX1200iShift(T, {anisotropy});
    psu.root.position.set(...PSU_SEAT_7000D);
    root.add(psu.root); markings.push(...psu.markings);
  }
  const panels = {glass: glassPanel, cable: cablePanel, front, top, door};
  return {root, panels, glass, markings, sockets, supply: psu};
}
