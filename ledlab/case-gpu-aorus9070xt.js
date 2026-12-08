/**
 * Gigabyte's AORUS Radeon RX 9070 XT ELITE 16G (GV-R9070XTAORUS E-16GD), a
 * three-fan card, in the card frame of case-gpus.js: x along the card from
 * the shroud's bracket end, y up from the PCB's mid-plane (the backplate up,
 * the fans' face down), z up from the gold fingers' edge. Millimeters. It
 * comes in one finish, black, and that is the one drawn.
 *
 * Sources. Gigabyte's specification page gives the size, L 339 × W 136 × H 59
 * mm, the outputs (two DisplayPort 2.1a, two HDMI 2.1b) and the power (three
 * 8-pin sockets). Its gallery has 1,775 to 1,862 px renders on a transparent
 * ground, each fitted with a pinhole camera so that the top edge (z 136), the
 * fingers' lower edge (z 0) and the gold pads' 1.000 mm pitch agree:
 * - the fan side, 44345 (5.176 px/mm on the face, 4.909 on the PCB): the
 *   face's outline and its crease at the far end, the three fans' centres
 *   (rings fitted to 0.2 mm), their rims and openings, the 36 slots in the
 *   face's lower half, the striped panel and the prism at the bracket end, the
 *   lit fin at the far end, the PCB's lower edge, tabs, key and fingers;
 * - the backplate, 44347 (5.235 px/mm on the PCB): its outline and window,
 *   the light upper half and its edge, the two silver bands and two double
 *   grooves (one slant, 0.821 mm in x per mm in z), every slot of the upper
 *   field, the field under the lit panel and the grille, the two rows of small
 *   vents, the lit panel, every screw and stud, the eagle and AMD RADEON as
 *   traced outlines;
 * - the top edge, 44342 (5.185 px/mm): the rail over the fins, its corner
 *   pieces, RADEON (traced), the side logo's place, the fins' 1.8 mm pitch,
 *   the three sockets (four pins a row at 4.2 mm) in the PCB's notch;
 * - the bracket, 44343 (7.95 px/mm): its outline and two tongues, the four
 *   outputs in order (DP, DP, HDMI, HDMI from the glass side), their screws,
 *   the four vent windows and their bars.
 * Reviews' photographs fill what the gallery lacks: Vortez's straight-on fan
 * side (4.14 px/mm at the hub) for the hubs, their wordmark and eagle
 * (traced), the blades' outline (seven, the middle fan's mirrored) and the
 * ribs on them; Gigabyte's alternate-spin diagram for which way each fan
 * turns; Pokde's photographs for the lit parts.
 *
 * Estimates: relief depths (the rims' profile, the panel, the grooves), the
 * blades' pitch and depth (only their outline seen from the face is traced, on
 * a polar unwrap of Vortez's photograph: each blade's middle line and the slit
 * of about 7 degrees between blades; the hooked tips are drawn plainer), the
 * fins' and pipes' depth inside the shroud, the PCB's
 * top edge under the backplate, the thermal pad, the end walls' thickness,
 * and the heights the fan side cannot show (the rail's and skirt's plates).
 * The far end has no straight-on picture: its crease is from the fan side,
 * its three holes from the angled renders.
 *
 * The bracket is black and its ports' names light grey, as a photograph of
 * the back of a real one shows them.
 *
 * Its lit parts (the rings round the fans, the side logo, the backplate's
 * logo, the far end's fin) are meshes of their own, dark: this app cannot
 * drive this card's lights today.
 * Pure geometry: no DOM, network or hardware access.
 */
import { mergeGeometries } from './case-model.js';

// ---- the card's size and its layers ------------------------------------------------
// Gigabyte's published size: L 339 × W 136 × H 59 mm. Drawn: 335.2 mm of
// shroud, 337.9 from the bracket's face to its end, 340.5 to the lit fin's tip;
// 136 from the fingers to the top edge; 59 from the fans' rims to the backplate.
export const AORUS_9070XT_DIMENSIONS = Object.freeze({length: 339, height: 136, thickness: 59});
export const AORUS_9070XT_ABOUT = 'Gigabyte\'s AORUS Radeon RX 9070 XT ELITE: 16 GB of graphics memory, cooled by three fans blowing through a long heatsink, with lit rings round the fans and a lit logo on its top edge.';
// The shroud's run along x, its top and lower edges (z).
const LENGTH = 335.2, HEIGHT = 136, FOOT = 12;
// In y: the shroud's face, the fans' rims in front of it, the backplate's outer
// and inner faces, and how far its bent top edge reaches toward the face.
const FACE = -51, FRONT = -54.3, BACK = 4.7, PLATE_IN = 3.2, FLANGE = -2.3;
// The face plate's thickness, the top rail's inner edge (y) and the lower
// skirt's inner edge (y); the rail and skirt plates' thickness.
const SKIN = 2.5, RAIL = -29.9, SKIRT = -32, LIP = 2.5;
// The far end's crease: the end leans in 1.8 mm at z 94.5 (the fan side render).
const CREASE = {z: 94.5, inset: 1.8};
// The fans: centres (x) on one line (z), the rim's outer edge, the lit ring's
// band, the opening, the blades and the hub; the rim's profile as (r, -y).
const FANS = {x: [60.4, 167.3, 274.0], z: 75.2};
const RIM = [[55.5, 51], [55.1, 51.9], [54.4, 52.7], [53.5, 53.3], [52.6, 53.75], [51.6, 54.1], [50.6, 54.3], [49.9, 54.25], [49.55, 54.05]];
const RING = {outer: 49.55, inner: 47.8, front: 54.05, back: 53.0};
const OPENING = 47.5, BLADES = {count: 7, root: 16, tip: 47.2, corner: 43.5, lead: 1.2, trail: -8, ribs: [20.5, 26.2, 31.8, 37.4]};
// The blades seen from the face, in degrees round the hub: the middle of a blade
// drifts ahead with the radius (drift, from r 22 mm) and its width narrows a
// little to the tip; between two blades only a slit of about 7 degrees shows
// the fins (the lit slits in Vortez's photograph, read on its polar unwrap).
const drift = r => 1.033 * (r - 22) + .0208 * (r - 22) ** 2, bladeWidth = r => r <= 30 ? 44 : 44 - .2 * (r - 30);
const HUB = {badge: 15.6, rim: 16.3, face: 1.8, rings: 12};
// Which way each fan turns, as seen from its face: Gigabyte's diagram has the
// outer two counter-clockwise and the middle one clockwise (+1 counter-clockwise).
const SPIN = [1, -1, 1];
// The far end's lit fin: on the face from x 324.4 to its tip 2.6 mm past the
// end, rising 2.5 mm, and down the end face to y −16.4.
const FIN = {x: [324.4, LENGTH + 2.6], z: [94.85, 97.4], t: 2.8, down: -16.4};

// ---- the bracket, the PCB and the fingers ------------------------------------------
// The bracket's outer face and steel; its outline (y, z) with the two tongues.
const BRACKET = -2.7, STEEL = .8;
const PLATE = [[3.5, 105.8], [-35.3, 105.8], [-35.3, -7.3], [-32.5, -9.8], [-32.5, -16], [-31.8, -16.7], [-23.2, -16.7], [-22.5, -16], [-22.5, -9.8],
  [-18.5, -5.6], [-16.9, -5.6], [-12.2, -9.8], [-12.2, -16], [-11.5, -16.7], [-2.7, -16.7], [-2, -16], [-2, -9.8], [2.3, -6], [2.3, 1.5], [3.5, 2.2]];
// Its four outputs, nearest the glass first: two DisplayPorts and two HDMI ports,
// each the cut-out [y0, y1, z0, z1]; the screw above each.
const PORTS = [
  {kind: 'dp', y: [-7, -.3], z: [77.8, 95.8], screw: [-9.9, 86.8]},
  {kind: 'dp', y: [-7, -.3], z: [54.7, 72.7], screw: [-9.9, 63.7]},
  {kind: 'hdmi', y: [-7.3, -.5], z: [32.6, 49.1], screw: [-11.2, 40.8]},
  {kind: 'hdmi', y: [-7.3, -.5], z: [9.5, 26], screw: [-11.2, 17.7]},
];
// The same ports as sockets for a cable: the middle of each opening on the
// bracket's outer face, from the one nearest the glass to the one nearest the board.
export const DISPLAY_SOCKETS = Object.freeze(PORTS.map(p => Object.freeze({kind: p.kind === 'dp' ? 'DP' : 'HDMI-A',
  position: Object.freeze([BRACKET, (p.y[0] + p.y[1]) / 2, (p.z[0] + p.z[1]) / 2])})));
