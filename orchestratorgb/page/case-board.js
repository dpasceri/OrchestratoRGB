/**
 * A Gigabyte X570 AORUS XTREME (rev 1.0, E-ATX 305 × 271 mm) on the
 * FRAME 5000D's tray, with its preinstalled I/O shield in the rear window.
 * Units: case millimeters (+X front, +Y up, +Z glass side), as case-model.js.
 *
 * Sources: Gigabyte's user manual 12ME-X57AXRE-1001R. Its board layout
 * (page 7) is drawn to scale. Its board outline measures 1.1085 pt/mm, so
 * the socket, the DIMM and PCIe slots and the power and SATA connectors are
 * placed from that page. Its back-panel drawing (page 21) is also to scale
 * (1.86 pt/mm, from the USB-A and RJ-45 openings), so every rear connector's
 * outline and opening comes from that page. The covers — the I/O shroud with
 * its light bar, the VRM heatsink and heatpipe, the chipset and M.2 armor —
 * are traced from Gigabyte's straight-down product photograph on a
 * millimeter grid registered to the board's edges. Small parts are estimates.
 * The board's own three lights are in the lighting stream as `board`; their
 * diffusers here are drawn unlit.
 * Pure geometry: no DOM, network or hardware access.
 */
import { mergeGeometries, IO_WINDOW, SLOT_PLANE } from './case-model.js';

export const BOARD_DIMENSIONS = Object.freeze({height: 305, depth: 271});
// The board's rear edge, its top edge and its component face in the case.
// The rear edge is 2.1 mm in front of the rear panel's inner face (SLOT_PLANE),
// as the ATX spec puts it: the panel 0.483 in behind the datum hole, which is
// 0.4 in from the edge. A card's bracket on that face then has its fingers in
// the slot, as on the makers' photographs (case-gpus.js). The PCIEX16 slot is
// ATX slot position 2, so the top edge puts it under the case's second slot
// cover, a card's bracket top 3.5 mm above its PCB as PCIe cards are built.
// The ATX spec's I/O aperture then starts where a straight-on rear
// photograph of the case (APH Networks) puts its window.
export const BOARD_REAR = SLOT_PLANE + 2.1, BOARD_TOP = 457.7, BOARD_FACE = -70.05;
// The tray's face (case-model.js: the pegboard at z −78), just in front of it.
const PCB = 1.6, SHIELD_FACE = -275.4, TRAY = -77.9;
// The rear connectors' faces (u), 1.1 mm proud of the board's edge (ATX:
// 0.445 in behind the datum hole), 1 mm inside the shield.
const FACE = -1.1;

// Board millimeters: u from the rear edge toward the front, v down from the
// top edge, h up from the component face.
export const boardPoint = (u, v, h = 0) => [BOARD_REAR + u, BOARD_TOP - v, BOARD_FACE + h];
// The four DDR4 slots by their silkscreen names (A1 nearest the CPU): each
// one's centre line across the board (u), and their run between the latches
// (v) and height, from the layout page.
export const DIMM_SLOTS = Object.freeze({DDR4_A1: 199.6, DDR4_A2: 208.3, DDR4_B1: 217, DDR4_B2: 225.7});
export const DIMM_RUN = Object.freeze({v: Object.freeze([32, 158]), height: 8.5});
// The three PCIe x16 slots by their silkscreen names, top to bottom (ATX
// positions 2, 5 and 7): each one's centre line down the board (v), and their
// connectors' run along it (u) and height, from the layout page.
export const PCIE_SLOTS = Object.freeze({PCIEX16: 182.4, PCIEX8: 243.4, PCIEX4: 283.9});
export const PCIE_RUN = Object.freeze({u: Object.freeze([43.1, 130.6]), height: 11});

// The back-panel drawing in page points: its first block's left edge, the
// PCB line, its scale, and where that edge falls along the board (from the
// layout page's rear blocks).
const PANEL = {x0: 84.05, base: 155.06, scale: 1.86, v0: 8.6};
const panelV = x => (x - PANEL.x0) / PANEL.scale + PANEL.v0, panelH = y => (PANEL.base - y) / PANEL.scale;

