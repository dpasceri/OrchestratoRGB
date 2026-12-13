/**
 * The other PC on the desk, a slave this PC leads, as it stands there: its
 * Corsair 7000D AIRFLOW (case-7000d.js) with the HX1200i SHIFT in the bay
 * (case-psu-hx1200i.js), corner to corner with the mouse pad's far-left
 * corner as the owner sees it from the chair. Units: desk millimetres, as
 * case-model.js (+X toward this PC's front, +Y up, +Z toward this PC's glass,
 * the desk at y = 0), and the pad's own millimetres where said, as
 * case-mousepad.js (x to the owner's right, z toward the owner, the pad's
 * middle at 0).
 *
 * Its spot is worked out from named
 * numbers, never typed in, as the monitor's is:
 * - SECOND_PC_EYES: where the owner's eyes are, seated at the monitor: on its
 *   centre line, EYE_DISTANCE in front of the middle of its glass, as high as
 *   a point two thirds of the way up its picture. The height is an estimate
 *   and plays no part in the turn;
 * - SECOND_PC_CORNER: the pad's far-left corner from the chair, the end of
 *   the pad away from this PC, on its back edge: the square corner its
 *   rounded one (31 mm) is cut from;
 * - SECOND_PC_FRONT_CORNER: the case's front corner on its glass side, the
 *   corner of its footprint as the model draws it: the bezel's front face
 *   (CASE_7000D_BODY.front) on the glass side's plane (CASE_7000D_BODY.half),
 *   where the caps at the foot and at the top of the bezel's glass-side
 *   pillar have their square corner. It is the corner of the case's whole box
 *   as well: nothing the case draws stands past either plane. The pillar
 *   between the caps is cut back a millimetre there, the front foot's outer
 *   wall ends half a millimetre behind the bezel (its rubber pad on the desk
 *   3.5 mm behind and 7.5 mm in), the pane's outer face is 0.4 mm in, and the
 *   hinges are at the back;
 * - that corner stands SECOND_PC_GAP out from the pad's corner along the
 *   corner's own diagonal, as far to the left as to the back;
 * - the case stands upright on the desk, turned about the vertical only, so
 *   that its glass looks straight at the eyes: the level normal through the
 *   middle of the pane's outer face (halfway along it, as the model draws it:
 *   GLASS_7000D) runs to them. With the corner fixed that is one right triangle, seen from
 *   above: the eyes, the foot of that normal level with the corner, and the
 *   corner. The turn is worked out from it in closed form below.
 * So the whole case stands to the left of the pad's left end, its front by
 * the pad's back-left corner, to the right of the glass as the owner looks at
 * it, and its rear to their left, nearer the chair. The numbers to nudge it
 * by are EYE_DISTANCE and SECOND_PC_GAP. With the sample build's numbers,
 * from the eyes the monitor's left end hides none of the pane, only a sliver
 * of the bezel at the front corner: 2 % of the case as they see it (measured
 * on the page). The gap leaves the case 24.8 mm from
 * the pad's lit rim. The light the rim throws on the desk reaches 40 mm out,
 * so the case's corner stands on its last band, where that light has faded
 * below a twentieth.
 *
 * In the case stand its own parts, each built by its own module
 * in the case's millimetres: the board, MSI's MAG B550 TOMAHAWK MAX WIFI, on
 * the case's standoffs at ATX_DATUM_7000D (case-board-b550tomahawk.js),
 * without AM4's own retention brackets, which come off when the cooler goes
 * on; its four Ripjaws V sticks in its four slots (case-second-ram.js); and
 * its iCUE LINK TITAN 360 RX LCD, the pump on the socket, the radiator in the
 * top between the two rows of fans the map has there and the tubes laid clear
 * of the board's own parts (case-second-cooler.js, its hoses lying
 * out of the head's left and under it). The cooler's screen and its lit parts are
 * built dark here: the page lights them (case-second-lights.js its lights,
 * case-second-screen.js its screen, as that PC shows them). Its graphics
 * card stands in it too, Gigabyte's AORUS RX 9070 XT ELITE upright on the
 * case's own vertical bracket as photographs of a real one show it
 * (case-second-card.js), its lit parts dark; the case is then built with that
 * bracket's opening (createCase7000D's `verticalMount`), and as it comes,
 * eight level covers, when the card cannot be built. The case stands without
 * its cable cover where the build says so (createCase7000D's `cableCover`):
 * Corsair has the cover off for fans on the tray's bracket beside the board,
 * and a cover drawn there would stand in front of them.
 * Each part is built in its own guard: one that cannot be built is left out,
 * said once on the console, and the rest stand. Its fans come from that machine's own map
 * (case-second-fans.js; docs/MULTI_MACHINE.md, "The map").
 *
 * A mapped PC in another case. The map says which kind of case a
 * PC is in (the stream's `machines` event, `case`), and only the 7000D has a
 * drawing with these parts. For any other name `dress` stands the plain box
 * (case-plain.js) in the same spot, the same way round, and puts the 7000D and
 * its parts away: the `plain` case, and a name this page has never heard of,
 * which must not break the page (docs/VIEWER.md, "New hardware must never break
 * the view"). The fans stand in it where the map puts them, by the same
 * module. The box is built the first time it is wanted, so a page that never
 * needs it builds nothing. With no map, or a map that names no case, what
 * stands stays: the 7000D on a page that was never told a case, and whichever
 * was told last after that (the viewer tells no map while the lighting app
 * restarts, and the box must not turn into a 7000D for those seconds).
 *
 * This PC itself, drawn the same way. A PC with devices on a map of its own
 * (its own hubs, fans on a plug of its board's light chip: a part of
 * parts.MAPPED) is a mapped PC too, however each device is plugged in, and the
 * viewer tells its map as it tells a slave's (the `machines` event's `own`). So one function draws a mapped PC, createMappedPC, wherever it
 * stands: the other PC beside the desk with its parts in its 7000D as the
 * build names them (createSecondPC), and this PC in the main place of the page with nothing
 * but what its map names (createOwnPC): its case by the map's kind, its fans
 * where the map puts them (case-second-fans.js), and its cooler's head where
 * the map has one. ownPcStatus says in words what stands there and why.
 *
 * One PC's own, said in its build. What of the parts above stands in the
 * other PC's 7000D (its power supply, its cable cover, its board, memory,
 * cooler and graphics card), the two numbers its spot is worked out from and
 * the line its card says of it are data of the PC the page runs on
 * (orchestratorgb/pc/build.py: `second-pc`, `distances`, `about`), read from the page's
 * copy of it (case-build.js). The sample build has what this header tells.
 * How each part goes into the case stays here and in the parts' own modules.
 * Pure geometry and numbers: no DOM, network, storage or hardware access.
 */
