/**
 * AMD Radeon AI PRO R9700s, two-slot blower cards, in the X570 AORUS
 * XTREME's three x16 slots: ASUS's Turbo card and PowerColor's. Units: case
 * millimeters (+X front, +Y up, +Z glass side), as case-model.js.
 *
 * Which card sits in which slot is one PC's own, said in its build
 * (orchestratorgb/pc/build.py, `cards`; the sample build has two ASUS Turbo cards over a
 * PowerColor card), and which of the three a PC has is its config's. The
 * slots are the board's PCIEX16, PCIEX8 and PCIEX4 (ATX positions 2, 5 and
 * 7): from the top, slot cover 1 is fitted, the card in PCIEX16 takes covers 2
 * and 3, cover 4 is fitted, the card in PCIEX8 takes 5 and 6 and the one in
 * PCIEX4 7 and 8.
 *
 * Each card is built in its own frame (case-gpu-turbo.js,
 * case-gpu-powercolor.js) and set in its slot by a translation alone. The
 * frame: x along the card from the shroud's bracket end toward the case
 * front, y up from the PCB's mid-plane (backplate up, the blower's shroud
 * down), z up from the gold fingers' edge toward the glass. Both makers give
 * 266.7 × 111.1 × 40 mm. The fingers' run and the bracket's face are measured
 * on both makers' straight-on photographs (the bracket 46.7 mm before the
 * fingers, as the ATX spec's panel and Gigabyte's slot put them), the 3.5 mm
 * from the PCB to the bracket's top from the PCIe card outline. A card's
 * bracket stands on the rear panel's inner face (SLOT_PLANE), its fingers
 * then in its slot, seated 2.5 mm above the board.
 * Pure geometry: no DOM, network or hardware access.
 */
import { SLOT_PLANE } from './case-model.js';
import { BOARD_TOP, BOARD_FACE, PCIE_SLOTS } from './case-board.js';
import { createTurboR9700 } from './case-gpu-turbo.js';
import { createPowerColorR9700 } from './case-gpu-powercolor.js';
import { BUILD } from './case-build.js';

export const R9700_DIMENSIONS = Object.freeze({length: 266.7, height: 111.1, thickness: 40});
// In a card's frame: the gold fingers' run along x, the card's top (bracket
// and backplate side) and bottom (shroud side) in y, the bracket's outer face
// in x (the case's slot plane) and how far the fingers sit above the board.
export const CARD_FRAME = Object.freeze({fingers: Object.freeze([44.9, 127.8]), top: 3.5, bottom: -36.5, bracket: -1.8, seat: 2.5});
// Each model's card text, and its maker's PCI subsystem vendor id, by which
// the stream's `gpus` reading tells the PowerColor from the ASUS cards.
export const GPU_MODELS = Object.freeze({
  turbo: {name: 'ASUS Turbo Radeon AI PRO R9700 32GB', short: 'ASUS Turbo', kind: 'Graphics card · ASUS', maker: '1043', build: createTurboR9700},
  powercolor: {name: 'PowerColor Radeon AI PRO R9700 32GB', short: 'PowerColor', kind: 'Graphics card · PowerColor', maker: '148c', build: createPowerColorR9700},
});
// The R9700's own PCI ids (AMD, Navi 48), and what its card says it is.
export const R9700_PCI = Object.freeze({vendor: '1002', device: '7551'});
export const R9700_ABOUT = 'AMD\'s Radeon AI PRO R9700: 32 GB of graphics memory, cooled by a blower fan that pushes its heat out through the back of the case.';
export const SLOT_NAMES = Object.freeze({PCIEX16: 'the top slot (PCIEX16)', PCIEX8: 'the middle slot (PCIEX8)', PCIEX4: 'the bottom slot (PCIEX4)'});
// The board's slots a card is drawn in, top to bottom: the card's id on the
// page, its drawing's name (orchestratorgb/page/drawings.py), the slot, and the slot covers
// (1–8, top down) a two-slot card's bracket takes there.
const CARD_SLOTS = [
  {id: 'gpu-1', draws: 'card-top', slot: 'PCIEX16', covers: [2, 3]},
  {id: 'gpu-2', draws: 'card-middle', slot: 'PCIEX8', covers: [5, 6]},
  {id: 'gpu-3', draws: 'card-bottom', slot: 'PCIEX4', covers: [7, 8]},
];
// A drawn graphics card's name, by the board's slot it is drawn in.
export const CARD_DRAWS = Object.freeze(Object.fromEntries(CARD_SLOTS.map(({slot, draws}) => [slot, draws])));
// The cards, top to bottom. Which one stands in which slot is this PC's own,
// said in its build (orchestratorgb/pc/build.py, `cards`: for each drawing the name of
// one of GPU_MODELS). A slot for which the build names no card this page has a
// model of has none.
export const GPUS = Object.freeze(CARD_SLOTS.filter(({draws}) => Object.hasOwn(GPU_MODELS, BUILD.cards[draws]))
  .map(({id, draws, slot, covers}) => Object.freeze({id, model: BUILD.cards[draws], slot, covers: Object.freeze(covers)})));