// Four vent windows [z0, z1] above the ports, all y −33.2 to −14.7, each cut by
// three bars along z − y = const, at these distances from its upper corner.
const VENTS = {z: [[72.2, 90.8], [49.6, 68], [26.7, 45.2], [9.5, 22.4]], y: [-33.2, -14.7], bars: [5.2, 18.6, 32], bar: 1.6};
// The PCB: half its thickness, its run, its top edge; the fingers' run and key.
const PCB = .8, PCB_END = 220, PCB_TOP = 132.5, NOTCH_PCB = {x: [144, 215.5], z: 107}, FINGERS = [44.3, 128.7], KEY = 56.55;
// In the card's frame, for whatever places it: the bracket's outer face and
// the gold fingers' run from the shroud's bracket end.
// Its bracket takes two slot covers; the fans reach 54.3 mm below the PCB, so
// the card blocks a third slot.
export const AORUS_9070XT_FRAME = Object.freeze({bracket: BRACKET, fingers: Object.freeze([...FINGERS]), top: BACK, bottom: FRONT, covers: 2, slots: 3});
// The 8-pin sockets: centres (x) at 4.2 mm pins, on the PCB's face side.
const SOCKETS = {x: [166.2, 184.5, 202.7], w: 17.7, y: [-11.6, -.8], z: [97, 116.6], pitch: 4.2, rows: [-4.6, -9]};

// ---- the backplate ------------------------------------------------------------------------
// Its run in z and the window over the PCB; the notch in its bent top edge for
// the sockets; the boundary B of its light upper half, z = 12.6 + 0.3712 (x − 59.6).
const PLATE_FOOT = 12.4, WINDOW = [[122.1, HEIGHT], [122.1, 123.3], [163.3, 104.1], [207.6, 104.1], [213.4, 106], [213.4, HEIGHT]], NOTCH = [121.9, 212.7];
const boundary = x => 12.6 + .3712 * (x - 59.6);
// The two painted silver bands and the two double grooves, each a line
// x = x0 − 0.821 (z − z0) at the lower edge's z0 12.57, and its width along x.
const Z0 = 12.57, SLANT = .821, BANDS = [[133.5, 12.42], [180.1, 6.11]], GROOVES = [[213.4, 2.1], [236.3, 1.7]];
// Its openings: the upper slot field (ten slots, by their left edge at z 42.3
// and width along x), ending 3.5 mm above B, at z 28.1 and x 317.9; the lower
// field under the lit panel (nine slots by their centre at z 130.7); the grille
// to its right; the two rows of small vents along the top edge.
const UPPER = {at: 42.1, left: [254.8, 260, 265.1, 270.3, 275.6, 280.8, 288.8, 297.8, 310.8, 323.8], w: [2.96, 2.96, 2.96, 2.96, 2.96, 4.2, 4.2, 6.9, 6.9, 6.9],
  top: 28.1, right: 317.9, above: 3.5};
const LOWER = {at: 130.7, centre: [229.9, 242.7, 256, 269.7, 283.9, 294.3, 301, 307, 311.9], w: [8.6, 8.6, 8.8, 9.2, 8.2, 5.9, 3.4, 3.8, 3.6], left: 225.4, right: 317.9, below: 2.3};
const GRILLE = [[100.3, 104.6], [105.7, 110.1], [110.5, 114.9], [116, 119.8]], GRILLE_X = [297.2, 317.9];
const VENT_ROWS = [{z: [121.7, 126.1], x0: 9.7, n: 12}, {z: [126.7, 131], x0: 5.3, n: 12}], VENT_PITCH = 8.06, VENT_W = 3.8, VENT_LEAN = 2;
// The lit panel (a clear plate) and the GPU's four spring screws, the plate's other
// screws [x, z, kind], the knurled studs.
const PANEL = [[227.2, 74.7], [290.6, 97.8], [290.2, 110.4], [219.6, 84.1]];
const SCREWS = [[63.4, 20.4, 'gpu'], [117.4, 20.4, 'gpu'], [63.4, 75.1, 'gpu'], [117.7, 75.1, 'gpu'], [91.1, 16, 'stud'], [91.1, 115.3, 'stud'], [214.8, 16, 'stud'],
  [214.8, 82.5, 'stud'], [27.9, 16.4, 'small'], [1.9, 26.5, 'small'], [1.9, 61.7, 'small'], [1.9, 92.6, 'small'], [23.1, 95.2, 'small'], [152.7, 29.8, 'small'],
  [145.8, 106.7, 'silver'], [323.8, 25.2, 'small'], [325.5, 118.9, 'small']];