import { createCase7000D, CASE_7000D_DIMENSIONS, CASE_7000D_BODY, GLASS_7000D, ATX_DATUM_7000D } from './case-7000d.js';
import { createCasePlain, CASE_PLAIN_DIMENSIONS } from './case-plain.js';
import { createTitanPump } from './case-titan.js';
import { COOLER_GROUPS } from './case-second-lights.js';
import { createB550Tomahawk } from './case-board-b550tomahawk.js';
import { createSecondRam } from './case-second-ram.js';
import { createSecondCooler } from './case-second-cooler.js';
import { createSecondCard } from './case-second-card.js';
import { PAD_DIMENSIONS, PAD_POSE, padToCase, caseToPad } from './case-mousepad.js';
import { MONITOR_POSE, MONITOR_SCREEN } from './case-monitor.js';
import { BUILD } from './case-build.js';

const RAD = Math.PI / 180;

// ---- the numbers to nudge ---------------------------------------------------------
// Both are this PC's own, said in its build (orchestratorgb/pc/build.py, `distances`).
// How far in front of the middle of the monitor's glass the eyes are of whoever sits at it.
export const EYE_DISTANCE = BUILD.distances.eyes;
// How far out from the pad's square corner the case's corner stands, along the corner's diagonal.
export const SECOND_PC_GAP = BUILD.distances['second-pc'];

// ---- where it stands, worked out --------------------------------------------------
// The eyes, in pad millimetres: the monitor's own frame has x = 0 on its centre
// line and z = 0 at the middle of its glass, facing +z, so they are at
// (0, height, EYE_DISTANCE) in it, turned and moved where MONITOR_POSE puts it.
const EYE_HEIGHT = MONITOR_SCREEN.bottom + MONITOR_SCREEN.height * 2 / 3;
const monitorTurn = MONITOR_POSE.rotationY * RAD;
export const SECOND_PC_EYES = Object.freeze(caseToPad([MONITOR_POSE.position[0] + EYE_DISTANCE * Math.sin(monitorTurn),
  MONITOR_POSE.position[1] + EYE_HEIGHT, MONITOR_POSE.position[2] + EYE_DISTANCE * Math.cos(monitorTurn)]));