// The covers still fitted beside the cards that stand (`cards`: those of GPUS a
// PC has drawn; all three unless said), for createCaseModel.
export const fittedCovers = (cards = GPUS) => Object.freeze([1, 2, 3, 4, 5, 6, 7, 8].filter(n => !cards.some(card => card.covers.includes(n))));
export const FITTED_COVERS = fittedCovers();

// What a card's tap card says it is.
export function gpuInfo(card) {
  const model = GPU_MODELS[card.model];
  return {model: model.name, kind: model.kind, about: R9700_ABOUT};
}

// Its card's status, from the stream's `gpus` reading (every graphics card
// the PC sees, by ids): whether the PC sees it, and the slot it is in. The two
// ASUS cards carry the same ids, so when only one shows, neither is named.
// `cards` are the cards that stand on this PC's page (all of GPUS unless said).
export function gpuStatus(reading, card, cards = GPUS) {
  if (!Array.isArray(reading?.cards)) return {state: 'unknown', text: 'Checking', where: 'Waiting for the PC\'s report'};
  const model = GPU_MODELS[card.model], drawn = cards.filter(c => c.model === card.model).length;
  const seen = reading.cards.filter(c => c?.vendor === R9700_PCI.vendor && c?.device === R9700_PCI.device && c?.subsystem_vendor === model.maker).length;
  if (seen >= drawn) return {state: 'connected', text: 'Connected', where: `In ${SLOT_NAMES[card.slot]}`};
  if (!seen) return {state: 'missing', text: 'Not detected', where: 'The PC does not see it'};
  return {state: 'unknown', text: `${seen} of ${drawn} seen`, where: `The PC sees ${seen} of the ${drawn} ${model.short} cards and cannot tell which`};
}

