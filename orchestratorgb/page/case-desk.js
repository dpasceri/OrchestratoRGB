/**
 * What of the desk stands on this PC's page.
 *
 * The page builds what this PC has and nothing else (docs/MULTI_MACHINE.md, "For
 * anyone's PC"). The viewer says what that is, once, before anything is built: `desk`
 * in its topology read, {parts: the names of the PC's parts (orchestratorgb/devices/parts.py), draws:
 * the names of the drawings that stand}, worked out from the PC's config and its build by
 * orchestratorgb/page/drawings.py, whose names DRAWS repeats. deskPlan() turns that word into what
 * the page builds, which tabs it then has and which it opens on. A name this page does
 * not know is left out, and nothing is built that was not named.
 *
 * The main place is the middle of the floor, where the tabs of the first group look.
 * One of two things stands there: the FRAME 5000D with its twelve fans (`frame-5000d`,
 * the plan's `pc`), or, on a PC whose fans are those of its own map (`own-pc`, the
 * plan's `own`), that PC in the case its map names, drawn as a mapped PC is
 * (case-second-pc.js, createMappedPC). The two are never one PC's; told both, the page
 * stands the FRAME 5000D. Either is the box `things.pc`, which those tabs frame.
 * Another case there is another name in DRAWS, a box of its own as the plan's
 * `things.pc`, and a branch of its own where the page builds the case.
 *
 * Pure: no DOM, network, hardware or three.js.
 */
import { THINGS, VIEWS, GROUPS } from './case-views.js';
import { KEYBOARD_DIMENSIONS } from './case-keyboard.js';
import { GPUS, CARD_DRAWS } from './case-gpus.js';
import { MAPPED_PC_BOX } from './case-second-pc.js';

// Every drawing the viewer may name, in the order it names them (drawings.py, PAGE).
export const DRAWS = Object.freeze(['frame-5000d', 'own-pc', 'keyboard', 'mouse', 'mousepad', 'headset-stand', 'board', 'memory', 'processor',
  'card-top', 'card-middle', 'card-bottom', 'power-supply', 'monitor', 'palm-rest', 'antenna', 'light-towers', 'second-pc']);
// A drawn graphics card's name, by the board's slot it is drawn in (case-gpus.js, which stands the cards).
export { CARD_DRAWS };

// The viewer's word from its topology read, as {parts, draws} of names, or null when it
// says none: an older viewer, which knew of one PC only, or an answer
// that is not one. The page then builds nothing and asks again (case-view.js).
export function deskSaid(topology) {
  const desk = topology?.desk;
  if (!desk || typeof desk !== 'object' || !Array.isArray(desk.parts) || !Array.isArray(desk.draws)) return null;
  const names = list => list.filter(name => typeof name === 'string');
  return {parts: names(desk.parts), draws: names(desk.draws)};
}

// The keyboard's box without its palm rest: to its own front edge, not the rest's.
const KEYBOARD_ALONE = Object.freeze({...THINGS.keyboard, max: Object.freeze([THINGS.keyboard.max[0], THINGS.keyboard.max[1], KEYBOARD_DIMENSIONS.depth / 2])});
// A mapped PC's case in the main place: the box that holds every case drawn for one, standing as the FRAME 5000D does.
const OWN_PC = Object.freeze({min: MAPPED_PC_BOX.min, max: MAPPED_PC_BOX.max, position: THINGS.pc.position, rotationY: THINGS.pc.rotationY});

/**
 * What the page builds for the viewer's word (deskSaid's):
 *
 * - `pc`: the FRAME 5000D with its twelve fans and its front light line; in it `psu`
 *   (its power supply), `board`, `memory` (the sticks the PC's memory table lists),
 *   `processor` and `cards` (those of case-gpus.js's GPUS that stand, top to bottom);
 * - `own`: in the FRAME 5000D's place, where that does not stand, this PC in the case
 *   its own map names, with the devices of that map, however each is plugged in (the
 *   stream's `machines` event says which case and what stands in it; until it has, the
 *   place is empty);
 * - on the desk `keyboard` with its deck, its `palmRest`, `mouse`, `pad`, `stand`,
 *   `monitor`, `antenna` and `towers`, and beside it `second`, the other PC on the desk;
 * - `psuReading`: the PC has the power supply's readings (the part `icue-link-psu`), so
 *   its fan's speed is in the list;
 * - `things`: the box of each thing that stands, by its name in case-views.js's THINGS;
 * - `views`: the tabs that have something to show, in the tabs' order, each showing only
 *   what stands; `groups`: their groups; `home`: the tab the page opens on, the first of
 *   them, or null when nothing stands (`bare`);
 * - `lights`: the ids of the lights the page paints on a drawing; every other light the
 *   stream reports is in the list only.
 *
 * A view stands when its subject does, the first thing it shows; the Desk, which shows
 * everything, when anything does.
 *
 * A thing that stands in another is built only with it, whatever was named: the supply
 * and the board in the case, the memory, the processor and the cards in the board, the
 * palm rest at the keyboard. The viewer never names one without the other
 * (orchestratorgb/page/drawings.py, `needs`); this holds it for an answer that is not the viewer's.
 */