// The pad's far-left corner from the chair, on the desk (pad millimetres).
export const SECOND_PC_CORNER = Object.freeze([-PAD_DIMENSIONS.width / 2, 0, -PAD_DIMENSIONS.depth / 2]);
// The case's front corner on its glass side, on the desk, in the case's own millimetres.
export const SECOND_PC_FRONT_CORNER = Object.freeze([CASE_7000D_BODY.front, 0, CASE_7000D_BODY.half]);
// The middle of the pane's outer face, in the case's own millimetres; its
// height is the pane's middle, which plays no part in where the case stands.
export const SECOND_PC_GLASS_MIDDLE = Object.freeze([(GLASS_7000D.x[0] + GLASS_7000D.x[1]) / 2, (GLASS_7000D.y[0] + GLASS_7000D.y[1]) / 2, GLASS_7000D.outer]);
// Where the case's corner stands on the pad: GAP out from the pad's corner,
// as far to the left (-x) as to the back (-z).
const SPOT = [SECOND_PC_CORNER[0] - SECOND_PC_GAP / Math.SQRT2, SECOND_PC_CORNER[2] - SECOND_PC_GAP / Math.SQRT2];
// The right triangle. In the case's own frame the eyes stand square out from
// the glass's middle, at (middle's x, corner's z + OUT), and the corner is
// ALONG further toward the front, level with the right angle. The eyes'
// distance from the corner, REACH, is the same on the pad, which gives OUT.
const [EX, , EZ] = SECOND_PC_EYES, [FX, , FZ] = SECOND_PC_FRONT_CORNER;
const ALONG = FX - SECOND_PC_GLASS_MIDDLE[0], REACH = Math.hypot(SPOT[0] - EX, SPOT[1] - EZ), OUT = Math.sqrt(REACH * REACH - ALONG * ALONG);
// The case's turn on the pad, a: its own (x, z) lies on the pad as
// (x cos a + z sin a, -x sin a + z cos a), which adds a to a direction's angle
// atan2(x, z). The line from the eyes to the corner runs (ALONG, -OUT) in the
// case's frame and from the eyes to SPOT on the pad.
const TURN = Math.atan2(SPOT[0] - EX, SPOT[1] - EZ) - Math.atan2(ALONG, -OUT), COS = Math.cos(TURN), SIN = Math.sin(TURN);
// The level line of sight from the eyes to the middle of the glass, as a unit
// direction on the pad: straight back along the glass's outward normal, the
// case's +Z, which lies on the pad as (sin a, 0, cos a).
export const SECOND_PC_SIGHT = Object.freeze([-SIN, 0, -COS]);
// The case's origin (the middle of the floor under it) on the pad: the spot,
// less the corner turned with the case.
const ORIGIN_ON_PAD = [SPOT[0] - (FX * COS + FZ * SIN), 0, SPOT[1] - (-FX * SIN + FZ * COS)];
// On the desk beside the pad (padToCase keeps the height: the desk's), its
// turn the pad's and its own, in degrees from -180 to 180.
export const SECOND_PC_POSE = Object.freeze({position: Object.freeze(padToCase(ORIGIN_ON_PAD)),
  rotationY: ((PAD_POSE.rotationY + TURN / RAD) % 360 + 540) % 360 - 180});

// ---- what stands in it ------------------------------------------------------------------
// What the page can stand in the other PC's 7000D, and what it can be told of
// how that stands, by the place: the names a PC's build may say there
// (orchestratorgb/pc/build.py, `second-pc`; its SECOND_PC has the same names, and
// tests/test_case_build.py holds the two alike). `none` and `off`: nothing
// stands there. `head` and `tubes` are the cooler's (case-second-cooler.js).
export const SECOND_PC_FITS = Object.freeze({
  supply: Object.freeze(['hx1200i', 'none']),
  'cable-cover': Object.freeze(['on', 'off']),
  board: Object.freeze(['b550-tomahawk', 'none']),
  memory: Object.freeze(['ripjaws-v', 'none']),
  cooler: Object.freeze(['titan-360', 'none']),
  head: Object.freeze(['front', 'rear']),
  tubes: Object.freeze(['front', 'rear']),
  card: Object.freeze(['aorus-9070xt', 'none']),
});
// Whether this PC's build names `name` for a place of the other PC.
const fitted = (place, name) => BUILD['second-pc'][place] === name;
// The memory, the cooler and the graphics card stand on the board or are
// plugged into it: each is drawn only where the build names the board too.
const onBoard = (place, name) => fitted('board', 'b550-tomahawk') && fitted(place, name);