// ---- the monitor's socket ---------------------------------------------------------
// The stream's `display` reading (display_link.py) names the card a monitor is
// plugged into by its ids and the socket by its place in the card's own
// order: `port` 1 to `ports`, among the card's sockets of one kind. Which
// drawn opening that is has to be seen on the real card: maker, then kind,
// then port, to the opening's place among the card's drawn openings of that
// kind, counted from the glass side (0 the nearest). Add an entry only for an
// opening a cable has been seen in on a real card.
//
// These were found by moving a monitor's cable through every DisplayPort
// opening of a PowerColor card and two ASUS cards while a log kept what the PC
// saw. From the board's side toward the glass the PC saw ports 3, 2, 1 on each
// ASUS card and 4, 3, 2, 1 on the PowerColor (its 4 is the opening by the
// board), so on every card port n is the nth DisplayPort from the glass.
//
// Not seen: the fourth socket the PC lists on each ASUS card. The PC calls it
// a DisplayPort too. It is taken to be the HDMI opening, which the pass left
// out and nothing has shown, so it has no entry.
export const DISPLAY_PORTS = Object.freeze({
  '1043': Object.freeze({DP: Object.freeze({1: 0, 2: 1, 3: 2})}),
  '148c': Object.freeze({DP: Object.freeze({1: 0, 2: 1, 3: 2, 4: 3})}),
});
// Which of two cards alike a monitor is on: maker, then the reading's `nth`
// (the card's place among the PC's cards with those ids, in the order of the
// board's own slots), to the slot. From the same pass: the PC saw the top
// card as the first of its two ASUS cards.
export const DISPLAY_CARDS = Object.freeze({'1043': Object.freeze({1: 'PCIEX16', 2: 'PCIEX8'})});
const ORDINALS = ['nearest the glass', 'second from the glass', 'third from the glass', 'fourth from the glass'];
const KINDS = {DP: 'DisplayPort', 'HDMI-A': 'HDMI'};
// Where the monitor is plugged in, from that reading and the drawn cards:
// `card` the drawn card (null when the reading names none, or several drawn
// cards carry its ids and it does not say which), `socket` the opening its
// cable is in (null until that port is confirmed) and `where`, the sentence
// for the monitor's card. A monitor asleep keeps its last socket (`connected`
// false).
export function displayPlace(reading, cards, ports = DISPLAY_PORTS, slots = DISPLAY_CARDS) {
  const display = Array.isArray(reading?.displays) ? reading.displays.find(d => d && typeof d === 'object' && d.card && typeof d.card === 'object') : null;
  if (!display) return {card: null, socket: null, where: null};
  const {card: ids, connector, port} = display, kind = KINDS[connector] ?? 'monitor';
  const drawn = cards.filter(card => ids.vendor === R9700_PCI.vendor && ids.device === R9700_PCI.device && ids.subsystem_vendor === GPU_MODELS[card.model].maker);
  if (!drawn.length) return {card: null, socket: null, where: 'In a graphics card that is not drawn'};
  const model = GPU_MODELS[drawn[0].model];
  // Cards alike: the reading says which one, while the PC sees as many of them as are drawn.
  const named = drawn.length > 1 && display.alike === drawn.length && Number.isInteger(display.nth) ? slots[model.maker]?.[display.nth] : null;
  // The PC has more cards alike than stand here (a config that draws one of two): the
  // reading's card is the drawn one only if it is in the drawn one's slot.
  if (Number.isInteger(display.alike) && display.alike > drawn.length) {
    const slot = Number.isInteger(display.nth) ? slots[model.maker]?.[display.nth] : null;
    if (!drawn.some(c => c.slot === slot)) return {card: null, socket: null, where: 'In a graphics card that is not drawn'};
    drawn.splice(0, drawn.length, drawn.find(c => c.slot === slot));
  }
  const card = drawn.length > 1 ? drawn.find(c => c.slot === named) : drawn[0];
  if (!card) return {card: null, socket: null, where: `In one of the ${drawn.length} ${model.short} cards; the PC cannot tell which`};
  const all = card.sockets ?? [], sockets = all.filter(socket => socket.kind === connector), place = ports[model.maker]?.[connector]?.[port];
  const socket = Number.isInteger(place) ? sockets[place] ?? null : null, slot = SLOT_NAMES[card.slot];
  // Its place among all the card's openings: the last by the board it is beside, the others by their count from the glass.
  const at = all.indexOf(socket), which = at === all.length - 1 && at > 0 ? 'nearest the board' : ORDINALS[at] ?? `number ${at + 1} from the glass`;
  if (socket) return {card, socket, where: `In the ${model.short} card in ${slot}: the ${kind} socket ${which}`};
  return {card, socket: null, where: `In the ${model.short} card in ${slot}; which of its ${kind} sockets is not confirmed yet`};
}

// Where a card's frame origin sits in the case.
export function cardOrigin(slot) {
  return [SLOT_PLANE - CARD_FRAME.bracket, BOARD_TOP - PCIE_SLOTS[slot], BOARD_FACE + CARD_FRAME.seat];
}

// `stood`: the cards of GPUS to build, each in its own slot (all three unless said).
export function createCaseGpus(T, stood = GPUS) {
  const root = new T.Group(); root.name = `Radeon AI PRO R9700 ×${stood.length}`;
  const markings = [], cards = [];
  for (const card of stood) {
    const built = GPU_MODELS[card.model].build(T);
    built.root.name = `${card.id} · ${GPU_MODELS[card.model].name}`;
    built.root.position.fromArray(cardOrigin(card.slot));
    built.root.userData = {...built.root.userData, gpu: card.id, slot: card.slot, covers: card.covers};
    root.add(built.root); markings.push(...built.markings);
    // Its sockets for a monitor's cable, in case millimeters: the plug leaves toward the rear.
    const origin = cardOrigin(card.slot), sockets = (built.sockets ?? []).map(({kind, position}, i) => Object.freeze({kind,
      position: Object.freeze(position.map((v, k) => v + origin[k])), outward: Object.freeze([-1, 0, 0]),
      name: `${GPU_MODELS[card.model].short} ${kind} ${i + 1}`}));
    cards.push({...card, root: built.root, rotor: built.rotor ?? null, sockets});
  }
  return {root, cards, markings};
}