// ---- traced outlines -------------------------------------------------------------------------
const FACE_SLOTS = [[[21.83,22.01],[26.47,22.01],[29.37,24.33],[26.28,24.14]],[[30.91,21.43],[35.94,21.43],[39.22,25.1],[34.39,24.91]],[[28.98,25.49],[34.0,25.68],[35.55,27.81],[30.53,27.62]],[[17.77,19.11],[26.66,22.21],[28.4,24.14],[19.32,20.66]],[[28.21,17.96],[34.2,18.92],[35.94,21.05],[28.98,19.69]],[[14.49,16.99],[22.8,19.11],[24.34,20.85],[15.46,18.15]],[[80.76,14.09],[91.58,14.09],[86.94,19.89],[77.47,19.89]],[[64.91,14.09],[70.9,14.09],[69.36,19.5],[64.14,18.92]],[[11.59,15.25],[19.51,16.6],[20.48,17.96],[13.72,16.6]],[[51.78,14.09],[58.35,14.09],[58.35,18.73],[52.36,18.53]],[[37.87,14.09],[44.82,14.09],[45.98,17.96],[39.61,17.38]],[[23.57,14.09],[30.72,14.09],[32.26,16.8],[25.31,16.02]],[[9.27,13.9],[16.42,14.09],[17.0,15.44],[10.63,14.86]],[[108.77,46.36],[120.56,43.07],[114.18,56.4],[113.41,56.21]],[[109.35,41.91],[116.69,39.98],[122.87,40.37],[115.73,43.07]],[[103.55,38.82],[109.35,39.21],[109.35,39.79],[105.1,40.95]],[[117.27,33.22],[127.7,33.99],[118.62,36.89],[109.74,36.31]],[[99.5,32.06],[108.38,33.02],[102.2,35.73],[97.95,33.02]],[[138.33,25.49],[140.07,25.88],[133.69,29.93],[127.51,29.74]],[[112.44,25.1],[125.19,25.3],[116.69,29.35],[105.87,28.97]],[[91.38,24.72],[101.62,25.3],[96.6,28.58],[89.26,26.46]],[[104.33,14.09],[117.85,14.09],[109.54,19.89],[97.76,19.89]],[[133.69,14.09],[149.54,14.09],[138.33,19.89],[123.65,19.89]],[[169.44,14.48],[189.34,14.86],[175.04,19.31],[155.91,19.31]],[[218.32,49.64],[223.72,50.03],[222.57,51.57],[218.32,51.77]],[[221.79,39.01],[229.71,39.4],[222.76,42.11],[211.75,40.17]],[[234.16,29.74],[239.57,30.51],[234.54,33.6],[216.77,32.45]],[[203.83,26.65],[222.57,26.84],[202.67,30.9],[198.42,28.19]],[[214.45,14.09],[239.18,14.09],[216.0,19.69],[197.64,18.92]],[[266.42,14.09],[294.63,14.09],[263.33,19.89],[238.41,19.5]],[[298.3,19.5],[332.88,14.48],[332.69,19.89],[298.3,19.89]],[[318.01,39.01],[327.86,45.0],[322.26,45.78],[317.81,39.59]],[[314.72,35.92],[332.5,34.76],[332.3,37.28],[315.49,36.89]],[[306.99,28.77],[332.5,28.97],[332.11,30.9],[311.63,33.02]],[[323.8,48.09],[332.11,48.09],[329.79,58.91],[328.05,58.53]],[[328.44,59.69],[331.72,60.07],[331.92,61.43],[329.02,61.62]]];
const BACK_AMD_RADEON = [[[[27.89,53.14],[28.65,53.71],[28.84,56.19],[28.08,57.33],[27.51,57.33],[27.51,57.9],[28.27,58.67],[29.04,60.19],[27.32,60.19],[26.55,58.67],[26.17,58.48],[26.17,57.9],[25.41,57.33],[23.11,57.33],[23.3,60.0],[21.59,60.19],[21.59,56.0],[27.32,56.0],[27.32,54.67],[21.78,54.67],[21.59,53.71],[21.97,53.14]]],[[[28.65,38.1],[29.04,38.48],[29.42,40.0],[29.8,40.19],[30.18,41.71],[30.95,42.86],[30.95,43.43],[31.9,44.95],[31.9,45.52],[33.24,48.19],[30.37,48.19],[29.61,46.1],[25.21,46.1],[24.45,48.19],[21.78,48.19],[22.92,44.76],[23.5,44.0],[25.02,39.62],[25.41,39.24],[25.41,38.67],[25.98,38.1]],[[25.98,44.38],[28.84,44.38],[28.46,43.05],[28.08,42.86],[27.89,41.71],[27.51,41.33],[27.51,40.76],[27.13,40.76]]],[[[34.57,53.33],[37.44,60.19],[35.72,60.19],[35.34,58.86],[32.09,58.86],[31.52,60.19],[29.99,60.19],[30.56,58.29],[30.95,58.1],[32.09,54.86],[32.66,54.1],[32.66,53.52],[33.24,53.14]],[[32.66,57.33],[34.57,57.33],[33.62,55.24]]],[[[36.68,38.1],[37.06,38.86],[37.82,39.43],[37.82,39.81],[39.16,40.95],[39.16,41.33],[39.92,41.71],[40.5,41.14],[40.5,40.76],[41.45,40.0],[41.45,39.62],[42.79,38.48],[42.79,38.1],[45.27,38.1],[45.27,48.0],[42.6,48.19],[42.79,42.1],[42.41,42.1],[41.83,42.67],[41.83,43.05],[40.88,43.81],[40.88,44.19],[39.92,45.14],[39.54,45.14],[38.78,44.38],[38.78,44.0],[37.82,43.24],[37.82,42.86],[36.87,42.1],[36.87,48.19],[34.38,48.19],[34.19,38.48],[34.57,38.1]]],[[[44.89,53.14],[45.65,53.71],[45.85,59.43],[45.08,60.19],[38.78,60.19],[38.78,56.0],[40.31,56.0],[40.11,58.67],[40.5,58.86],[44.13,58.86],[44.51,58.1],[44.32,54.67],[38.78,54.67],[38.97,53.14]]],[[[53.68,38.29],[55.21,39.05],[56.35,40.19],[57.12,42.1],[57.12,44.38],[56.73,45.52],[56.35,45.71],[55.78,46.86],[54.82,47.24],[54.63,47.62],[52.72,48.19],[46.99,48.19],[47.18,38.1]],[[49.67,46.29],[52.15,46.29],[53.3,45.9],[54.44,44.19],[54.44,42.1],[53.87,40.95],[52.91,40.19],[52.15,40.0],[49.67,40.0]]],[[[54.82,53.14],[54.82,54.67],[47.76,54.67],[47.56,53.33],[47.95,53.14]]],[[[54.82,56.0],[54.63,57.52],[49.28,57.33],[49.09,58.67],[54.82,58.86],[54.82,60.19],[47.76,60.19],[47.56,57.9],[47.95,56.0]]],[[[62.85,53.14],[63.61,53.71],[63.8,59.24],[63.23,60.0],[58.45,60.38],[57.5,60.19],[56.73,59.62],[56.54,54.29],[57.12,53.33],[57.69,53.14]],[[58.26,58.86],[62.27,58.67],[62.27,54.67],[58.07,54.67]]],[[[62.08,45.52],[66.48,45.52],[66.48,46.1],[66.09,46.1],[65.52,47.05],[65.14,47.05],[64.37,47.81],[64.37,48.19],[63.99,48.19],[63.61,48.95],[58.83,48.95],[58.83,44.19],[62.08,41.14]]],[[[70.49,37.33],[70.49,48.76],[70.11,48.76],[69.72,48.0],[69.15,47.43],[68.77,47.43],[68.77,47.05],[68.19,46.86],[68.0,46.29],[67.24,45.71],[67.24,40.57],[62.08,40.57],[61.7,40.0],[61.32,40.0],[61.13,39.43],[60.74,39.43],[60.74,39.05],[59.79,38.1],[59.03,37.71],[59.22,37.14]]],[[[67.05,53.14],[71.25,57.9],[71.25,53.14],[72.78,53.14],[72.78,60.0],[72.4,60.38],[71.06,60.19],[70.68,59.43],[69.53,58.48],[69.53,58.1],[68.39,57.14],[68.39,56.76],[68.0,56.76],[68.0,56.38],[67.24,55.62],[67.05,60.19],[65.52,60.19],[65.71,53.14]]]];
const TOP_RADEON = [[[[19.67,-35.07],[19.48,-35.07],[19.48,-36.81],[26.04,-36.81],[26.04,-38.54],[19.48,-38.54],[19.48,-43.56],[21.02,-43.56],[21.02,-40.09],[24.11,-40.09],[26.04,-43.56],[27.97,-43.56],[26.81,-41.25],[26.04,-40.47],[26.04,-40.09],[26.81,-40.09],[27.58,-39.32],[27.58,-38.74],[27.77,-38.74],[27.58,-35.84],[26.42,-35.07]]],[[[32.98,-35.07],[32.59,-35.26],[32.02,-36.42],[32.02,-37.0],[31.44,-37.77],[31.44,-38.35],[31.05,-38.74],[31.05,-39.32],[30.28,-40.47],[30.28,-41.05],[29.7,-41.83],[29.7,-42.4],[29.12,-43.56],[30.86,-43.56],[31.63,-41.83],[35.49,-41.83],[36.07,-42.98],[36.07,-43.56],[37.99,-43.56],[34.52,-35.26]],[[33.37,-37.58],[33.75,-37.58],[33.94,-37.96],[33.94,-38.54],[34.72,-39.89],[34.52,-40.28],[34.14,-40.09],[32.4,-40.28],[32.4,-39.7],[32.98,-38.93]]],[[[39.73,-35.07],[39.54,-35.07],[39.54,-36.81],[46.29,-36.81],[46.29,-41.83],[41.27,-41.83],[41.27,-38.54],[39.54,-38.54],[39.54,-43.56],[46.67,-43.56],[47.44,-43.18],[47.83,-42.6],[47.83,-36.03],[47.64,-35.65],[46.67,-35.07]]],[[[50.34,-35.07],[50.14,-35.07],[50.14,-36.81],[58.44,-36.81],[58.44,-35.07]]],[[[50.34,-38.54],[50.14,-38.54],[50.14,-43.56],[58.44,-43.56],[58.44,-41.83],[51.88,-41.83],[51.88,-40.09],[58.44,-40.09],[58.44,-38.54]]],[[[62.1,-35.07],[61.52,-35.26],[60.75,-36.03],[60.75,-42.6],[61.91,-43.56],[67.89,-43.56],[68.27,-43.37],[69.05,-42.4],[69.05,-36.03],[67.89,-35.07]],[[62.49,-36.81],[67.31,-36.81],[67.31,-41.83],[62.49,-41.83],[62.3,-41.63],[62.3,-39.51],[62.49,-39.51],[62.3,-39.12],[62.49,-37.19],[62.3,-37.0]]],[[[71.55,-35.07],[71.36,-35.07],[71.36,-42.98],[71.17,-43.37],[72.9,-43.56],[72.9,-37.77],[73.1,-37.77],[77.92,-43.56],[79.65,-43.56],[79.65,-35.07],[77.92,-35.07],[77.92,-40.86],[76.76,-39.7],[76.76,-39.32],[75.6,-38.35],[75.6,-37.96],[74.45,-37.0],[74.45,-36.61],[73.48,-35.84],[73.1,-35.07]]]];
const AORUS_WORD = [[[[-7.47,1.84],[-11.68,-1.58],[-10.69,-1.51],[-9.77,-0.45],[-8.85,-0.14],[-7.55,-0.22],[-7.4,-0.68],[-8.09,-1.67],[-6.87,-1.52],[-6.87,-0.76],[-6.41,-0.61],[-6.56,-0.15],[-5.56,1.45],[-5.94,1.83]],[[-7.55,1.3],[-6.86,1.53],[-7.17,0.16],[-8.62,-0.07],[-8.77,0.39]]],[[[-4.8,1.45],[-6.26,-1.07],[-6.03,-1.76],[-3.97,-1.84],[-2.59,-1.39],[-1.59,0.98],[-1.82,1.67],[-3.65,1.83]],[[-4.03,1.44],[-2.43,1.21],[-3.43,-0.39],[-3.58,-1.46],[-4.81,-1.61],[-5.26,-1.0]]],[[[-0.82,1.74],[-0.67,1.28],[1.54,1.5],[1.69,1.04],[1.08,-0.18],[0.62,-0.33],[-0.45,-0.17],[-0.29,0.9],[-1.29,0.82],[-1.13,0.37],[-2.21,-1.77],[-1.22,-1.7],[-0.83,-0.55],[-0.37,-0.4],[0.08,-1.78],[1.91,-1.94],[1.53,-1.55],[1.07,-1.7],[0.7,-0.56],[2.07,-0.1],[2.54,1.58]]],[[[3.3,1.57],[2.37,-1.78],[4.74,-2.02],[5.66,-1.72],[6.89,1.48],[5.36,1.49],[5.74,0.34],[4.82,-1.49],[3.37,-1.71],[3.6,-0.11],[4.44,1.19],[4.29,1.65]]],[[[7.88,1.56],[6.81,0.19],[7.04,-0.5],[8.79,-0.43],[9.17,-0.81],[8.71,-1.73],[6.88,-1.57],[6.27,-2.03],[8.33,-2.11],[9.71,-1.66],[10.17,-0.74],[10.02,-0.28],[7.65,-0.05],[8.26,1.17],[10.33,1.09],[10.94,1.55]]]];
const HUB_EAGLE = [[[[6.16,11.47],[3.74,10.02],[3.02,8.09],[1.33,7.85],[1.57,8.57],[3.26,9.54],[1.57,9.54],[1.09,8.82],[0.6,8.82],[0.12,8.09],[-0.36,8.09],[-0.85,7.37],[-1.33,7.37],[-1.81,6.64],[-2.29,6.64],[-5.92,3.5],[-8.57,1.81],[-7.37,1.33],[-9.06,0.12],[-5.92,0.12],[-7.37,-1.09],[-5.68,-1.09],[-5.19,-1.57],[-4.23,-4.95],[-4.23,-6.4],[-2.54,-3.99],[-1.33,-1.33],[-0.85,-1.09],[0.36,1.57],[0.85,1.81],[1.09,2.78],[1.57,3.02],[5.43,10.27],[6.16,10.27],[6.4,9.78]]],[[[5.92,1.33],[4.23,0.6],[5.68,0.36],[5.68,-0.12],[4.95,-0.36],[1.33,-3.99],[0.12,-3.74],[0.12,0.12],[-3.02,-5.19],[-3.02,-6.64],[-1.33,-7.61],[1.33,-8.09],[7.37,0.12],[6.88,1.09]]]];
const BACK_EAGLE = [[[[224.07,29.71],[217.0,36.19],[190.07,46.86],[191.79,47.24],[193.89,47.81],[194.08,48.38],[186.82,50.86],[192.55,51.24],[197.13,52.95],[197.33,53.52],[196.18,53.71],[191.6,55.81],[194.65,56.19],[197.33,57.33],[197.9,57.9],[198.09,59.24],[196.37,60.95],[195.61,62.29],[196.94,63.43],[197.33,62.29],[202.48,56.38],[203.25,55.43],[205.73,52.0],[206.69,50.86],[209.36,48.0],[210.89,45.71],[212.61,43.62],[217.96,37.52],[219.48,35.24],[223.88,30.29]]],[[[238.97,30.1],[231.9,32.95],[231.9,33.33],[228.27,37.33],[227.32,37.33],[223.69,36.19],[230.37,33.33],[231.52,33.14],[231.71,32.76],[227.51,31.81],[221.01,34.48],[219.48,36.76],[218.34,37.71],[215.09,42.1],[213.94,43.05],[213.94,43.43],[212.23,45.14],[212.23,45.52],[210.51,47.24],[207.07,51.81],[206.11,52.57],[204.58,54.86],[203.44,55.81],[202.87,56.95],[200.76,59.05],[199.62,60.95],[207.45,63.81],[207.26,63.43],[236.68,34.29],[237.06,34.29],[237.82,33.33],[238.59,33.14],[239.16,33.9],[239.16,36.57],[240.88,32.38],[240.88,31.05],[240.31,30.29]]],[[[215.85,56.57],[208.21,64.19],[212.99,65.9],[212.8,65.33]]],[[[232.09,58.67],[225.79,60.0],[230.18,61.71],[230.18,62.1],[218.72,67.81],[218.72,68.19],[225.79,70.67],[226.55,69.71],[226.93,69.71],[235.53,62.67],[233.24,59.05],[232.86,58.67]]]];