export function deskPlan(said) {
  const named = new Set((said?.draws ?? []).filter(name => DRAWS.includes(name))), parts = new Set(said?.parts ?? []);
  const has = name => named.has(name), pc = has('frame-5000d'), board = pc && has('board'), keyboard = has('keyboard');
  const plan = {pc, own: !pc && has('own-pc'), psu: pc && has('power-supply'), board, memory: board && has('memory'), processor: board && has('processor'),
    cards: Object.freeze(board ? GPUS.filter(card => has(CARD_DRAWS[card.slot])) : []), keyboard, palmRest: keyboard && has('palm-rest'),
    mouse: has('mouse'), pad: has('mousepad'), stand: has('headset-stand'), monitor: has('monitor'), antenna: has('antenna'),
    towers: has('light-towers'), second: has('second-pc'), psuReading: parts.has('icue-link-psu')};
  const things = {};
  if (plan.pc) things.pc = THINGS.pc;
  if (plan.own) things.pc = OWN_PC;
  if (plan.stand) things.stand = THINGS.stand;
  if (plan.towers) {things.tower1 = THINGS.tower1; things.tower2 = THINGS.tower2;}
  if (plan.antenna) things.antenna = THINGS.antenna;
  if (plan.pad) things.pad = THINGS.pad;
  if (plan.monitor) things.monitor = THINGS.monitor;
  if (plan.mouse) things.mouse = THINGS.mouse;
  if (plan.keyboard) things.keyboard = plan.palmRest ? THINGS.keyboard : KEYBOARD_ALONE;
  if (plan.second) things.secondPc = THINGS.secondPc;
  const stands = name => Object.prototype.hasOwnProperty.call(things, name);
  const views = VIEWS.filter(view => view.id === 'desk' ? view.show.some(stands) : stands(view.show[0]))
    .map(view => Object.freeze({...view, show: Object.freeze(view.show.filter(stands)), ...(view.also ? {also: Object.freeze(view.also.filter(stands))} : {})}));
  const lights = [...(plan.pc ? ['case-strip'] : []), ...(plan.mouse ? ['mouse'] : []), ...(plan.stand ? ['headset-stand'] : []),
    ...(plan.towers ? ['light-towers'] : []), ...(plan.pad ? ['mousepad'] : []), ...(plan.keyboard ? ['keyboard', 'deck-keys', 'deck-rings'] : [])];
  return Object.freeze({...plan, things: Object.freeze(things), views: Object.freeze(views),
    groups: Object.freeze(GROUPS.filter(group => views.some(view => view.group === group.id))),
    home: views[0]?.id ?? null, bare: views.length === 0, lights: Object.freeze(lights)});
}

// Where the camera looks on a page with nothing to show: at the main place, as the PC
// tab looks at a case there.
export const BARE_VIEW = VIEWS[0];

// What stands, in words: the 3D view's own label, read out to someone who cannot see
// it, and the short hint under it.
export function deskWords(plan) {
  const list = words => words.length < 2 ? words.join('') : `${words.slice(0, -1).join(', ')} and ${words.at(-1)}`;
  const inside = [plan.board && 'motherboard', plan.processor && 'processor', plan.memory && 'RAM',
    plan.cards.length && (plan.cards.length === 1 ? 'graphics card' : `${plan.cards.length} graphics cards`), plan.psu && 'power supply'].filter(Boolean);
  const stood = [plan.pc && `the Corsair FRAME 5000D with its twelve RGB fans${inside.length ? ` and its ${list(inside)}` : ''}`,
    plan.own && 'this PC as its own map has it, with each device of that map where the map puts it',
    plan.antenna && 'the Z-Wave antenna', plan.stand && 'the headset stand', plan.pad && 'the mouse pad', plan.mouse && 'the mouse',
    plan.keyboard && 'the keyboard', plan.monitor && 'the monitor', plan.towers && 'the two lighting towers', plan.second && 'the other PC'].filter(Boolean);
  const hint = `${plan.pc ? 'Tap a fan · ' : stood.length ? 'Tap a device · ' : ''}drag to turn · pinch to zoom`;
  if (!stood.length) return {label: 'Nothing of this PC is drawn here. Drag to turn, pinch to zoom.', hint: hint[0].toUpperCase() + hint.slice(1)};
  const first = stood[0][0].toUpperCase() + stood[0].slice(1);
  return {label: `${list([first, ...stood.slice(1)])}, live. ${plan.pc ? 'Tap a fan for its speed or a device for what it is' : 'Tap a device for what it is'}, drag to turn, pinch to zoom.`,
    hint};
}