// ---- its card -----------------------------------------------------------------------
// The case's own name and kind, and a line that is this PC's own to say of the
// other PC on the desk (its build's `about`): a person's words, which the page shows as text.
export const SECOND_PC_INFO = Object.freeze({
  model: 'Corsair 7000D AIRFLOW',
  kind: 'PC case · Corsair',
  about: BUILD.about['second-pc'],
});
// Its own parts that createSecondPC stands in the case, by the card's names for
// them: those this PC's build names.
export const SECOND_PC_PARTS = Object.freeze([fitted('board', 'b550-tomahawk') && 'board', onBoard('memory', 'ripjaws-v') && 'memory',
  onBoard('cooler', 'titan-360') && 'cooler', onBoard('card', 'aorus-9070xt') && 'graphics card'].filter(Boolean));
const listed = words => words.length < 2 ? words.join('') : `${words.slice(0, -1).join(', ')} and ${words.at(-1)}`;
// What is drawn of its parts, in words: those of SECOND_PC_PARTS that stand
// (`parts`) and any that could not be drawn. (The cooler's lights and the
// graphics card's are lit as that PC lights them, case-second-lights.js; the
// cooler's screen shows that PC's frame, case-second-screen.js.)
function partWords(parts) {
  if (!SECOND_PC_PARTS.length) return 'Nothing else of it is drawn.';
  const standing = SECOND_PC_PARTS.filter(part => parts.includes(part)), left = SECOND_PC_PARTS.filter(part => !parts.includes(part));
  const said = [];
  if (standing.length) said.push(`Its ${listed(standing)} ${standing.length === 1 ? 'stands' : 'stand'} in it`);
  if (left.length) said.push(`${said.length ? 'its' : 'Its'} ${listed(left)} could not be drawn`);
  return `${said.join('; ')}.`;
}
// What the card can say of it. `machine` is that PC as the stream's `machines`
// event tells it (fan_map.py, stream_machines), `fans` how many of its fans
// stand drawn (case-second-fans.js), `parts` which of its own parts stand
// (createSecondPC's `parts`). Without the event the page has no word from
// that PC and says what is drawn. With it: whether the line to it is up, and
// how many fans stand where its own map puts them. While it follows this PC
// its fans show what it shows of the theme (case-second-fans.js, light). Its
// board, memory, cooler and graphics card stand whether or not it is on the
// line; the cooler's lights, its screen and the graphics card's lights are lit
// with the fans.
export function secondPcStatus(machine = null, fans = 0, parts = SECOND_PC_PARTS) {
  const stood = Array.isArray(parts) ? parts : [], own = partWords(stood);
  if (!machine) return {state: 'unknown', text: SECOND_PC_PARTS.some(part => stood.includes(part)) ? 'Its case and parts are drawn' : 'Its case is drawn',
    where: `Its fans are not on this page yet. ${own}`};
  const count = fans === 1 ? '1 fan stands' : `${fans} fans stand`;
  return {state: machine.live ? 'ok' : 'unknown', text: machine.live ? 'Follows this PC' : 'Not on the line right now',
    where: `${fans ? `${count} where its map puts them${machine.live ? ', lit as that PC lights them' : ''}` : 'Its fans are not on this page yet'}. ${own}`};
}

// ---- a mapped PC in another case ------------------------------------------------------
// Which drawing a map's kind of case gets: the 7000D's for `7000d`, the plain
// box for every other name, known here or not, and null for no name at all (no
// map, or one that does not say): what stands then stays.
export const secondCaseDrawing = name => typeof name !== 'string' || name === '' ? null : name === '7000d' ? '7000d' : 'plain';
// The card of a PC drawn in the plain box. It says
// what the box is: no maker's case, and no real millimetres.
export const SECOND_PC_PLAIN_INFO = Object.freeze({
  model: 'A plain case',
  kind: 'PC case · not drawn from a real one',
  about: 'The other PC. Nobody has drawn its case, so it stands in a plain box: each fan is on the side its map says and in its turn along that side, '
    + 'not at the real millimetres of that case.',
});
// Both mapped PCs use the same case names in the camera controls.
export const SECOND_PC_TABS = Object.freeze({'7000d': '7000D', plain: 'Case'});
// What the card says of it: whether it is on the line, and how many of its
// fans stand in the box. No part of it but its fans is drawn there, and its
// cooler's head where its map places one (createMappedPC). With none
// standing it says only that, as the 7000D's card does: why is not known here
// (no fan placed yet, a case the viewer has no places of, or no word from the
// lighting app just now).
export function secondPlainStatus(machine = null, fans = 0) {
  const count = fans === 1 ? '1 fan stands' : `${fans} fans stand`, live = Boolean(machine?.live);
  return {state: live ? 'ok' : 'unknown', text: live ? 'Follows this PC' : 'Not on the line right now',
    where: `${fans ? `${count} where its map puts them${live ? ', lit as that PC lights them' : ''}` : 'Its fans are not on this page yet'}. `
      + 'Its case is a plain box; nothing else of it is drawn but its cooler\'s head, where its map places one.'};
}