// ---- small kit -------------------------------------------------------------------------------
const X = [1, 0, 0], Y = [0, 1, 0], Z = [0, 0, 1], neg = v => v.map(n => -n);
// Planes for flat and extruded shapes: which way they face, how a point's two
// in-plane coordinates map to the shape's, and its third coordinate's sign.
const PLANES = {
  front: {U: X, V: Z, map: ([x, z]) => [x, z], sign: -1},          // x–z, facing −y
  back: {U: X, V: neg(Z), map: ([x, z]) => [x, -z], sign: 1},     // x–z, facing +y
  top: {U: X, V: Y, map: ([x, y]) => [x, y], sign: 1},             // x–y, facing +z
  bottom: {U: X, V: neg(Y), map: ([x, y]) => [x, -y], sign: -1},  // x–y, facing −z
  end: {U: Y, V: Z, map: ([y, z]) => [y, z], sign: 1},             // y–z, facing +x
  rear: {U: neg(Y), V: Z, map: ([y, z]) => [-y, z], sign: -1},     // y–z, facing −x
};
const arcPoints = (cx, cy, r, a0, a1, n) => Array.from({length: n + 1}, (_, i) => {const a = a0 + (a1 - a0) * i / n; return [cx + r * Math.cos(a), cy + r * Math.sin(a)];});
const circlePoints = (cx, cy, r, n = 24) => arcPoints(cx, cy, r, 0, Math.PI * 2, n).slice(0, -1);
function roundRect(x0, x1, y0, y1, r, n = 3) {
  r = Math.min(r, (x1 - x0) / 2, (y1 - y0) / 2);
  if (r <= 0) return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]];
  return [...arcPoints(x1 - r, y0 + r, r, -Math.PI / 2, 0, n), ...arcPoints(x1 - r, y1 - r, r, 0, Math.PI / 2, n),
    ...arcPoints(x0 + r, y1 - r, r, Math.PI / 2, Math.PI, n), ...arcPoints(x0 + r, y0 + r, r, Math.PI, Math.PI * 1.5, n)];
}
// A convex polygon clipped to the half-plane a·p ≤ c (Sutherland–Hodgman, one edge).
function clip(poly, [ax, ay], c) {
  const out = [], f = p => ax * p[0] + ay * p[1] - c;
  poly.forEach((p, i) => {
    const q = poly[(i + 1) % poly.length], fp = f(p), fq = f(q);
    if (fp <= 0) out.push(p);
    if ((fp < 0 && fq > 0) || (fp > 0 && fq < 0)) {const t = fp / (fp - fq); out.push([p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t]);}
  });
  return out;
}
// A slanted band between x = left + s·(z0 − z) and x = left + w + s·(z0 − z), clipped
// to the half-planes given as [a, c] (a·p ≤ c); its corners in (x, z).
function band(left, w, z0, cuts) {
  const far = 400, poly = [[left + SLANT * (z0 + far), -far], [left + w + SLANT * (z0 + far), -far], [left + w + SLANT * (z0 - far), far], [left + SLANT * (z0 - far), far]];
  return cuts.reduce((p, [a, c]) => p.length ? clip(p, a, c) : p, poly);
}
const area = poly => poly.reduce((s, p, i) => {const q = poly[(i + 1) % poly.length]; return s + p[0] * q[1] - q[0] * p[1];}, 0) / 2;
const ccw = poly => area(poly) < 0 ? [...poly].reverse() : poly;

