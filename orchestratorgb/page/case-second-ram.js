/**
 * The other PC's memory: four G.Skill Ripjaws V DDR4-3200 CL14 sticks,
 * 8 GB each (F4-3200C14-8GVK), black, with no lights, one in each of the
 * four DIMM slots of its board, MSI's MAG B550 TOMAHAWK MAX WIFI
 * (case-board-b550tomahawk.js). Each is the Ripjaws V case-ram.js draws
 * (`createRamStick`): nothing of the
 * stick is traced again here, so its estimates are case-ram.js's.
 *
 * Units: the 7000D's own millimetres (case-7000d.js: +X toward its front, +Y
 * up, +Z toward its glass). `datum` stands the board in the case, as
 * createB550Tomahawk takes it ({rear, top, face}); by default the case's own
 * ATX_DATUM_7000D, whatever it holds.
 *
 * Which way round. A DDR4 stick fits its slot one way only: its notch is off
 * the middle, and the slot's key with it.
 * - The notch: 61.1 mm from the stick's nearer end and 72.25 from the other
 *   (the end pin 1 is at), as module makers' datasheets dimension the DDR4
 *   UDIMM (Silicon Power's industrial DDR4 UDIMM drawing). G.Skill's
 *   straight-on photographs agree: 61.1 on the Trident Z RGB's, 61.5 on the
 *   Ripjaws V's. On the Ripjaws V's printed face (the one G.Skill
 *   photographs, G.SKILL, RIPJAWS V and DDR4 reading left to right, the face
 *   case-ram.js draws toward the stick's +z) the notch is left of the middle:
 *   nearer the G.SKILL end, the drawn stick's first end (its x = 0).
 * - The key: MSI's layout of this board (user guide, page 14, the vector
 *   drawing the board's model is placed from) draws each slot's opening in
 *   two runs, v 28.9 to 94.3 and 99.5 to 154.2, the key between them: 5.3 mm
 *   below the opening's middle, toward the board's foot. MSI's angled render
 *   of the board shows the same break, in the slots' lower half, and the
 *   board's model draws its openings so.
 * - So the notch end goes down. Each stick stands with its G.SKILL end at the
 *   slot's foot and its printed face toward the board's front edge, which is
 *   the case's front, away from the processor; its other face toward the
 *   processor. G.Skill's own photograph of four Ripjaws V standing in a board
 *   (ASUS's MAXIMUS VIII HERO) shows them so: printed faces away from the
 *   processor, G.SKILL toward the board's foot. From the glass one sees the
 *   sticks' tops, the small G.SKILL along each reading up the board.
 * - Seated: each stick's lower edge DDR4_SEAT above the board's face, the
 *   DDR4 DIMM socket's seating plane (2.4 mm in TE's and Amphenol's DDR4
 *   sockets); its contacts reach 4.2 mm into the slot the board draws 6.6 mm
 *   tall, and its heatspreader clears the slot's top. Along the slot, its
 *   notch sits on the key.
 *
 * Estimates: where along the slot the key is, so where each stick stands
 * along it (the middle of the break in MSI's user-guide drawing, read to
 * 0.1 mm; a drawing, not the part: to about a millimetre); the seat (the
 * sockets' standard, not measured on MSI's board). With them a stick's upper
 * end stands 0.35 mm into the latch as the board draws it, and its lower end
 * 0.4 mm short of the fixed end's pin.
 * Not known: what the real sticks' other face shows (G.Skill's pictures show
 * only the printed face). The drawn stick prints the same marks on both
 * faces, as case-ram.js draws it.
 *
 * Harmless: a stick that cannot be built is left out and named in `failed`
 * with why, and the others stand; a datum without three finite numbers
 * builds none. Nothing here throws for a stick.
 * Pure geometry: no DOM, network, storage or hardware access.
 */
import { createRamStick, DIMM_LENGTH } from './case-ram.js';
import { b550Point, B550_DIMM_SLOTS } from './case-board-b550tomahawk.js';
import { ATX_DATUM_7000D } from './case-7000d.js';

// What that PC holds: the model case-ram.js draws, its part, and the slots,
// by the board's silkscreen names (A1 nearest the processor).
export const SECOND_RAM = Object.freeze({model: 'Ripjaws V', part: 'F4-3200C14-8GVK', size: '8 GB',
  slots: Object.freeze(['DIMMA1', 'DIMMA2', 'DIMMB1', 'DIMMB2'])});
// The slots' key: the middle of the break in their openings on MSI's layout
// (v, down from the board's top edge).
export const B550_DIMM_KEY = 96.9;
// The notch: how far along the drawn stick from its first end (the G.SKILL
// end) its middle is, by the DDR4 outline (133.35 less 72.25).
export const RIPJAWS_NOTCH = 61.1;
// The stick's lower edge above the board's face: the DDR4 socket's seating plane.
export const DDR4_SEAT = 2.4;

// The board's frame in the case: its point at (u, v, h) and the stick's three
// axes, read off b550Point so that they follow the datum's own frame. The
// stick runs up the board from its first end (x), stands out of the parts'
// face (y), and turns its printed face toward the board's front edge (z).
const minus = (a, b) => a.map((value, i) => value - b[i]);
function stand(T, root, datum, slot) {
  const origin = b550Point(datum, 0, 0, 0);
  const axes = [b550Point(datum, 0, -1, 0), b550Point(datum, 0, 0, 1), b550Point(datum, 1, 0, 0)].map(p => new T.Vector3(...minus(p, origin)));
  // Its first end where its notch, RIPJAWS_NOTCH up from it, meets the key.
  root.position.fromArray(b550Point(datum, B550_DIMM_SLOTS[slot], B550_DIMM_KEY + RIPJAWS_NOTCH, DDR4_SEAT));
  root.quaternion.setFromRotationMatrix(new T.Matrix4().makeBasis(...axes));
}
const usable = datum => ['rear', 'top', 'face'].every(key => Number.isFinite(datum?.[key]));

// The four sticks, each standing in its slot, in a root of the case's own
// millimetres; `sticks` in slot order, each with its root and its printed
// logos, and `markings` all of those, for the view to print.
export function createSecondRam(T, {datum = ATX_DATUM_7000D} = {}) {
  const root = new T.Group(); root.name = 'The other PC\'s RAM';
  root.userData = {units: 'mm', device: 'second-pc-ram', model: `G.Skill ${SECOND_RAM.model} ${SECOND_RAM.part}`, length: DIMM_LENGTH};
  const sticks = [], markings = [], failed = [];
  for (const slot of SECOND_RAM.slots) {
    if (!usable(datum)) {failed.push({slot, reason: 'no datum to stand the board by'}); continue;}
    try {
      const view = createRamStick(T, SECOND_RAM.model);
      stand(T, view.root, datum, slot);
      view.root.name = `${SECOND_RAM.model} · ${slot}`;
      root.add(view.root);
      sticks.push({slot, model: SECOND_RAM.model, part: SECOND_RAM.part, root: view.root, markings: view.markings});
      markings.push(...view.markings);
    } catch (error) {
      failed.push({slot, reason: String(error?.message ?? error)});
    }
  }
  return {root, sticks, markings, failed};
}