// ---- a mapped PC, drawn: the one way, for a slave and for this PC itself ----------------
// The box that holds every case drawn for a mapped PC, in the case's own
// millimetres (the 7000D and the plain box are one size): what the page's tabs
// frame such a PC by, wherever it stands.
const widest = k => Math.max(CASE_7000D_DIMENSIONS[k], CASE_PLAIN_DIMENSIONS[k]);
export const MAPPED_PC_BOX = Object.freeze({min: Object.freeze([-widest('length') / 2, 0, -widest('width') / 2]),
  max: Object.freeze([widest('length') / 2, widest('height'), widest('width') / 2])});
// The main place of the page: the middle of the floor, square to it, where the
// FRAME 5000D stands when the page draws it.
export const MAIN_PLACE = Object.freeze({position: Object.freeze([0, 0, 0]), rotationY: 0});
const three = v => Array.isArray(v) && v.length === 3 && v.every(Number.isFinite);

// A mapped PC where `pose` puts it, in a root of its own named `name`, whose
// own millimetres are its case's: a tap on anything in it is a tap on `device`.
// What stands in it is said by that PC's own map alone, as the stream's
// `machines` event tells it (fan_map.py): `dress(name, devices)` stands the
// drawing its kind of case gets (secondCaseDrawing; no name leaves what
// stands) and returns true when the picture changed. `drawing` is which one
// stands: '7000d', 'plain', or null before any did.
//
// The 7000D comes in two ways. `furnish(T, {anisotropy, part, root})` builds
// it now with one PC's own parts in it and returns {tower, board, ram, cooler,
// card, parts, roots, markings, cooled} (the other PC's: furnishSecond;
// `cooled` says whether a cooler is among those parts, built or not).
// Without it the 7000D is built the first time a map names it, as a case alone:
// no power supply, since the map names none, and without its cable cover,
// which would stand in front of fans on the tray beside the board.
//
// A cooler's head: a case that has no cooler of its own (the plain box, the
// 7000D as a case alone or with parts that name none) is given one where the
// map places a liquid cooler (`titan`) or its screen cap (`cap`): the pump
// with its cap (case-titan.js),
// the middle of its lit side at that device's place, its screen upright and
// facing the way out there. Which way round a real head is turned, where its
// radiator is and how its hoses lie the map does not say, so none of that is
// drawn. It is `head` while it stands, and the page lights it as it lights the
// furnished one (case-second-lights.js).
//
// Whatever is built after the page's start is in `late` ({root, markings}),
// for the page to give what it gave every part at its start. A case or a head
// that cannot be built is left out and said once: the fans then stand without
// it, and the page stands. `reflect(map)` is the room every pane here
// reflects, for one that has no pane yet. `info`, `tab` and `status(machine,
// fans)` are the card, the tab's word and what the card says, from `words`
// ({info: {'7000d', plain, none}, tabs, status(drawing, machine, fans, parts)}).
export function createMappedPC(T, {anisotropy = 4, pose = MAIN_PLACE, name, device, furnish = null, words} = {}) {
  const root = new T.Group(); root.name = name;
  root.userData = {units: 'mm', dimensions: CASE_7000D_DIMENSIONS, device};
  root.position.fromArray(pose.position); root.rotation.y = pose.rotationY * RAD;
  // Each part in its own guard: one that cannot be built is left out and said
  // once, and the rest stand (docs/VIEWER.md, "New hardware must never break the view").
  const part = (what, make) => {
    try {return make();} catch (error) {console.warn(`${name}: its ${what} could not be drawn`, error); return null;}
  };
  let seven = furnish ? furnish(T, {anisotropy, part, root}) : null;
  const furnished = Boolean(seven), cooled = furnished && seven.cooled !== false, late = [], tried = new Set(furnished ? ['7000d'] : []);
  let drawing = furnished ? '7000d' : null, plain = null, room = null;
  let head = null, headTried = false, headAt = '';
  function build(wanted) {
    if (tried.has(wanted)) return;
    tried.add(wanted);
    if (wanted === 'plain') {
      plain = part('plain case', () => createCasePlain(T, {anisotropy}));
      if (plain) {plain.glass.envMap = seven?.tower.glass.envMap ?? room; root.add(plain.root); late.push(plain);}      // its pane reflects the room the 7000D's does
    } else {
      const tower = part('case', () => createCase7000D(T, {anisotropy, supply: false, cableCover: false}));
      if (tower) {tower.glass.envMap = room; root.add(tower.root); late.push(tower);}
      seven = tower && {tower, board: null, ram: null, cooler: null, card: null, parts: Object.freeze([]), roots: [tower.root], markings: tower.markings};
    }
  }
  // The head for a case with no cooler of its own, where `devices` place one: built once, stood by the device's own place.
  function cool(devices) {
    const own = drawing !== null && !(cooled && drawing === '7000d');
    const posed = kind => own ? devices.find(d => d?.kind === kind && [d.at, d.up, d.out].every(three)) : undefined;
    const wanted = posed('titan') ?? posed('cap') ?? null;
    if (wanted && !headTried) {
      headTried = true;
      head = part('cooler', () => createTitanPump(T, {bracket: null}));
      if (head) {head.root.visible = false; root.add(head.root); late.push({root: head.root, markings: []});}
    }
    const at = wanted && head ? JSON.stringify([wanted.kind, wanted.at, wanted.up, wanted.out]) : '';
    if (at === headAt) return false;
    headAt = at;
    if (!head) return false;
    // In the guard every part has: a head that cannot be stood is put away, said once, and the rest stands.
    head.root.visible = Boolean(at) && part('cooler', () => {
      // The head's own +Y (up through its cap) is the way out of the case there, and its screen's up (-Z) the place's up.
      const up = new T.Vector3(...wanted.up), out = new T.Vector3(...wanted.out);
      head.root.quaternion.setFromRotationMatrix(new T.Matrix4().makeBasis(new T.Vector3().crossVectors(up, out), out, up.clone().negate()));
      const lit = head.lights.find(light => light.group === COOLER_GROUPS[wanted.kind]).mesh.geometry;
      lit.computeBoundingBox();
      head.root.position.fromArray(wanted.at).sub(lit.boundingBox.getCenter(new T.Vector3()).applyQuaternion(head.root.quaternion));
      return true;
    }) === true;
    return true;
  }
  function dress(caseName, devices = []) {
    const wanted = secondCaseDrawing(caseName), changes = wanted !== null && wanted !== drawing;
    if (changes) {
      build(wanted);
      drawing = wanted;
      for (const one of seven?.roots ?? []) one.visible = drawing === '7000d';
      if (plain) plain.root.visible = drawing === 'plain';
    }
    return cool(Array.isArray(devices) ? devices : []) || changes;
  }
  return {root, dress, late,
    get tower() {return seven?.tower ?? null;},
    get glass() {return seven?.tower.glass ?? null;},
    get markings() {return seven?.markings ?? [];},
    get supply() {return seven?.tower.supply ?? null;},
    get board() {return seven?.board ?? null;},
    get ram() {return seven?.ram ?? null;},
    get cooler() {return seven?.cooler ?? null;},
    get card() {return seven?.card ?? null;},
    get parts() {return seven?.parts ?? Object.freeze([]);},
    get drawing() {return drawing;},
    get plain() {return plain;},
    get head() {return head?.root.visible ? head : null;},
    reflect(map) {room = map; for (const pane of [seven?.tower.glass, plain?.glass]) if (pane) pane.envMap = map;},
    get info() {return words.info[drawing ?? 'none'];},
    get tab() {return words.tabs[drawing ?? 'plain'];},
    status: (machine, fans) => words.status(drawing, machine, fans, seven?.parts ?? [])};
}