// Rear connectors as the manual draws them: block outlines (x0, x1, top) and
// what is on each face (rectangles x0, y0, x1, y1; circles x, y, diameter).
const USB_ROWS = [[96.36, 107.03], [110.52, 121.19], [124.68, 135.35], [138.84, 149.51]];
const BLOCKS = [
  {name: 'Q-Flash Plus and Clear CMOS buttons', x: [84.19, 105.18], top: 112.19, body: 'black'},
  {name: 'USB 2.0', x: [114.5, 145.17], top: 93.56},
  {name: 'Wi-Fi antennas', x: [155.15, 172.14], top: 90.58, body: 'black'},
  {name: 'CPU USB', x: [182.46, 213.13], top: 93.56},
  {name: 'Aquantia LAN and USB', x: [224.06, 258.73], top: 99.04},
  {name: 'Intel LAN, USB and USB-C', x: [266.41, 301.09], top: 99.17},
  {name: 'Audio', x: [306.91, 351.78], top: 91.1, body: 'black'},
];
const usbRow = (x0, x1, [y0, y1], tongue, id, name) => ({kind: 'usb-a', rect: [x0, y0, x1, y1], tongue, id, name});
export const PORTS = [
  {kind: 'button', rect: [86.98, 115.29, 102.39, 129.46]}, {kind: 'button', rect: [86.98, 132.28, 102.39, 146.45]},
  ...USB_ROWS.map(row => usbRow(117.74, 141.93, row, 'black')),
  {kind: 'sma', circle: [163.79, 109.05, 12.87]}, {kind: 'sma', circle: [163.79, 144.69, 12.87]},
  ...USB_ROWS.map((row, i) => usbRow(185.7, 209.89, row, ['blue', 'white', 'red', 'red'][i])),
  {kind: 'rj45', rect: [230.41, 106.96, 252.39, 121.04], body: 'black'},
  usbRow(229.3, 253.5, [125.36, 136.03], 'red', 'lan2-usb-upper', 'the red USB port beside the black network jack'),
  usbRow(229.3, 253.5, [140.99, 151.66], 'red', 'lan2-usb-lower', 'the outer red USB port in the black network jack\'s row'),
  {kind: 'rj45', rect: [272.76, 107.09, 294.74, 121.16], body: 'maroon'},
  usbRow(272.15, 296.34, [125.48, 136.15], 'red', 'lan1-usb', 'the red USB port beside the USB-C'),
  {kind: 'usb-c', rect: [274.97, 141.12, 293.51, 151.16], id: 'lan1-usb-c', name: 'the USB-C port'},
  ...[[318.31, 102.5], [318.31, 122.74], [340.38, 102.5], [340.38, 122.74], [340.38, 142.97]].map(([x, y]) => ({kind: 'audio', circle: [x, y, 12.88]})),
  {kind: 'spdif', rect: [312.53, 135.79, 325.18, 149.61]},
];

// The firmware's physical location code of each USB socket (the kernel's
// port `location`, shared by a socket's USB 2 and USB 3 halves; it names the
// connector, not the PCI address, so it survives re-enumeration), tied to a
// socket on the I/O shield here or on the case's front I/O (case-model.js).
// Each was read with a device plugged into it, on one board: the red port
// between the Intel LAN jack and the USB-C, the USB-C, and each front USB-C
// in turn: the middle, the left one beside the power button and the yellow
// one on the right (a USB 2 device, so these are those ports' USB 2 codes).
// The others are not mapped.
export const USB_SOCKETS = Object.freeze({'0x80000204': 'lan1-usb', '0x80000203': 'lan1-usb-c', '0x80000101': 'front-usb-c-middle',
  '0x80000102': 'front-usb-c-left', '0x80000104': 'front-usb-c-right'});

// The socket a USB device sits in, from the stream's `usb` reading:
// devices with their vendor and product ids, root-port location and the hub
// ports below it. Only a device straight in a mapped root port has a place.
export function usbSocketFor(reading, vendor, product) {
  const devices = Array.isArray(reading?.devices) ? reading.devices : [];
  const device = devices.find(d => d?.vendor === vendor && d?.product === product);
  if (!device || (Array.isArray(device.hubs) && device.hubs.length)) return null;
  return USB_SOCKETS[device.location] ?? null;
}

