// An ATX board in the Corsair 7000D AIRFLOW, built headless with the bundled
// three.js: the MSI B550 TOMAHAWK MAX WIFI made with ATX_DATUM_7000D sits on
// the case's standoffs (each of its nine holes over one, where Corsair's white
// glass-off render shows them), its I/O shield fills the I/O window in the
// floor of the pocket at the back, its slots line up with the eight covers,
// the pocket's floor stands where Corsair's quick start drawing puts the slot
// covers, and nothing of the board runs into the case.
import test from 'node:test';
import assert from 'node:assert/strict';

const assets = new URL('../ledlab/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {createCase7000D, CASE_7000D_BODY, CASE_7000D_MOUNTS, ATX_DATUM_7000D: DATUM, STANDOFFS_7000D, SLOT_PLANE_7000D, SLOT_COVERS_7000D, IO_WINDOW_7000D,
  VERTICAL_SLOTS_7000D} = await import(new URL('case-7000d.js', assets));
const {createB550Tomahawk, b550Point, B550_HOLES, B550_IO_SHIELD, B550_PCIE_SLOTS, B550_DIMENSIONS} = await import(new URL('case-board-b550tomahawk.js', assets));
// The X570 AORUS XTREME and the FRAME 5000D's covers (case-board.js, case-model.js), which real cards fit.
const {BOARD_TOP, PCIE_SLOTS} = await import(new URL('case-board.js', assets));
const {SLOT_COVERS} = await import(new URL('case-model.js', assets));
const REAR = CASE_7000D_BODY.rear, INCH = 25.4;

const model = createCase7000D(T);
model.root.updateMatrixWorld(true);
const board = createB550Tomahawk(T, {datum: DATUM});
board.root.updateMatrixWorld(true);
// The case's own meshes without the panels a view takes off to see in.
const off = [model.panels.glass, model.panels.cable, model.panels.front, model.panels.top];
const caseMeshes = [];
model.root.traverse(o => {if (!o.isMesh) return; for (let p = o; p; p = p.parent) if (off.includes(p)) return; caseMeshes.push(o);});
const boardMeshes = [];
board.root.traverse(o => {if (o.isMesh) boardMeshes.push(o);});
const ray = new T.Raycaster();
const first = (meshes, from, dir) => {ray.set(new T.Vector3(...from), new T.Vector3(...dir).normalize()); return ray.intersectObjects(meshes, false)[0];};
const fromGlass = (x, y) => first(caseMeshes, [x, y, 300], [0, 0, -1]);
const fromBehind = (y, z) => first(caseMeshes, [-500, y, z], [1, 0, 0]);
const near = (a, b, tolerance, what) => assert.ok(Math.abs(a - b) <= tolerance, `${what}: ${a} against ${b}`);
const FLOOR_FACE = SLOT_PLANE_7000D - .9;

test("each of the board's nine holes is over a standoff, and the standoffs are where Corsair's render shows them", () => {
  // The standoffs Corsair fits, traced on its white glass-off render
  // (7000D_AIRFLOW_WHITE_12): each dark hexagon's middle, turned back to the
  // tray's depth through the render's camera and laid in the model's frame
  // by the five traced on the black render (G, H, K, L, M).
  const traced = {A: [-233.47, 193.5], B: [-233.5, 272.29], C: [-233.47, 318.06], F: [-210.57, 475.71], G: [-78.65, 193.44], H: [-78.65, 318.09],
    J: [-78.62, 475.71], K: [-6.33, 193.44], L: [-6.33, 318.09], M: [-6.33, 475.74]};
  assert.deepEqual(Object.keys(STANDOFFS_7000D).sort(), Object.keys(traced).sort());
  for (const [name, [x, y]] of Object.entries(traced)) {
    near(STANDOFFS_7000D[name][0], x, .3, `standoff ${name} across`); near(STANDOFFS_7000D[name][1], y, .3, `standoff ${name} up`);
  }
  // The board's holes: each over its standoff, its back on the standoff's top.
  assert.deepEqual(Object.keys(B550_HOLES).sort(), ['A', 'C', 'F', 'G', 'H', 'J', 'K', 'L', 'M']);
  for (const [name, [x, y, z]] of Object.entries(board.holes)) {
    const [sx, sy] = STANDOFFS_7000D[name];
    assert.ok(Math.hypot(x - sx, y - sy) < .01, `hole ${name} at ${x}, ${y}; its standoff at ${sx}, ${sy}`);
    // Looking down on it from the glass side, past the thread's mark: the standoff's top.
    const top = fromGlass(x + 2, y).point.z;
    near(top, DATUM.tray + 6.35, .05, `the standoff's top under hole ${name}`);
    near(z, top, .05, `the board's back at hole ${name}`);
  }
  // B, the tenth, is where some ATX boards have a hole; this board has none
  // there and rests on it.
  for (const [u, v] of Object.values(B550_HOLES)) {
    const [x, y] = b550Point(DATUM, u, v);
    assert.ok(Math.hypot(x - STANDOFFS_7000D.B[0], y - STANDOFFS_7000D.B[1]) > 20, 'no hole at B');
  }
  near(fromGlass(STANDOFFS_7000D.B[0] + 2, STANDOFFS_7000D.B[1]).point.z, DATUM.tray + 6.35, .05, 'the standoff at B');
  // Where the white render shows raised rings round a hole (beside F and
  // J), a low ring stands, no standoff.
  for (const [x, y] of [[-219.2, 468.4], [-88, 475.3]]) {
    const z = fromGlass(x + 3, y).point.z;
    assert.ok(z > DATUM.tray && z < DATUM.tray + 1.5, `a ring at ${x}, ${y}: ${z}`);
  }
});