// The other PC's own parts in its 7000D, for createMappedPC, as this PC's
// build names them (SECOND_PC_FITS): the case (with its power supply and its
// cable cover where the build has them), and standing in it, each as its module
// returns it, `board` (createB550Tomahawk's), `ram` (createSecondRam's),
// `cooler` (createSecondCooler's: the page reaches its screen and its lit parts
// by it) and `card` (createSecondCard's: the card on its vertical bracket, its
// five lit parts as `card.lights`), each null where the build names none or it
// could not be built; `parts`, the names of those that stand (of
// SECOND_PC_PARTS), for the card; `roots`, what is put away when another case
// stands; `markings`, its printed ones (the case's, the board's, the sticks'
// and the graphics card's). Each part's root is in the other PC's root, in
// the case's own millimetres.
function furnishSecond(T, {anisotropy, part, root}) {
  const named = name => SECOND_PC_PARTS.includes(name);
  // The graphics card first: the case takes its bracket's opening only when
  // the card on it stands, and is as it comes otherwise.
  const card = named('graphics card') ? part('graphics card', () => createSecondCard(T, {datum: ATX_DATUM_7000D, anisotropy})) : null;
  const tower = createCase7000D(T, {anisotropy, supply: fitted('supply', 'hx1200i'), verticalMount: Boolean(card), cableCover: fitted('cable-cover', 'on')});
  root.add(tower.root);
  // The board's own AM4 brackets come off when the cooler goes on.
  const board = named('board') ? part('board', () => createB550Tomahawk(T, {datum: ATX_DATUM_7000D, brackets: !named('cooler')})) : null;
  const ram = named('memory') ? part('memory', () => createSecondRam(T, {datum: ATX_DATUM_7000D})) : null;
  // A stick that cannot be built is left out by createSecondRam itself, which names it.
  if (ram?.failed.length) console.warn(`The other PC: ${listed(ram.failed.map(({slot, reason}) => `the stick in ${slot} (${reason})`))} could not be drawn`);
  // The cooler says itself which of its parts could not be drawn. Handed the
  // board, its tubes keep clear of the board's own parts.
  const cooler = named('cooler') ? part('cooler', () => createSecondCooler(T, {datum: ATX_DATUM_7000D, board: board?.root ?? null, anisotropy})) : null;
  for (const built of [board, ram, cooler, card]) if (built) root.add(built.root);
  const parts = Object.freeze([board && 'board', ram?.sticks.length && 'memory', (cooler?.pump || cooler?.radiator) && 'cooler', card && 'graphics card'].filter(Boolean));
  return {tower, board, ram, cooler, card, parts, cooled: named('cooler'), roots: [tower.root, ...[board, ram, cooler, card].filter(Boolean).map(built => built.root)],
    markings: [...tower.markings, ...board?.markings ?? [], ...ram?.markings ?? [], ...card?.markings ?? []]};
}
const SECOND_PC_WORDS = Object.freeze({info: Object.freeze({'7000d': SECOND_PC_INFO, plain: SECOND_PC_PLAIN_INFO, none: SECOND_PC_INFO}), tabs: SECOND_PC_TABS,
  status: (drawing, machine, fans, parts) => drawing === 'plain' ? secondPlainStatus(machine, fans) : secondPcStatus(machine, fans, parts)});