export function createCaseBoard(T) {
  const root = new T.Group(); root.name = 'X570 AORUS XTREME';
  root.userData = {units: 'mm', accuracy: 'Placed from the manual\'s to-scale drawings; covers traced from photographs'};
  const markings = [], batches = new Map();
  const material = (name, options) => {const m = new T.MeshStandardMaterial(options); m.name = name; return m;};
  const pcb = material('PCB', {color: 0x111316, roughness: .72, metalness: .05});
  const armor = material('Armor', {color: 0x1d2024, roughness: .42, metalness: .62});
  const satin = material('Satin black', {color: 0x15171a, roughness: .55, metalness: .3});
  const black = material('Black plastic', {color: 0x0b0c0e, roughness: .7, metalness: 0});
  const silver = material('Steel', {color: 0xa8b0b7, roughness: .3, metalness: .9});
  const nickel = material('Nickel', {color: 0x8f969c, roughness: .22, metalness: 1});
  const gold = material('Gold', {color: 0xc89b3c, roughness: .28, metalness: 1});
  const socketBody = material('Socket', {color: 0x8a867c, roughness: .88, metalness: 0});
  const diffuser = material('Board light (unlit)', {color: 0x1a1c22, roughness: .25, metalness: 0});
  const hole = material('Opening', {color: 0x020203, roughness: 1, metalness: 0});
  const plastics = {red: material('Red', {color: 0xa3141c, roughness: .5}), blue: material('Blue', {color: 0x1a4fc4, roughness: .5}),
    white: material('White', {color: 0xd8dadc, roughness: .5}), black, maroon: material('Maroon', {color: 0x5a1218, roughness: .55})};
  const shieldFace = material('I/O shield', {color: 0x1b1d20, roughness: .5, metalness: .55});

  const put = (m, geometry, matrix = null) => {if (!batches.has(m)) batches.set(m, []); batches.get(m).push({geometry, matrix});};
  const at = (x, y, z) => new T.Matrix4().makeTranslation(x, y, z);
  // A box in board millimeters.
  const box = (m, [u0, u1], [v0, v1], [h0, h1]) => {
    const [x0, y1, z0] = boardPoint(u0, v0, h0), [x1, y0, z1] = boardPoint(u1, v1, h1);
    put(m, new T.BoxGeometry(x1 - x0, y1 - y0, z1 - z0), at((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2));
  };
  // A board-millimeter outline [[u, v], …], optionally with holes, standing from h0 to h1.
  const prism = (m, outline, [h0, h1], holes = []) => {
    const path = (p, points) => {points.forEach(([u, v], i) => {const [x, y] = boardPoint(u, v); i ? p.lineTo(x, y) : p.moveTo(x, y);}); p.closePath(); return p;};
    const shape = path(new T.Shape(), outline);
    for (const h of holes) shape.holes.push(path(new T.Path(), h));
    const g = new T.ExtrudeGeometry(shape, {depth: h1 - h0, bevelEnabled: false, curveSegments: 4});
    put(m, g, at(0, 0, BOARD_FACE + h0));
  };
  const rect = (u0, u1, v0, v1) => [[u0, v0], [u1, v0], [u1, v1], [u0, v1]];
  const cylinder = (m, u, v, h0, h1, r, segments = 20) => {
    const g = new T.CylinderGeometry(r, r, h1 - h0, segments); g.rotateX(Math.PI / 2);
    put(m, g, at(...boardPoint(u, v, (h0 + h1) / 2)));
  };
  const marking = (label, width, height, [u, v, h], rotation, style = {}) => markings.push({parent: root, label, width, height, position: boardPoint(u, v, h), rotation, ...style});

  // ---- the board ------------------------------------------------------------
  prism(pcb, rect(0, BOARD_DIMENSIONS.depth, 0, BOARD_DIMENSIONS.height), [-PCB, 0]);
  // The XTREME's full backplate, and the standoffs' gap down to the tray
  // closed with it, so no light shows between the board and the case.
  prism(satin, rect(0, BOARD_DIMENSIONS.depth, 0, BOARD_DIMENSIONS.height), [TRAY - BOARD_FACE, -PCB]);

  // I/O shroud over the rear connectors and the socket-side VRM, with its
  // light bar across the slope and TEAM UP. FIGHT ON. along its top. Its back
  // stands 1 mm in from the connectors' faces, so the shield's openings show
  // the connectors and not the shroud.
  const back = FACE + 1, shroud = [[back, 1], [24, 1], [33, 41], [78, 44], [84, 50], [84, 121], [78, 128], [33, 141], [24, 160], [back, 160]];
  prism(armor, shroud, [4, 38]);
  prism(diffuser, [[24, 48], [33, 39], [33, 140], [24, 131]], [38, 38.8]);
  prism(satin, [[34, 46], [77, 49], [77, 123], [34, 136]], [38, 38.4]);
  marking('T E A M   U P .   F I G H T   O N .', 118, 4, [8, 80, 38.3], [0, 0, Math.PI / 2], {color: '#5d6369'});
  // The VRM row the shroud leaves in view: chokes and their capacitors.
  for (let i = 0; i < 8; i++) {
    const v = 46 + i * 11.2;
    box(satin, [85.5, 95.5], [v - 5, v + 5], [0, 8]);
    cylinder(black, 100, v, 0, 8.5, 3.9, 16);
    cylinder(silver, 100, v, 8.5, 8.8, 3.5, 16);
  }
  // Fins-Array heatsink on the top VRM, fed by the heatpipe along the DIMMs.
  box(armor, [86, 170], [7, 33], [4, 9]);
  for (let u = 87; u < 169; u += 3.2) box(armor, [u, u + 1.1], [8, 32], [9, 30]);
  box(satin, [86, 170], [6, 7.5], [4, 31]);
  {
    const points = [[150, 22, 14], [168, 22, 12], [178, 30, 8], [181, 42, 7], [181, 150, 7], [178, 166, 7], [170, 172, 6]].map(p => new T.Vector3(...boardPoint(...p)));
    put(nickel, new T.TubeGeometry(new T.CatmullRomCurve3(points, false, 'centripetal'), 96, 3, 12));
  }

  // AM4 socket, its lever, and the retention brackets.
  // The pin field fills the socket's top; only a narrow rim of its plastic shows.
  box(socketBody, [125, 165], [76, 116], [0, 5.5]);
  box(satin, [127, 163], [78, 114], [5.5, 5.7]);
  {
    const g = new T.CylinderGeometry(1.2, 1.2, 40, 10); g.rotateZ(Math.PI / 2);
    put(silver, g, at(...boardPoint(145, 119, 3)));
  }
  for (const [v0, v1, t0, t1] of [[61, 65, 52.4, 58], [125, 129, 131.7, 137.5]]) {
    box(black, [111, 172], [v0, v1], [0, 9]);
    box(black, [120.3, 163.1], [t0, t1], [0, 5]);
  }
  for (const [u, v] of [[118, 55], [166, 55], [118, 135], [166, 135]]) cylinder(silver, u, v, 5, 7, 2.6, 12);

  // Four DDR4 slots (A1 nearest the CPU), steel-armored, latches at both ends.
  const [top, bottom] = DIMM_RUN.v;
  for (const u of Object.values(DIMM_SLOTS)) {
    box(black, [u - 3, u + 3], [top, bottom], [0, DIMM_RUN.height]);
    box(silver, [u - 3.3, u - 2.7], [top + 2, bottom - 2], [1, 8.2]); box(silver, [u + 2.7, u + 3.3], [top + 2, bottom - 2], [1, 8.2]);
    box(hole, [u - 1, u + 1], [top + 1, bottom - 1], [DIMM_RUN.height, DIMM_RUN.height + .1]);
    for (const [v0, v1] of [[top - 5, top], [bottom, bottom + 5]]) box(black, [u - 3, u + 3], [v0, v1], [0, 12]);
  }

  // Chipset and M.2 armor, round the three steel-armored PCIe slots, with the
  // ESS SABRE badge over the audio and the light edge at its front corner.
  const slots = Object.values(PCIE_SLOTS), [s0, s1] = PCIE_RUN.u;
  prism(armor, [[0, 163], [150, 165], [178, 168], [252, 172], [252, 260], [222, 286], [202, 305], [0, 305]], [0, 7],
    slots.map(v => rect(40, 136, v - 4.6, v + 4.6)));
  for (const v of slots) {
    box(silver, [s0, s1], [v - 3.6, v + 3.6], [0, PCIE_RUN.height]);
    box(hole, [s0 + .9, s1 - .9], [v - .9, v + .9], [PCIE_RUN.height, PCIE_RUN.height + .1]);
    box(black, [s1, 137], [v - 3, v + 3], [0, 10]);
  }
  // The diagonal grooves across the armor's rear half.
  for (let i = 0; i < 7; i++) {
    const v = 210 + i * 13;
    prism(satin, [[0, v], [0, v + 5], [40, v - 35], [40, v - 40]], [7, 7.3]);
  }
  box(satin, [4, 16], [196, 262], [7, 9]);
  marking('ESS SABRE HIFI', 58, 7, [10, 229, 9.1], [0, 0, Math.PI / 2], {color: '#7b5fd6', font: '700 64px system-ui,sans-serif'});
  prism(diffuser, [[202, 302], [246, 262], [250, 262], [206, 302]], [7, 7.6]);
  prism(diffuser, [[247, 262], [250, 262], [250, 190], [247, 190]], [7, 7.6]);
  marking('AORUS', 50, 12, [190, 238, 7.4], [0, 0, .74], {color: '#aeb4b9', font: 'italic 800 64px system-ui,sans-serif'});

  // Power, SATA and the debug display along the front edge; the two EPS
  // connectors at the top edge.
  box(black, [256, 270.5], [64, 117], [0, 14]);
  box(satin, [246, 271], [126, 186], [0, 9]);
  box(black, [254, 271], [195, 230], [0, 15]);
  box(black, [244, 256], [150, 163], [0, 4]);
  for (const [u0, u1] of [[40, 58.6], [62, 80.6]]) box(black, [u0, u1], [1, 11], [0, 13]);
  for (const [u, v] of [[9, 160], [9, 296], [146, 18], [146, 176], [262, 18], [262, 160], [262, 296], [96, 296], [190, 296]]) cylinder(silver, u, v, 0, 1.6, 3.4, 14);

  // ---- rear connectors, from the back-panel drawing -----------------------
  // Each block stands from the PCB to its drawn height, its face at FACE.
  for (const block of BLOCKS) {
    const v0 = panelV(block.x[0]), v1 = panelV(block.x[1]);
    box(block.body === 'black' ? black : silver, [FACE, 16], [v0, v1], [0, panelH(block.top)]);
  }
  const sockets = {}, outward = [-1, 0, 0];
  const faceRect = ([x0, y0, x1, y1]) => ({v: [panelV(x0), panelV(x1)], h: [panelH(y1), panelH(y0)]});
  for (const port of PORTS) {
    if (port.rect) {
      const {v, h} = faceRect(port.rect);
      if (port.kind === 'usb-a') {
        box(hole, [FACE - .05, FACE + 9], v, h);
        // The tongue sits in the half of the opening away from the board.
        box(plastics[port.tongue], [FACE - .1, FACE + 12], [v[0] + .8, v[1] - .8], [h[1] - 2.7, h[1] - .9]);
      } else if (port.kind === 'usb-c') {
        box(silver, [FACE - .3, FACE], v, h);
        box(hole, [FACE - .35, FACE + 6], [v[0] + 1.3, v[1] - 1.3], [h[0] + 1.1, h[1] - 1.1]);
        box(satin, [FACE - .4, FACE + 7], [v[0] + 2.8, v[1] - 2.8], [(h[0] + h[1]) / 2 - .35, (h[0] + h[1]) / 2 + .35]);
      } else if (port.kind === 'rj45') {
        box(plastics[port.body], [FACE - .3, FACE + 1], [v[0] - 1.5, v[1] + 1.5], [h[0] - 1.5, h[1] + 1.2]);
        box(hole, [FACE - .35, FACE + 12], v, h);
      } else if (port.kind === 'button') {
        box(black, [FACE - 1.6, FACE], v, h);
        box(satin, [FACE - 1.7, FACE - 1.5], [v[0] + .8, v[1] - .8], [h[0] + .8, h[1] - .8]);
      } else if (port.kind === 'spdif') {
        box(silver, [FACE - .3, FACE], v, h);
        box(hole, [FACE - .35, FACE + 4], [v[0] + 1.3, v[1] - 1.3], [h[0] + 1.3, h[1] - 1.3]);
      }
      if (port.id) sockets[port.id] = {position: [SHIELD_FACE, BOARD_TOP - (v[0] + v[1]) / 2, BOARD_FACE + (h[0] + h[1]) / 2], outward, kind: port.kind, name: port.name};
    } else {
      const [x, y, d] = port.circle, v = panelV(x), h = panelH(y), r = d / 2 / PANEL.scale;
      const ring = (m, u0, u1, outer, inner, segments = 28) => {
        const shape = new T.Shape().absarc(0, 0, outer, 0, Math.PI * 2), g = new T.ExtrudeGeometry((shape.holes.push(new T.Path().absarc(0, 0, inner, 0, Math.PI * 2, true)), shape), {depth: u1 - u0, bevelEnabled: false, curveSegments: segments});
        g.rotateY(-Math.PI / 2); put(m, g, at(BOARD_REAR + u1, BOARD_TOP - v, BOARD_FACE + h));
      };
      if (port.kind === 'audio') {
        ring(gold, FACE - 1.2, FACE, r, r * .52);
        const g = new T.CircleGeometry(r * .52, 20); g.rotateY(-Math.PI / 2);
        put(hole, g, at(BOARD_REAR + FACE - .2, BOARD_TOP - v, BOARD_FACE + h));
      } else {
        // SMA: a gold hex nut and threaded barrel standing out through the shield.
        const nut = new T.CylinderGeometry(r * .9, r * .9, 2.2, 6); nut.rotateZ(Math.PI / 2);
        put(gold, nut, at(BOARD_REAR + FACE - 1.1, BOARD_TOP - v, BOARD_FACE + h));
        ring(gold, FACE - 11, FACE - 2.2, r * .62, r * .36, 20);
        const pin = new T.CylinderGeometry(.45, .45, 6, 8); pin.rotateZ(Math.PI / 2);
        put(gold, pin, at(BOARD_REAR + FACE - 7, BOARD_TOP - v, BOARD_FACE + h));
      }
    }
  }

  // ---- the I/O shield, in the case's I/O window -----------------------------
  // One plate with an opening per connector (the drawn outline plus clearance),
  // a steel frame round every USB, LAN and USB-C opening, AORUS by the buttons.
  {
    const plate = new T.Shape(), [y0, y1, z0, z1] = [IO_WINDOW[0] + .2, IO_WINDOW[1] - .2, -76.8, -31.2];
    plate.moveTo(z0, y0); plate.lineTo(z1, y0); plate.lineTo(z1, y1); plate.lineTo(z0, y1); plate.closePath();
    const zy = (v, h) => [BOARD_FACE + h, BOARD_TOP - v];
    const opening = (path, v, h, pad) => {
      const [za, ya] = zy(v[1] + pad, h[0] - pad), [zb, yb] = zy(v[0] - pad, h[1] + pad);
      path.moveTo(za, ya); path.lineTo(zb, ya); path.lineTo(zb, yb); path.lineTo(za, yb); path.closePath(); return path;
    };
    const frames = [];
    for (const port of PORTS) {
      if (port.rect) {
        const {v, h} = faceRect(port.rect), pad = port.kind === 'rj45' ? 1.8 : port.kind === 'button' ? .8 : .7;
        plate.holes.push(opening(new T.Path(), v, h, pad));
        if (['usb-a', 'usb-c', 'rj45'].includes(port.kind)) {
          const frame = opening(new T.Shape(), v, h, pad + 1); frame.holes.push(opening(new T.Path(), v, h, pad));
          frames.push(frame);
        }
      } else {
        const [x, y, d] = port.circle, [z, yy] = zy(panelV(x), panelH(y));
        plate.holes.push(new T.Path().absarc(z, yy, d / 2 / PANEL.scale + .6, 0, Math.PI * 2, true));
      }
    }
    // The shape is drawn in (z, y); a quarter turn about Y lays it on the rear
    // face with z and y where they belong.
    const toRear = new T.Matrix4().makeRotationY(-Math.PI / 2);
    const g = new T.ExtrudeGeometry(plate, {depth: .8, bevelEnabled: false, curveSegments: 16});
    g.applyMatrix4(toRear); put(shieldFace, g, at(SHIELD_FACE + .8, 0, 0));
    for (const frame of frames) {
      const f = new T.ExtrudeGeometry(frame, {depth: .3, bevelEnabled: false});
      f.applyMatrix4(toRear); put(silver, f, at(SHIELD_FACE, 0, 0));
    }
    marking('AORUS', 20, 4, [SHIELD_FACE - .35 - BOARD_REAR, 14.5, 1.6], [0, -Math.PI / 2, -Math.PI / 2], {color: '#9da3a8', font: 'italic 800 64px system-ui,sans-serif'});
  }

  for (const [m, parts] of batches) {
    const mesh = new T.Mesh(mergeGeometries(T, parts), m);
    mesh.name = `Board · ${m.name}`; mesh.castShadow = m !== diffuser; mesh.receiveShadow = true;
    root.add(mesh);
  }
  return {root, markings, sockets};
}