test('the I/O shield fills the I/O window, which is cut in the floor of the pocket at the back', () => {
  // The window is ATX's aperture where the datum puts it, as is the board's shield.
  const {v, h, face} = B550_IO_SHIELD;
  const [, yTop, zFoot] = b550Point(DATUM, 0, v[0], h[0]), [, yBottom, zTop] = b550Point(DATUM, 0, v[1], h[1]);
  near(IO_WINDOW_7000D.y[0], yBottom, .01, 'window bottom'); near(IO_WINDOW_7000D.y[1], yTop, .01, 'window top');
  near(IO_WINDOW_7000D.z[0], zFoot, .01, 'window foot'); near(IO_WINDOW_7000D.z[1], zTop, .01, 'window top edge across');
  // The shield's plate fills it, a quarter of a millimetre in from its edges,
  // its face in the floor's outer face.
  const plate = new T.Box3();
  for (const mesh of boardMeshes.filter(m => m.material.name === 'I/O shield')) plate.expandByObject(mesh);
  near(plate.min.x, DATUM.rear + face, .15, 'the plate\'s face'); near(DATUM.rear + face, FLOOR_FACE, .05, 'the plate\'s face in the floor\'s face');
  near(plate.min.y, IO_WINDOW_7000D.y[0] + .25, .05, 'plate bottom'); near(plate.max.y, IO_WINDOW_7000D.y[1] - .25, .05, 'plate top');
  near(plate.min.z, IO_WINDOW_7000D.z[0] + .25, .05, 'plate foot'); near(plate.max.z, IO_WINDOW_7000D.z[1] - .25, .05, 'plate top across');
  // From behind: the window is open in the case alone; a millimetre outside
  // each of its edges is the floor round it.
  const [y0, y1] = IO_WINDOW_7000D.y, [z0, z1] = IO_WINDOW_7000D.z, ym = (y0 + y1) / 2, zm = (z0 + z1) / 2;
  const through = fromBehind(ym, zm);
  assert.ok(!through || through.point.x > SLOT_PLANE_7000D + 1, `open: ${through?.point.x}`);
  for (const [y, z, edge] of [[y1 + 1, zm, 'above'], [ym, z0 - 1, 'on the tray\'s side'], [ym, z1 + 1, 'on the glass side'], [y0 - 1, -70, 'below']]) {
    near(fromBehind(y, z).point.x, FLOOR_FACE, .05, `the floor ${edge} the window`);
  }
});

test("the board's slots line up with the eight covers, as the FRAME 5000D's board does with its own", () => {
  // On the X570 AORUS XTREME in the FRAME 5000D the x16 slot's middle stands 6.6 mm above its cover's.
  const offset = BOARD_TOP - PCIE_SLOTS.PCIEX16 - SLOT_COVERS[1];
  near(offset, 6.6, .05, 'the FRAME 5000D\'s board');
  // MSI's four slots are at ATX slot positions 2, 4, 5 and 7: the covers 2, 4, 5 and 7.
  for (const [name, position] of Object.entries({PCI_E1: 2, PCI_E2: 4, PCI_E3: 5, PCI_E4: 7})) {
    const y = DATUM.top - B550_PCIE_SLOTS[name];
    near(y - SLOT_COVERS_7000D[position - 1], offset, 1, `${name} over cover ${position}`);
  }
  // The covers stand on the floor's inner face, ATX's 2.1 mm behind the
  // board's rear edge, where a card's bracket goes.
  near(DATUM.rear - SLOT_PLANE_7000D, 2.1, 1e-9, 'the slot plane');
  for (const yc of SLOT_COVERS_7000D) near(fromBehind(yc, -70).point.x, SLOT_PLANE_7000D + .2, .05, `the cover at ${yc}`);
});