// The other PC where SECOND_PC_POSE puts it: createMappedPC with the parts
// this PC's build names for its 7000D (furnishSecond), its glass's material for
// the page's studio as `glass`, and each part as that names it. A mapped PC in
// another case stands in the plain box in the same spot, the 7000D and its
// parts put away (`dress`).
export function createSecondPC(T, {anisotropy = 4} = {}) {
  return createMappedPC(T, {anisotropy, pose: SECOND_PC_POSE, name: 'The other PC', device: 'second-pc', furnish: furnishSecond, words: SECOND_PC_WORDS});
}

// ---- this PC itself, where it has devices on a map of its own ---------------------------
// The card of this PC in the main place, by the case that stands: the 7000D
// when its own map names that case, the plain box for any other, and before
// any stands. The words name no maker the map does not, and never call the
// plain box the person's case.
export const OWN_PC_INFO = Object.freeze({
  '7000d': Object.freeze({model: 'Corsair 7000D AIRFLOW', kind: 'PC case · Corsair',
    about: 'This PC, in the case its own map names. Each device of its map stands in it where the map puts it, however it is plugged in; nothing else of it is drawn.'}),
  plain: Object.freeze({model: 'A plain case', kind: 'PC case · not drawn from a real one',
    about: 'This PC. Nobody has drawn its case, so it stands in a plain box: each fan is on the side its map says and in its turn along that side, '
      + 'not at the real millimetres of that case.'}),
  none: Object.freeze({model: 'This PC', kind: 'PC case', about: 'This PC, as its own map has it. Nothing of it stands here yet.'}),
});
// A map's kinds of device in words (kinds.py), as the mapper's page has them, for the page's list of lights.
export const MAPPED_DEVICE_WORDS = Object.freeze({qx: 'QX fan', lx: 'LX fan', rx: 'RX fan', titan: 'TITAN cooler', cap: 'the cooler\'s screen cap',
  fan120: 'plain fan', fan140: 'plain fan', fan200: 'plain fan', other: 'device'});