export function createAorus9070XT(T) {
  const root = new T.Group(); root.name = 'AORUS Radeon RX 9070 XT ELITE 16G';
  root.userData = {units: 'mm', accuracy: 'Traced from Gigabyte\'s renders and reviews\' photographs; relief depths and hidden parts are estimates'};
  const material = (name, options) => {const m = new T.MeshStandardMaterial(options); m.name = name; return m;};
  const shroud = material('Shroud', {color: 0xffffff, vertexColors: true, roughness: .55, metalness: .35});
  const backplate = material('Backplate', {color: 0xffffff, vertexColors: true, roughness: .5, metalness: .5});
  const metal = material('Metal', {color: 0xffffff, vertexColors: true, roughness: .32, metalness: .85});
  const pcb = material('PCB and openings', {color: 0xffffff, vertexColors: true, roughness: .7, metalness: .05, envMapIntensity: .3});
  const lin = hex => new T.Color(hex).toArray();
  // Colours (linear): the shroud's matte black and its parts, the backplate's
  // tones as Gigabyte renders them, the metals, the PCB.
  const C = {
    face: lin(0x232528), rim: lin(0x141517), rimGroove: lin(0x08090a), rail: lin(0x2b2d31), slot: lin(0x060708), panel: lin(0x55595f), chevron: lin(0x3b3e43),
    prism: lin(0xc9ccd2), print: lin(0xdfe2e5), void: lin(0x020203),
    plate: lin(0x1d1f22), silver: lin(0x9a9fa6), grey: lin(0x4b4f55), stripe: lin(0xb5b9bf), groove: lin(0x0e0f11), eagle: lin(0x1d1f22), clear: lin(0x8d939b),
    steel: lin(0xb3b9bf), bracket: lin(0x1c1e21), fin: lin(0xa3a8ae), finFace: lin(0x1f2124), pipe: lin(0x55595e), gold: lin(0xc89b3c), screw: lin(0x16171a), stud: lin(0xbfc3c7),
    board: lin(0x111316), socket: lin(0x141516), pin: lin(0x020203),
  };
  const batches = new Map(), put = (m, geometry, color) => {if (!batches.has(m)) batches.set(m, []); batches.get(m).push({geometry, color});};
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
  const slab = (m, plane, outer, holes, c0, c1, color, bevel = 0) => {
    const p = PLANES[plane], [w0, w1] = [c0 * p.sign, c1 * p.sign].sort((a, b) => a - b);
    const g = new T.ExtrudeGeometry(shapeOf(p, outer, holes), {depth: w1 - w0 - 2 * bevel, bevelEnabled: bevel > 0, bevelThickness: bevel, bevelSize: bevel, bevelOffset: -bevel, bevelSegments: 2, curveSegments: 4});
    put(m, place(g, p, w0 + bevel), color);
  };
  const flat = (m, plane, outer, holes, c, color) => {const p = PLANES[plane]; put(m, place(new T.ShapeGeometry(shapeOf(p, outer, holes)), p, c * p.sign), color);};
  const box = (m, [x0, x1], [y0, y1], [z0, z1], color) => {
    const g = new T.BoxGeometry(x1 - x0, y1 - y0, z1 - z0); g.translate((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2); put(m, g, color);
  };
  // A cylinder along x, y or z (r0 at the low end, r1 at the high end).
  const cylinder = (m, axis, [cx, cy, cz], r0, r1, length, n, color, open = false) => {
    const g = new T.CylinderGeometry(r1, r0, length, n, 1, open);
    if (axis === 'x') g.rotateZ(-Math.PI / 2); else if (axis === 'z') g.rotateX(Math.PI / 2);
    g.translate(cx, cy, cz); put(m, g, color);
  };
  // A surface of revolution about the axis through (x, z) along y, from points
  // (r, −y): the lathe's axis turned to point out of the face.
  const lathe = (m, points, x, z, n, color) => {
    const g = new T.LatheGeometry(points.map(([r, h]) => new T.Vector2(r, h)), n);
    g.rotateX(Math.PI); g.translate(x, 0, z); put(m, g, color);
  };
  // Triangles from corner triples, flat-shaded.
  const triangles = (m, tris, color) => {
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(tris.flat(2), 3));
    g.computeVertexNormals(); put(m, g, color);
  };
  // Traced glyphs flat on a plane, each [outer, ...holes].
  const glyphs = (m, plane, data, c, color) => {for (const [outer, ...holes] of data) flat(m, plane, outer, holes, c, color);};
  const lights = [];
  // A lit part: its own mesh, dark until the app drives it (it cannot today).
  const lit = (name, what, geometry, color) => {
    const m = material(name, {color, emissive: 0x000000, emissiveIntensity: 0, roughness: .35, metalness: 0});
    const mesh = new T.Mesh(geometry, m); mesh.name = `AORUS 9070 XT · ${name}`;
    root.add(mesh); lights.push({name, what, mesh, material: m});
    return mesh;
  };

  // ---- the shroud's face, its fans' rims and what is printed on it -----------------------
  {
    // The face plate: its outline with the far end's crease, the fans' openings.
    const outline = [[1.2, FOOT], [LENGTH - 1.2, FOOT], [LENGTH, FOOT + 1.2], [LENGTH - CREASE.inset, CREASE.z], [LENGTH, HEIGHT - 1.2], [LENGTH - 1.2, HEIGHT],
      [1.2, HEIGHT], [0, HEIGHT - 1.2], [0, FOOT + 1.2]];
    const holes = FANS.x.map(x => circlePoints(x, FANS.z, OPENING, 72).reverse());
    slab(shroud, 'front', outline, holes, FACE, FACE + SKIN, C.face, .7);
    // The rims: raised rings with a groove, overlapping where the fans meet.
    for (const x of FANS.x) {
      lathe(shroud, RIM, x, FANS.z, 96, C.rim);
      // The rim's two grooves as dark bands, and the wall down into the opening.
      for (const [r0, r1, h] of [[51.1, 51.8, 54.05], [53.3, 53.7, 53.45]]) {
        const g = new T.RingGeometry(r0, r1, 96); g.rotateX(Math.PI / 2); g.translate(x, -h - .03, FANS.z); put(shroud, g, C.rimGroove);
      }
      lathe(shroud, [[RING.inner, RING.back], [OPENING, 52.4], [OPENING, FACE * -1 - SKIN]], x, FANS.z, 96, C.rim);
    }
    // The slots in the face's lower half (dark, the fins behind them).
    for (const s of FACE_SLOTS) flat(pcb, 'front', s, [], FACE - .03, C.slot);
    // The prism in the top corner by the bracket.
    flat(shroud, 'front', [[2.55, 132.1], [3.05, 132.1], [17.8, 109.8], [16.35, 107.8], [2.55, 128.1]], [], FACE - .3, C.prism);
    // The striped panel between the bracket end and the first fan's rim, its lines
    // parallel to its lower edge and stopping at the rim.
    const [a0, a1] = [Math.atan2(107.4 - FANS.z, 16 - FANS.x[0]), Math.atan2(29.9 - FANS.z, 28.8 - FANS.x[0]) + Math.PI * 2];
    flat(shroud, 'front', [[2.6, 127.6], [16, 107.4], ...arcPoints(FANS.x[0], FANS.z, 55.4, a0, a1, 16), [2.6, 14.8]], [], FACE - .04, C.chevron);
    {
      const [dx, dz] = [26.1 / 30.15, 15.1 / 30.15], R0 = 55.6;
      for (let z = 17.6; z < 60; z += 2.8) {
        // From the left edge along (dx, dz) to where the line meets the rim's circle.
        const px = 2.6 - FANS.x[0], pz = z - FANS.z, b = px * dx + pz * dz, c = px * px + pz * pz - R0 * R0, disc = b * b - c;
        const t = disc > 0 ? -b - Math.sqrt(disc) : 0;
        if (t > 1) flat(shroud, 'front', [[2.6, z - .18], [2.6 + dx * t, z + dz * t - .18], [2.6 + dx * t, z + dz * t + .18], [2.6, z + .18]], [], FACE - .06, C.panel);
      }
    }
  }

  // ---- the top rail, the lower skirt, the ends ------------------------------------------------
  {
    // The top rail over the fins, and the skirt along the lower edge.
    slab(shroud, 'top', roundRect(0, LENGTH, FACE + .8, RAIL, .8), [], HEIGHT - LIP, HEIGHT, C.rail, .4);
    slab(shroud, 'bottom', roundRect(0, LENGTH, FACE + .8, SKIRT, .8), [], FOOT + LIP, FOOT, C.rail, .4);
    // The corner pieces over the fins at both ends, as the top-edge render shows
    // them: at the bracket end to x 19 by the rail and 11.4 by the backplate, at
    // the far end from x 318.6 by the rail to 328.7 by the backplate.
    slab(shroud, 'top', [[0, RAIL], [19, RAIL], [11.4, FLANGE], [0, FLANGE]], [], HEIGHT - LIP, HEIGHT, C.rail);
    // The rail's lighter panel at the far end, behind the side logo.
    flat(shroud, 'top', [[210, RAIL - .4], [LENGTH - .8, RAIL - .4], [LENGTH - .8, FACE + 1.2], [243, FACE + 1.2]], [], HEIGHT + .01, C.panel);
    slab(shroud, 'top', [[318.6, RAIL], [LENGTH, RAIL], [LENGTH, BACK], [328.7, BACK]], [], HEIGHT - LIP, HEIGHT, C.rail);
    slab(shroud, 'bottom', [[0, SKIRT], [2.5, SKIRT], [2.5, -1], [0, -1]], [], FOOT + LIP, FOOT, C.rail);
    slab(shroud, 'bottom', [[321, SKIRT], [LENGTH, SKIRT], [LENGTH, PLATE_IN], [321, PLATE_IN]], [], FOOT + LIP, FOOT, C.rail);
    // RADEON on the rail.
    glyphs(shroud, 'top', TOP_RADEON, HEIGHT + .02, C.print);
    // The bracket end's wall: open below the fins' run along the lower edge.
    slab(shroud, 'end', [[FACE + .5, FOOT], [SKIRT, FOOT], [SKIRT, 17.8], [-8.5, 17.8], [-8.5, 98], [PLATE_IN, 98], [PLATE_IN, HEIGHT - .5], [FACE + .5, HEIGHT - .5]], [], 0, 2, C.face);
    // The far end's wall, leaning in at the crease, and its three threaded holes.
    const end = (y0, y1) => {
      const at = z => LENGTH - CREASE.inset * (z <= CREASE.z ? (z - FOOT) / (CREASE.z - FOOT) : (HEIGHT - z) / (HEIGHT - CREASE.z));
      const tris = [], zs = [FOOT, CREASE.z, HEIGHT], q = (a, b, c, d) => tris.push([a, b, c], [a, c, d]);
      for (let i = 0; i < 2; i++) {
        const [za, zb] = [zs[i], zs[i + 1]];
        q([at(za), y0, za], [at(za), y1, za], [at(zb), y1, zb], [at(zb), y0, zb]);
        q([at(za) - 2.5, y0, za], [at(zb) - 2.5, y0, zb], [at(zb) - 2.5, y1, zb], [at(za) - 2.5, y1, za]);
      }
      return tris;
    };
    triangles(shroud, end(FACE + .5, PLATE_IN), C.face);
    for (const z of [78.1, 49.4, 20.8]) {
      const x = LENGTH - CREASE.inset * (z - FOOT) / (CREASE.z - FOOT);
      cylinder(metal, 'x', [x + .05, -5.5, z], 2.2, 2.2, .3, 16, C.stud);
      cylinder(pcb, 'x', [x + .15, -5.5, z], 1.4, 1.4, .3, 12, C.void);
    }
  }

  // ---- the heatsink: fins, heat pipes ----------------------------------------------------------
  {
    // Fins at 1.8 mm, the top-edge render's 9.33 px at 5.185 px/mm: lower in the middle
    // where the sockets and pipes stand, past the PCB reaching the backplate.
    // Each fin's faces are in its own shadow, darker than the edges that catch the light.
    const fins = [];
    for (let x = 21.8; x <= 318.3; x += 1.8) {
      const top = x > 115.5 && x < 215 ? 108.5 : 134.2, y1 = x > PCB_END ? PLATE_IN - .3 : -4.5, z0 = FOOT + LIP + .4;
      box(metal, [x - .14, x + .14], [-40, y1], [z0, top], C.finFace);
      fins.push([[x - .15, -40.02, z0], [x + .15, -40.02, z0], [x + .15, -40.02, top], [x - .15, -40.02, top]]);
      fins.push([[x - .15, -40, top + .02], [x + .15, -40, top + .02], [x + .15, y1, top + .02], [x - .15, y1, top + .02]]);
      fins.push([[x - .15, y1 + .02, z0], [x - .15, y1 + .02, top], [x + .15, y1 + .02, top], [x + .15, y1 + .02, z0]]);
      fins.push([[x - .15, -40, z0 - .02], [x - .15, y1, z0 - .02], [x + .15, y1, z0 - .02], [x + .15, -40, z0 - .02]]);
    }
    triangles(metal, fins.flatMap(([a, b, c, d]) => [[a, b, c], [a, c, d]]), C.fin);
    // The two pipes seen from the top edge: a straight run beside the sockets, each
    // bending down toward the GPU at its bracket end.
    for (const y of [-17.3, -24.1]) {
      cylinder(metal, 'x', [181, y, 127.5], 3, 3, 102, 16, C.pipe);
      const bend = new T.TorusGeometry(9, 3, 10, 8, Math.PI / 2); bend.rotateX(Math.PI / 2); bend.rotateY(Math.PI); bend.translate(130, y, 118.5);
      put(metal, bend, C.pipe);
    }
    // The well behind the face, dark.
    flat(pcb, 'front', [[3, FOOT + 2], [LENGTH - 4, FOOT + 2], [LENGTH - 4, HEIGHT - 2], [3, HEIGHT - 2]], [], -39.8, C.void);
    // Under the backplate's openings past the PCB, and under its window, the same dark seen from behind.
    flat(pcb, 'back', [[PCB_END - 6, FOOT + 2], [LENGTH - 4, FOOT + 2], [LENGTH - 4, HEIGHT - 2], [PCB_END - 6, HEIGHT - 2]], [], -38, C.void);
    flat(pcb, 'back', [[118, 100], [PCB_END, 100], [PCB_END, HEIGHT - 2], [118, HEIGHT - 2]], [], -38, C.void);
  }

  // ---- the backplate ---------------------------------------------------------------------------
  {
    const cuts = (...c) => c;
    // Its openings, in (x, z).
    const upper = UPPER.left.map((x, k) => band(x, UPPER.w[k], UPPER.at, cuts([[0, -1], -UPPER.top], [[1, 0], UPPER.right], [[-.3712, 1], 12.6 - .3712 * 59.6 - UPPER.above])));
    const panelBottom = (PANEL[2][1] - PANEL[3][1]) / (PANEL[2][0] - PANEL[3][0]);
    const lower = LOWER.centre.map((x, k) => band(x - LOWER.w[k] / 2, LOWER.w[k], LOWER.at, cuts([[0, 1], LOWER.at], [[-1, 0], -LOWER.left], [[1, 0], LOWER.right],
      [[panelBottom, -1], panelBottom * PANEL[3][0] - PANEL[3][1] - LOWER.below])));
    const grille = GRILLE.map(([z0, z1]) => [[GRILLE_X[0], z0], [GRILLE_X[1], z0], [GRILLE_X[1], z1], [GRILLE_X[0], z1]]);
    const vents = VENT_ROWS.flatMap(({z: [z0, z1], x0, n}) => Array.from({length: n}, (_, k) => {
      const x = x0 + k * VENT_PITCH; return [[x + VENT_LEAN, z0], [x + VENT_LEAN + VENT_W, z0], [x + VENT_W, z1], [x, z1]];
    }));
    const openings = [...upper, ...lower, ...grille, ...vents].filter(p => p.length > 2 && Math.abs(area(p)) > .5).map(ccw);
    const outline = [[0, PLATE_FOOT], [LENGTH, PLATE_FOOT], [LENGTH, HEIGHT], ...WINDOW.slice().reverse(), [0, HEIGHT]];
    slab(backplate, 'back', outline, openings.map(p => [...p].reverse()), PLATE_IN, BACK, C.plate, .3);
    // Its end bent down to the bracket and fastened to it.
    box(backplate, [BRACKET + STEEL, 0], [-1, BACK], [PLATE_FOOT, 105.8], C.plate);
    // The bent top edge, cut for the sockets.
    box(backplate, [0, NOTCH[0]], [FLANGE, BACK], [HEIGHT - 1.5, HEIGHT], C.plate);
    box(backplate, [NOTCH[1], 326.6], [FLANGE, BACK], [HEIGHT - 1.5, HEIGHT], C.plate);
    // The painted tones: the light upper half (silver to the grooves, grey past
    // them, with the upper slots), the two silver bands, the grooves.
    const face = BACK + .02, over = BACK + .04, top = BACK + .06;
    const light = [[59.6, PLATE_FOOT], [LENGTH - .4, PLATE_FOOT], [LENGTH - .4, boundary(LENGTH - .4)]];
    const [g1] = GROOVES, cutAt = (poly, x0, side) => clip(poly, [side, SLANT * side], side * (x0 + SLANT * Z0));
    flat(backplate, 'back', ccw(cutAt(light, g1[0], 1)), [], face, C.silver);
    flat(backplate, 'back', ccw(cutAt(light, g1[0] + g1[1], -1)), upper.filter(p => p.length > 2).map(p => ccw(p).reverse()), face, C.grey);
    for (const [x, w] of BANDS) {
      const b = band(x, w, Z0, cuts([[0, -1], -PLATE_FOOT], [[0, 1], HEIGHT], [[-1, 0], 0]));
      flat(backplate, 'back', ccw(b), [], over, C.stripe);
    }
    for (const [x, w] of GROOVES) for (const dx of [0, w]) {
      const b = band(x + dx - .18, .36, Z0, cuts([[0, -1], -PLATE_FOOT], [[0, 1], 118]));
      flat(backplate, 'back', ccw(b), [], over, C.groove);
    }
    // The small vents under the bands read dark through the paint.
    for (const v of vents) flat(backplate, 'back', ccw(v), [], top, C.void);
    // The eagle, AMD RADEON, the clear panel.
    glyphs(backplate, 'back', BACK_EAGLE, top, C.eagle);
    glyphs(backplate, 'back', BACK_AMD_RADEON, top, C.print);
    flat(backplate, 'back', ccw(PANEL), [], over + .02, C.clear);
    // Screws: the GPU's four spring screws, knurled studs, small black screws.
    for (const [x, z, kind] of SCREWS) {
      if (kind === 'gpu') {
        // A black washer round a silver head with its cross.
        cylinder(backplate, 'y', [x, BACK + .15, z], 3.9, 3.7, .3, 24, C.screw);
        cylinder(metal, 'y', [x, BACK + .25, z], 2.5, 2.3, .5, 20, C.stud);
        box(pcb, [x - 1.3, x + 1.3], [BACK + .5, BACK + .52], [z - .3, z + .3], C.void); box(pcb, [x - .3, x + .3], [BACK + .5, BACK + .52], [z - 1.3, z + 1.3], C.void);
        continue;
      }
      const r = kind === 'stud' ? 2 : 1.9, silver = kind === 'stud' || kind === 'silver';
      cylinder(silver ? metal : backplate, 'y', [x, BACK + .25, z], r, r * .92, .5, 20, silver ? C.stud : C.screw);
    }
  }

  // ---- the PCB, the sockets and the fingers ---------------------------------------------------
  {
    const k = KEY, [f0, f1] = FINGERS;
    const [n0, n1] = NOTCH_PCB.x;
    const outline = [[-1, PCB_TOP], [n0, PCB_TOP], [n0, NOTCH_PCB.z], [n1, NOTCH_PCB.z], [n1, PCB_TOP], [PCB_END, PCB_TOP], [PCB_END, 12.4], [144, 12.4], [144, 5], [142.6, 3.5], [131.5, 3.5], [131.5, 11], [128.7, 11], [f1, .5], [f1 - .4, 0],
      [k + .95, 0], [k + .95, 7], ...arcPoints(k, 7, .95, 0, Math.PI, 4), [k - .95, 0], [f0 + .4, 0], [f0, .5], [f0, 12.4], [41, 12.4], [41, 4.7], [32.8, 4.7], [32.8, 12.4],
      [14.5, 12.4], [14.5, 4.5], [-1, 4.5]];
    slab(pcb, 'front', outline, [], -PCB, PCB, C.board);
    // The gold pads: eleven before the key and seventy-one after, at 1.000 mm.
    for (const [first, count] of [[k - 11.5, 11], [k + 1.5, 71]]) for (let i = 0; i < count; i++) {
      const x = first + i; for (const y of [-PCB - .03, PCB]) box(metal, [x - .32, x + .32], [y, y + .03], [.5, 5.6], C.gold);
    }
    // The bracket's screw through the PCB's tab.
    cylinder(metal, 'y', [6.5, -PCB - .6, 7.5], 2.4, 2.4, 1.2, 16, C.screw);
    // The three 8-pin sockets in the PCB's notch, their pins' cavities facing up, the
    // catches for the plugs' latches on the backplate side (seen through its window).
    for (const x of SOCKETS.x) {
      box(pcb, [x - SOCKETS.w / 2, x + SOCKETS.w / 2], SOCKETS.y, SOCKETS.z, C.socket);
      box(pcb, [x - 6.2, x + 6.2], [SOCKETS.y[1], SOCKETS.y[1] + 1.4], [107.4, 116], lin(0x55595f));
      flat(pcb, 'back', [[x - 4.8, 111.6], [x + 4.8, 111.6], [x + 4.8, 115.4], [x - 4.8, 115.4]], [], SOCKETS.y[1] + 1.42, C.socket);
      for (let i = 0; i < 4; i++) for (const y of SOCKETS.rows) {
        const px = x + (i - 1.5) * SOCKETS.pitch; flat(pcb, 'top', roundRect(px - 1.6, px + 1.6, y - 1.6, y + 1.6, .4, 1), [], SOCKETS.z[1] + .02, C.pin);
      }
    }
    // The thermal pad between the PCB and the backplate, seen beside the bracket.
    box(pcb, [-.5, 40], [PCB, PLATE_IN], [100, 123.4], lin(0x8a7d5c));
  }

  // ---- the bracket -------------------------------------------------------------------------------
  {
    const dp = ({y: [y0, y1], z: [z0, z1]}, d = 0, c = 2.2) => [[y0 + d, z0 + d], [y1 - d, z0 + d], [y1 - d, z1 - d - c], [y1 - d - c, z1 - d], [y0 + d, z1 - d]];
    const hdmi = ({y: [y0, y1], z: [z0, z1]}, d = 0, c = 1.7) => [[y0 + d, z0 + d], [y1 - d - c, z0 + d], [y1 - d, z0 + d + c], [y1 - d, z1 - d - c], [y1 - d - c, z1 - d], [y0 + d, z1 - d]];
    const port = (p, d, c) => (p.kind === 'dp' ? dp : hdmi)(p, d, c);
    // The vent windows, each cut into four by its bars.
    const vents = VENTS.z.flatMap(([z0, z1]) => {
      const [y0, y1] = VENTS.y, top = z1 - y0, h = VENTS.bar * Math.SQRT2 / 2, rect = roundRect(y0, y1, z0, z1, 1, 2).map(([y, z]) => [y, z]);
      const edges = [top + 10, ...VENTS.bars.flatMap(b => [top - b + h, top - b - h]), -1e3];
      const out = [];
      for (let i = 0; i < edges.length; i += 2) {
        // z − y between edges[i + 1] and edges[i]
        let p = clip(rect, [1, -1], -edges[i + 1]); p = p.length ? clip(p, [-1, 1], edges[i]) : p;
        if (p.length > 2 && Math.abs(area(p)) > .8) out.push(ccw(p));
      }
      return out;
    });
    slab(metal, 'end', PLATE, [...PORTS.map(p => ccw(port(p, -.35)).reverse()), ...vents.map(v => [...v].reverse())], BRACKET, BRACKET + STEEL, C.bracket);
    // Behind the vents the dark of the card's end.
    flat(pcb, 'rear', [[-34, 8], [-14, 8], [-14, 92], [-34, 92]], [], .1, C.void);
    // The ports: gold-plated shells, dark inside, a tongue in each.
    for (const p of PORTS) {
      slab(metal, 'end', port(p, 0), [ccw(port(p, .45, p.kind === 'dp' ? 1.8 : 1.3)).reverse()], BRACKET + .05, 6, C.gold);
      flat(pcb, 'rear', port(p, .45), [], 5.9, C.void);
      const ty = (p.y[0] + p.y[1]) / 2 + .6, [z0, z1] = p.z;
      box(pcb, [1.5, 5.9], [ty - .35, ty + .35], [z0 + 2.4, z1 - 2.4], C.socket);
    }
    // Screws above the ports.
    for (const {screw: [y, z]} of PORTS) {
      cylinder(metal, 'x', [BRACKET - .3, y, z], 2.5, 2.5, .6, 20, C.steel);
      box(pcb, [BRACKET - .62, BRACKET - .55], [y - 1.3, y + 1.3], [z - .3, z + .3], C.void); box(pcb, [BRACKET - .62, BRACKET - .55], [y - .3, y + .3], [z - 1.3, z + 1.3], C.void);
      flat(pcb, 'rear', circlePoints(y, z, 2.65, 24), [circlePoints(y, z, 2.3, 24).reverse()], BRACKET - .02, C.void);
    }
  }

  for (const [m, parts] of batches) {
    const mesh = new T.Mesh(mergeGeometries(T, parts), m);
    mesh.name = `AORUS 9070 XT · ${m.name}`; mesh.castShadow = mesh.receiveShadow = true;
    root.add(mesh);
  }

  // ---- the lit parts: three rings, the side logo, the backplate's logo, the end fin ------------
  {
    // Each fan's ring: the cone of the rim's inner face that the LEDs light.
    FANS.x.forEach((x, k) => {
      const g = new T.LatheGeometry([new T.Vector2(RING.inner, RING.back), new T.Vector2(RING.outer, RING.front)], 96); g.rotateX(Math.PI); g.translate(x, 0, FANS.z);
      lit(`Fan ${k + 1} ring`, `The RGB Halo ring round fan ${k + 1}, counted from the bracket`, g, 0x2b2d31);
    });
    // The side logo on the top rail, with its speed lines.
    const word = (scale, [cx, cy]) => AORUS_WORD.map(g => g.map(l => l.map(([x, y]) => [cx + x * scale, cy + y * scale])));
    const parts = [];
    for (const [outer, ...holes] of word(2.8, [285.5, -41.3])) parts.push(place(new T.ShapeGeometry(shapeOf(PLANES.top, outer, holes)), PLANES.top, HEIGHT + .03));
    for (const [x0, x1, y] of [[248, 262, -36.5], [252, 262, -39.6], [246, 258, -44.6], [306, 320, -37.6], [309, 322, -45.2]]) {
      parts.push(place(new T.ShapeGeometry(shapeOf(PLANES.top, [[x0, y - .35], [x1, y - .35], [x1, y + .35], [x0, y + .35]])), PLANES.top, HEIGHT + .03));
    }
    lit('Side logo', 'The AORUS logo on the card\'s top edge', mergeGeometries(T, parts.map(geometry => ({geometry}))), 0x3a3d42);
    // The backplate's logo, slanted with its clear panel.
    const bparts = [], th = Math.atan(.3725), [ct, st] = [Math.cos(th), Math.sin(th)];
    const onPlate = l => l.map(([u, v]) => [256.9 + 1.98 * (u * ct + v * st), 93.4 + 1.98 * (u * st - v * ct)]);
    for (const [outer, ...holes] of AORUS_WORD) bparts.push(place(new T.ShapeGeometry(shapeOf(PLANES.back, onPlate(outer), holes.map(onPlate))), PLANES.back, BACK + .12));
    lit('Backplate logo', 'The AORUS logo in the backplate\'s clear panel', mergeGeometries(T, bparts.map(geometry => ({geometry}))), 0x5a5f66);
    // The lit fin at the far end: a light guide on the face and down the end.
    const [xa, xb] = FIN.x, [za, zb] = FIN.z, t = FIN.t / 2, fin = [];
    const prism = (pts, y0, y1) => {const g = new T.ExtrudeGeometry(shapeOf(PLANES.front, pts), {depth: y1 - y0, bevelEnabled: false}); return place(g, PLANES.front, -y1);};
    fin.push(prism([[xa, za - t], [xb - 1.2, zb - t], [xb, zb], [xb - 1.2, zb + t], [xa, za + t]], FRONT, FACE));
    fin.push(prism([[LENGTH - CREASE.inset, zb - t], [xb - 1.2, zb - t], [xb, zb], [xb - 1.2, zb + t], [LENGTH - CREASE.inset, zb + t]], FACE, FIN.down));
    lit('End fin', 'The lit fin at the far end, on the face and down the end', mergeGeometries(T, fin.map(geometry => ({geometry}))), 0x2b2d31);
  }

  // ---- the fans ------------------------------------------------------------------------------------
  // Each rotor turns about its own z, which points out of the face (−y): the
  // blades, the hub and its badge. Drawn still.
  const rotors = FANS.x.map((x, k) => {
    const spin = SPIN[k], rotor = new T.Group(); rotor.name = `Fan ${k + 1} rotor`;
    rotor.position.set(x, -52, FANS.z); rotor.rotation.x = Math.PI / 2;
    // spin +1: a positive turn about the rotor's own z, counter-clockwise seen from the face.
    rotor.userData = {spin};
    const parts = [], add = (geometry, hex) => parts.push({geometry, color: lin(hex)});
    // The hub: its cup, the rim round the badge, the badge's rings.
    const cup = new T.CylinderGeometry(HUB.rim, HUB.rim, 11, 48, 1, false); cup.rotateX(Math.PI / 2); cup.translate(0, 0, HUB.face - 5.9); add(cup, 0x111214);
    const rim = new T.LatheGeometry([[HUB.rim, HUB.face - .6], [HUB.rim - .2, HUB.face - .1], [HUB.badge + .2, HUB.face + .15], [HUB.badge, HUB.face]].map(([r, h]) => new T.Vector2(r, h)), 48);
    rim.rotateX(Math.PI / 2); add(rim, 0x18191c);
    const disc = new T.CircleGeometry(HUB.badge, 48); disc.translate(0, 0, HUB.face); add(disc, 0x1c1d20);
    for (let i = 0; i < HUB.rings; i++) {
      const r = 4.6 + i * .95, g = new T.RingGeometry(r, r + .32, 48); g.translate(0, 0, HUB.face + .02); add(g, 0x8a8e94);
    }
    // The middle fan carries the eagle, the outer two the wordmark.
    const logo = k === 1 ? HUB_EAGLE.map(g => g.map(l => l.map(([u, v]) => [u * .95, v * .95]))) : AORUS_WORD.map(g => g.map(l => l.map(([u, v]) => [u * 1.08, v * 1.08])));
    for (const [outer, ...holes] of logo) {
      const shape = new T.Shape(outer.map(p => new T.Vector2(...p))); shape.holes.push(...holes.map(h => new T.Path(h.map(p => new T.Vector2(...p)))));
      const g = new T.ShapeGeometry(shape); g.translate(0, 0, HUB.face + .05); add(g, 0xb8bcc2);
    }
    // Seven blades, each a smooth grid drawn once for each side: across it (t) from
    // the trailing edge to the leading edge, along it (s) from the root to the tip,
    // where the outer edge runs from the leading corner at the rim back to the
    // trailing corner. The leading edge stands nearest the face.
    const deg = Math.PI / 180, R = 9, A = 5;
    const point = (base, s, t) => {
      const rl = BLADES.root + (BLADES.tip - BLADES.root) * s, rt = BLADES.root + (BLADES.corner - BLADES.root) * s, r = rt + (rl - rt) * t;
      const th = base + spin * deg * (drift(r) + bladeWidth(r) * (t - .5));
      return [r * Math.cos(th), r * Math.sin(th), BLADES.trail + (BLADES.lead - BLADES.trail) * t + 1.4 * Math.sin(Math.PI * t)];
    };
    for (let b = 0; b < BLADES.count; b++) {
      const base = b * Math.PI * 2 / BLADES.count, position = [], index = [];
      for (let i = 0; i <= R; i++) for (let j = 0; j <= A; j++) position.push(...point(base, i / R, j / A));
      const at = (i, j) => i * (A + 1) + j;
      for (let i = 0; i < R; i++) for (let j = 0; j < A; j++) index.push(at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j), at(i + 1, j + 1), at(i, j + 1));
      for (const flip of [false, true]) {
        const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(position, 3));
        g.setIndex(flip ? index.map((_, k) => index[k - k % 3 + 2 - k % 3]) : index); g.computeVertexNormals(); add(g, 0x151618);
      }
      // The ribs: raised arcs across the blade at fixed radii, on its face side.
      for (const rr of BLADES.ribs) {
        const pts = [];
        for (let j = 0; j <= 6; j++) {
          const t = .06 + .88 * j / 6, th = base + spin * deg * (drift(rr) + bladeWidth(rr) * (t - .5));
          const h = BLADES.trail + (BLADES.lead - BLADES.trail) * t + 1.4 * Math.sin(Math.PI * t) + .12;
          for (const dr of [-.3, .3]) pts.push([(rr + dr) * Math.cos(th), (rr + dr) * Math.sin(th), h]);
        }
        const rib = [];
        for (let j = 0; j < 6; j++) {
          const [a, c, d, e] = [pts[2 * j], pts[2 * j + 1], pts[2 * j + 3], pts[2 * j + 2]];
          rib.push(...a, ...c, ...d, ...a, ...d, ...e, ...a, ...d, ...c, ...a, ...e, ...d);
        }
        const g = new T.BufferGeometry(); g.setAttribute('position', new T.Float32BufferAttribute(rib, 3)); g.computeVertexNormals(); add(g, 0x2a2c30);
      }
    }
    const mesh = new T.Mesh(mergeGeometries(T, parts), material(`Fan ${k + 1}`, {color: 0xffffff, vertexColors: true, roughness: .5, metalness: .1}));
    mesh.name = `AORUS 9070 XT · Fan ${k + 1}`; mesh.castShadow = mesh.receiveShadow = true;
    rotor.add(mesh); root.add(rotor);
    return rotor;
  });

  // Prints the page lays on as text: on the face (facing −y), beside each port on
  // the bracket (reading along −y), the BIOS switch's words on the backplate.
  const markings = [
    {parent: root, label: 'AORUS DESIGNLAB', width: 24.6, height: 1.5, position: [318, FACE - .35, 127.7], rotation: [Math.PI / 2, 0, 0], color: '#d9dcdf', font: '700 64px system-ui,sans-serif'},
    ...PORTS.map(p => ({parent: root, label: p.kind === 'dp' ? 'DP' : 'HDMI', width: p.kind === 'dp' ? 4.4 : 6.6, height: p.kind === 'dp' ? 2.6 : 1.9,
      position: [BRACKET - .05, (p.y[0] + p.y[1]) / 2, p.z[1] + (p.kind === 'dp' ? 2.55 : 1.95)], rotation: [Math.PI / 2, -Math.PI / 2, 0], color: '#b9bec4', font: '700 64px system-ui,sans-serif'})),
    {parent: root, label: '« PERFORMANCE', width: 17.4, height: 1.6, position: [140.9, BACK + .1, 116.5], rotation: [-Math.PI / 2, 0, 0], color: '#e6e8ea', font: '600 64px system-ui,sans-serif'},
    {parent: root, label: '» SILENT', width: 10, height: 1.6, position: [137.2, BACK + .1, 119.3], rotation: [-Math.PI / 2, 0, 0], color: '#e6e8ea', font: '600 64px system-ui,sans-serif'},
  ];
  return {root, markings, rotors, sockets: DISPLAY_SOCKETS, lights: lights.map(({name, what, mesh}) => ({name, what, mesh}))};
}