test("the pocket is 17.8 mm deep, as Corsair's drawing and renders have it; the rest of the back stays in the back face", () => {
  // Between two covers, the floor's bridge; beside the pocket, the back face.
  near(fromBehind((SLOT_COVERS_7000D[0] + SLOT_COVERS_7000D[1]) / 2, -70).point.x, FLOOR_FACE, .05, 'a bridge between two covers');
  near(fromBehind(300, -95).point.x, REAR, .05, 'the back face beside the pocket');
  near(FLOOR_FACE - REAR, 17.8, .01, 'the pocket\'s depth');
  // Corsair's quick start guide (49-002326), its side drawing laid on its own
  // nine ATX standoff marks (each within 0.3 mm of ATX's): the slot covers'
  // brackets 2.1 mm behind the board's rear edge, the back face's outline
  // 22.0 mm behind it, give or take its line's width.
  near(DATUM.rear - REAR, 22, 1.5, 'the back face behind the board\'s edge');
  // Corsair's white glass-off render (7000D_AIRFLOW_WHITE_12), seen through
  // its camera (1085 mm off the glass side's face, level with x -3) laid on
  // the ten standoffs: the covers' holes come out at x -246.2 at their end on
  // the glass side (z 17.6) and x -245.8 at the other (z -66.9). Covers in
  // the back face would have shown 17 mm further back.
  for (const x of [-246.2, -245.8]) near(SLOT_PLANE_7000D + .4, x, 1, 'the covers\' holes in the render');
  // The vertical slots, the rear fan's place and the power supply's plate are in the back face.
  assert.ok(fromBehind(200, VERTICAL_SLOTS_7000D.z[0]).point.x < REAR + 1.5, 'a vertical slot');
  const [fan] = CASE_7000D_MOUNTS.rear.fans[140];
  near(fan[0], REAR + 13.5, 1e-9, 'the rear fan');
  assert.ok(fan[2] - 70 > IO_WINDOW_7000D.z[1] + 2, 'the rear 140 clears the pocket');
});

test('nothing of the board runs into the case: on its standoffs, its I/O in the pocket, clear of the shroud and the cable cover', () => {
  const box = new T.Box3().setFromObject(board.root);
  // Only the shield and what stands out through it are behind the slot
  // plane, and all of that inside the window's outline and the pocket.
  const v = new T.Vector3();
  let behind = 0;
  for (const mesh of boardMeshes) {
    const p = mesh.geometry.attributes.position;
    for (let i = 0; i < p.count; i++) {
      v.fromBufferAttribute(p, i).applyMatrix4(mesh.matrixWorld);
      if (v.x >= SLOT_PLANE_7000D - .01) continue;
      behind++;
      assert.ok(v.x > REAR + 1, `${mesh.name} reaches ${v.x}`);
      assert.ok(v.y >= IO_WINDOW_7000D.y[0] - .01 && v.y <= IO_WINDOW_7000D.y[1] + .01 && v.z >= IO_WINDOW_7000D.z[0] - .01 && v.z <= IO_WINDOW_7000D.z[1] + .01,
        `${mesh.name} at ${v.toArray().map(n => n.toFixed(2))} is outside the window`);
    }
  }
  assert.ok(behind > 0, 'the shield and the antenna sockets stand in the pocket');
  // The PCB's back is on the standoffs, over the tray; the board hangs above
  // the shroud (its top at 149.1) and ends short of the cable cover (from x 25.1).
  const pcb = new T.Box3().setFromObject(boardMeshes.find(m => m.material.name === 'PCB'));
  near(pcb.min.z, DATUM.face - B550_DIMENSIONS.pcb, .01, 'the PCB\'s back');
  near(pcb.min.x, DATUM.rear, .01, 'the PCB\'s rear edge');
  assert.ok(box.min.z > DATUM.tray, `nothing of it reaches the tray: ${box.min.z}`);
  assert.ok(DATUM.top - B550_DIMENSIONS.height > 149.1 + 20, 'above the shroud');
  assert.ok(box.max.x < 25.1 && box.max.x <= DATUM.rear + B550_DIMENSIONS.depth + 1e-6, `front edge at ${box.max.x}`);
  assert.ok(box.max.z < 123.6 - 4 - 30, 'well short of the glass');
  // Its rear edge is ATX's 2.1 mm in front of the slot plane, in front of the covers.
  assert.ok(DATUM.rear > SLOT_PLANE_7000D + 1, 'in front of the covers');
});