const KEEPER_LOG = 'keeper.log in this PC\'s own folder says';
// How a device is given its place (SETUP.md, step 6): on the mapper's page, which works in a browser on that PC alone.
const OWN_PC_HOW = 'A place is given on the mapper\'s page: /map, in a browser on this PC.';
// What stands of this PC and why, in plain words, from what the app says of
// its own map: `own` of the stream's `machines` event (fan_map.py, own_entry),
// null when the app does not say, undefined before the stream has. {state,
// text, where: for its card; line: why the main place is empty or unlit, or
// what of its devices is not drawn, '' when it stands lit and whole; bare:
// nothing can stand there yet; lit: its lights are drawn; devices, placed: how
// many of its devices have lights, and how many of those a place in its map}.
// The words never call what is drawn that PC's case: it may be the plain box.
export function ownPcStatus(own) {
  const devices = Array.isArray(own?.devices) ? own.devices.filter(d => Number.isInteger(d?.lights) && d.lights > 0) : [];
  const placed = devices.filter(d => typeof d.place === 'string' && d.place), counts = {devices: devices.length, placed: placed.length};
  const none = (line, text = 'No word from the lighting app') => ({state: 'unknown', text, where: line, line, bare: true, lit: false, ...counts});
  if (own === undefined) return none('Asking the lighting app what this PC\'s map has…', 'Asking the lighting app');
  if (!own) return none('The lighting app does not say what this PC\'s map has. Is it running, and was it started after this PC\'s config named '
    + 'what brings devices onto it (icue-link-hub for its own hubs, it8297-fans for fans on its board\'s plug)?');
  if (!own.mapped) return none(`The lighting app has not said what is plugged into this PC yet: a hub it would take is not plugged in, or another program has it. ${KEEPER_LOG} which.`,
    'Nothing is held yet');
  if (!own.case) return none('This PC\'s map does not say which case it is in, so nothing can stand here yet. Say it on this PC: python3 -m orchestratorgb.map.machine case NAME '
    + '(python3 -m orchestratorgb.map.machine cases lists them).', 'Its case is not said yet');
  // What of its devices is not drawn, each lit all the same and listed with the page's lights: one with no place yet,
  // and one that has a place and no drawing (the viewer tells no pose of a kind the map does not know).
  const rest = devices.length - placed.length, undrawn = placed.filter(d => !three(d.at)).length;
  const many = devices.length === 1 ? 'the one lit device' : `the ${devices.length} lit devices`;
  const notes = [!devices.length ? 'Nothing with lights is plugged into this PC where its map has it.'
    : !placed.length ? `Its map gives ${devices.length === 1 ? `${many} no place yet, so it is not drawn` : `none of ${many} a place yet, so none is drawn`}. ${OWN_PC_HOW}`
      : rest ? `${rest} of ${many} ${rest === 1 ? 'has' : 'have'} no place in its map yet and ${rest === 1 ? 'is' : 'are'} not drawn. ${OWN_PC_HOW}` : '',
  undrawn ? `${undrawn} of ${many} ${undrawn === 1 ? 'has' : 'have'} a place and no drawing here: lit all the same, and listed at the top right.` : ''];
  const stood = `${placed.length} of ${many} ${placed.length === 1 ? 'has' : 'have'} a place in its map`;
  const say = (state, text, why, lit = false) => {
    const line = [why, ...notes].filter(Boolean).join(' ');
    return {state, text, where: devices.length ? `${stood}. ${why}`.trim() : line, line, bare: false, lit, ...counts};
  };
  if (!own.live) return say('unknown', 'Not lit right now', `The lighting app does not light this PC's mapped devices right now, so what is drawn is unlit. ${KEEPER_LOG} why.`);
  if (own.test) return say('ok', 'Shows a test picture', 'A test picture for the map stands on this PC\'s mapped devices. The theme is back when it ends.');
  if (!own.follows) return say('unknown', 'Shows its still colour',
    `This PC's mapped devices show their one still colour, not a theme, so what is drawn is unlit. ${KEEPER_LOG} why.`);
  return say('ok', own.follows === 'master' ? 'Lit as its master plays' : 'Lit as this PC plays', '', true);
}
const OWN_PC_WORDS = Object.freeze({info: OWN_PC_INFO, tabs: SECOND_PC_TABS,
  status: (drawing, machine) => ownPcStatus(machine)});

// This PC itself in the main place of the page, where it has devices on a map
// of its own: createMappedPC with nothing in it but what its own map names.
export function createOwnPC(T, {anisotropy = 4} = {}) {
  return createMappedPC(T, {anisotropy, pose: MAIN_PLACE, name: 'This PC', device: 'own-pc', words: OWN_PC_WORDS});
}
