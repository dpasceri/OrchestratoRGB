/**
 * The quick views: the tabs that turn the camera to one thing on the desk.
 *
 * A view is a direction to look from and the things it must show. Its camera
 * is worked out, never typed in: frameView() puts the things in the middle of
 * the part of the page the buttons leave free and as large as they fit, for
 * whatever shape the page has (a desktop window, an iPad in Home Assistant, a
 * phone). The things are boxes read from each model's own size and place
 * (THINGS), so a view follows a thing that moves or grows.
 *
 * Three groups, in the order of the tabs: this PC (through its glass
 * from above, its front, its back), the other PC on the desk (through its glass from the
 * owner's chair, its front and board side) and the desk (everything, the
 * screen, the keyboard, the mouse). No two views of one PC look from nearly
 * the same place (APART). What the two PCs' groups are called is this PC's
 * own word, said in its build (orchestratorgb/pc/build.py, `names`), and the page sets
 * it as text.
 *
 * Millimeters, +X toward the case's front, +Y up, +Z toward the glass, as in
 * case-model.js. Pure numbers and words: no DOM, network, hardware or three.js.
 */
import { CASE_DIMENSIONS } from './case-model.js';
import { PAD_DIMENSIONS, PAD_POSE, padToCase } from './case-mousepad.js';
import { MONITOR_DIMENSIONS, MONITOR_POSE, MONITOR_STAND } from './case-monitor.js';
import { MOUSE_POSE } from './case-mouse.js';
import { TOWER_DIMENSIONS, TOWER_POSES, TOWER_REACH } from './case-towers.js';
import { STAND_DIMENSIONS, STAND_POSE } from './case-stand.js';
import { ANTENNA_DIMENSIONS, ANTENNA_POSE } from './case-antenna.js';
import { KEYBOARD_DIMENSIONS, KEYBOARD_POSE, KEYBOARD_PLUG_REACH } from './case-keyboard.js';
import { PALM_REST_REACH } from './case-palm-rest.js';
import { CASE_7000D_DIMENSIONS } from './case-7000d.js';
import { SECOND_PC_POSE, SECOND_PC_EYES, SECOND_PC_GLASS_MIDDLE } from './case-second-pc.js';
import { BUILD } from './case-build.js';

const RAD = Math.PI / 180;
const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const scaled = (a, k) => [a[0] * k, a[1] * k, a[2] * k];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const unit = a => scaled(a, 1 / Math.hypot(...a));

// A thing as a box in its own model's axes, standing at the model's place.
const box = (min, max, pose = {position: [0, 0, 0], rotationY: 0}) => Object.freeze({min, max, position: pose.position, rotationY: pose.rotationY});

const towerBox = pose => box([-TOWER_REACH, 0, -TOWER_REACH], [TOWER_REACH, TOWER_DIMENSIONS.height, TOWER_REACH], pose);

// Each box holds everything its model draws, measured on the models
// (tests/test_case_views.mjs builds them and checks every box still fits):
// the glow a lit base throws on the desk, a plug, the pad's hub box.
export const THINGS = Object.freeze({
  // The case with its feet and what stands proud of its front and rear.
  pc: box([-CASE_DIMENSIONS.length / 2 - 11, 0, -CASE_DIMENSIONS.width / 2], [CASE_DIMENSIONS.length / 2 + 3, CASE_DIMENSIONS.height, CASE_DIMENSIONS.width / 2]),
  // The headset stand and the glow round its base.
  stand: box([-92, 0, -92], [92, STAND_DIMENSIONS.height, 92], STAND_POSE),
  tower1: towerBox(TOWER_POSES[0]), tower2: towerBox(TOWER_POSES[1]),
  // The antenna and its cable's plug, toward the case.
  antenna: box([-85, 0, -ANTENNA_DIMENSIONS.depth / 2], [ANTENNA_DIMENSIONS.width / 2, ANTENNA_DIMENSIONS.height, ANTENNA_DIMENSIONS.depth / 2], ANTENNA_POSE),
  // The mouse pad, the glow of its edge and the hub box at its back.
  pad: box([-PAD_DIMENSIONS.width / 2 - 40, 0, -PAD_DIMENSIONS.depth / 2 - 49], [PAD_DIMENSIONS.width / 2 + 40, 22, PAD_DIMENSIONS.depth / 2 + 40], PAD_POSE),
  // The monitor from its foot's rear edge to its front, the panel's ends included.
  monitor: box([-MONITOR_DIMENSIONS.width / 2, 0, MONITOR_STAND.foot.back], [MONITOR_DIMENSIONS.width / 2, MONITOR_DIMENSIONS.height, MONITOR_STAND.foot.front], MONITOR_POSE),
  mouse: box([-65, 0, -50], [73, 44, 35], MOUSE_POSE),
  // The keyboard, its dials included, its cable's plug out of the back (its cable is not part of it) and the palm rest on its front.
  keyboard: box([-KEYBOARD_DIMENSIONS.width / 2, 0, -KEYBOARD_DIMENSIONS.depth / 2 - KEYBOARD_PLUG_REACH],
    [KEYBOARD_DIMENSIONS.width / 2, KEYBOARD_DIMENSIONS.height, PALM_REST_REACH], KEYBOARD_POSE),
  // The other PC at the pad's far-left corner: Corsair's 550 mm runs from
  // its front to its hinges' tips, so its size is its whole box.
  secondPc: box([-CASE_7000D_DIMENSIONS.length / 2, 0, -CASE_7000D_DIMENSIONS.width / 2],
    [CASE_7000D_DIMENSIONS.length / 2, CASE_7000D_DIMENSIONS.height, CASE_7000D_DIMENSIONS.width / 2], SECOND_PC_POSE),
});

// A thing's eight corners on the desk; `room` grows the box about its middle
// (sideways and upward, never into the desk).
export function thingCorners(thing, room = 1) {
  const turn = thing.rotationY * RAD, cos = Math.cos(turn), sin = Math.sin(turn), corners = [];
  const mid = [0, 1, 2].map(i => (thing.min[i] + thing.max[i]) / 2), reach = [0, 1, 2].map(i => (thing.max[i] - thing.min[i]) / 2 * room);
  for (let i = 0; i < 8; i++) {
    const x = mid[0] + (i & 1 ? reach[0] : -reach[0]), y = i & 2 ? thing.min[1] + 2 * reach[1] : thing.min[1], z = mid[2] + (i & 4 ? reach[2] : -reach[2]);
    corners.push([thing.position[0] + x * cos + z * sin, thing.position[1] + y, thing.position[2] - x * sin + z * cos]);
  }
  return corners;
}

// A direction to stand in, counted from the owner's chair (the way the monitor
// and the keyboard face): `left` degrees round to the owner's left, toward the
// pad's end away from the case, and `rise` degrees up.
const fromChair = (left, rise) => {
  const a = (PAD_POSE.rotationY - left) * RAD, c = Math.cos(rise * RAD);
  return [Math.sin(a) * c, Math.sin(rise * RAD), Math.cos(a) * c];
};
// Square on to this PC's glass (+Z), `rise` degrees up.
const atGlass = rise => [0, Math.sin(rise * RAD), Math.cos(rise * RAD)];
// The other PC's own axes on the desk (+X its front, +Y up, +Z out of its
// glass), turned as SECOND_PC_POSE turns it: a direction, and a point.
const SECOND_TURN = SECOND_PC_POSE.rotationY * RAD;
const fromSecondPc = ([x, y, z]) => [x * Math.cos(SECOND_TURN) + z * Math.sin(SECOND_TURN), y, -x * Math.sin(SECOND_TURN) + z * Math.cos(SECOND_TURN)];
const onSecondPc = point => add(fromSecondPc(point), SECOND_PC_POSE.position);
// The owner's line of sight to the other PC: from the middle of its glass to
// their eyes at the monitor (case-second-pc.js turns the glass square to it).
const SEAT = unit(sub(padToCase(SECOND_PC_EYES), onSecondPc(SECOND_PC_GLASS_MIDDLE)));

// `from`: the direction the camera stands in, seen from the things. `tall`:
// the same for a page taller than it is wide, where it differs. `show`: what
// must be whole in the picture. `also`: what joins when it costs the picture
// little (ALSO_COST), so a wide page shows the neighbours whole and a narrow
// one keeps its subject large. `cost`: what one of them may cost in place of
// ALSO_COST, by its name. `room`: air round a small thing, as a multiple of its
// size.
export const VIEWS = Object.freeze([
  // This PC through its glass from above: the side row and its X covers,
  // the floor fans over the low row in front of them (no lower view clears
  // it), the low row, the board, the memory and the cards; from higher on a
  // tall page, which has height to spare.
  {id: 'pc', label: '5000 FRAME', group: 'pc', from: atGlass(42), tall: atGlass(52), show: ['pc'], also: ['stand', 'antenna']},
  // The stand and the antenna stand in front of the case: the front view has them whole.
  {id: 'front', label: 'Front', group: 'pc', from: [1, .05, 0], show: ['pc', 'stand', 'antenna']},
  {id: 'back', label: 'Back', group: 'pc', from: [-1, .05, 0], show: ['pc']},
  // The other PC through its glass, along the owner's line of sight from the
  // chair: the cooler with its round screen, the memory, the graphics card
  // upright low, the fans at the radiator, the back fan's edge. Its word is
  // the case's that stands (case-second-pc.js, SECOND_PC_TABS), which the page
  // sets when it builds that PC and again when its map names another case.
  {id: 'second', label: 'Case', group: 'second', from: SEAT, show: ['secondPc']},
  // Its front and its board side alike, from a little above: the front's fans
  // and the board side's, which its glass does not show.
  {id: 'second-front', label: 'Front', group: 'second', from: fromSecondPc([.7, .3, -.7]), show: ['secondPc']},
  // Everything, from the owner's left and above; from higher on a tall page, where the desk's depth fills the height.
  {id: 'desk', label: 'Desk', group: 'desk', from: fromChair(44, 28), tall: fromChair(18, 55), show: ['pc', 'stand', 'antenna', 'pad', 'monitor', 'mouse', 'keyboard', 'secondPc', 'tower1', 'tower2']},
  // The monitor square on from the chair; on a tall page from a little higher, the mat in front of it in the picture.
  // The keyboard in front of it may cost 1.125. With its palm rest it costs
  // 1.11 on an iPad lying down, past ALSO_COST, where it would reach under the
  // bottom bar, the rest under the bar and off the page. At 1.125 the same
  // shapes of page take it in as without the rest, to within 2 px of width
  // (pages 400 to 1440 px high, with the bars or without); a desktop window
  // (1.18) still leaves it out and keeps the monitor large.
  {id: 'screen', label: 'Screen', group: 'desk', from: fromChair(0, 5), tall: fromChair(0, 22), show: ['monitor'], also: ['keyboard', 'mouse'], cost: {keyboard: 1.125}},
  // Down onto the keys from the chair.
  {id: 'keyboard', label: 'Keyboard', group: 'desk', from: fromChair(0, 52), show: ['keyboard'], room: 1.25},
  {id: 'mouse', label: 'Mouse', group: 'desk', from: fromChair(28, 34), show: ['mouse'], room: 1.7},
].map(view => Object.freeze(view)));
// The groups of tabs, in their order, each with what it is called (the page's `aria-label` of it).
export const GROUPS = Object.freeze([{id: 'pc', label: BUILD.names['this-pc']}, {id: 'second', label: BUILD.names['other-pc']}, {id: 'desk', label: 'The desk'}]
  .map(group => Object.freeze(group)));
export const HOME_VIEW = 'pc';
export const viewById = id => VIEWS.find(view => view.id === id);
// How near and how far the camera may stand from the point it orbits: near
// enough for the mouse, far enough for the whole desk on a narrow phone.
export const ORBIT = Object.freeze({near: 360, far: 14000});
// The least angle, in degrees, between the lines of sight of two views of the
// same PC, on any page: two views nearer than that show much the same, and
// one of them adds little. This PC's three views stand at least 87° apart
// (tests/test_case_views.mjs holds this).
export const APART = 60;

// How much farther back the camera may stand to take a view's `also` in.
export const ALSO_COST = 1.1;
// Air between the things and the free part of the page, as a share of it.
export const VIEW_AIR = .035;

/**
 * Where the camera stands to show `points` from `direction`: each point
 * inside the free part of the page, the group in its middle and as large as
 * it fits. `free` is that part's distance from each edge of the page as a
 * share of the page (the bars' heights). Returns the camera's position, the
 * point it orbits (on its line of sight, at the depth of the group's middle),
 * the distance between them and `reach`, the farthest point's.
 *
 * The camera's axes are the ones lookAt() builds with +Y up, so `direction`
 * must not be straight up or down.
 */
export function frameView({direction, points, aspect, fov = 30, free = {}, air = VIEW_AIR}) {
  const back = unit(direction), right = unit(cross([0, 1, 0], back)), up = cross(back, right);
  const tanV = Math.tan(fov * RAD / 2), tanH = tanV * aspect, edge = share => 1 - 2 * Math.min(.45, (share ?? 0) + air);
  const tR = tanH * edge(free.right), tL = tanH * edge(free.left), tT = tanV * edge(free.top), tB = tanV * edge(free.bottom);
  let A = -Infinity, B = -Infinity, C = -Infinity, D = -Infinity, near = -Infinity, far = Infinity;
  for (const p of points) {
    const x = dot(p, right), y = dot(p, up), z = dot(p, back);
    A = Math.max(A, x + tR * z); B = Math.max(B, -x + tL * z); C = Math.max(C, y + tT * z); D = Math.max(D, -y + tB * z);
    near = Math.max(near, z); far = Math.min(far, z);
  }
  // The side that is tighter sets how far back the camera stands; along the
  // other the group sits in the middle of the room it is left.
  const z = Math.max((A + B) / (tR + tL), (C + D) / (tT + tB));
  const x = (A - tR * z + tL * z - B) / 2, y = (C - tT * z + tB * z - D) / 2;
  const position = add(add(scaled(right, x), scaled(up, y)), scaled(back, z));
  const distance = z - (near + far) / 2;
  return {position, target: add(position, scaled(back, -distance)), distance, reach: z - far};
}

/**
 * A view's camera for a page of this shape: frameView() of what it shows,
 * its `also` taken in one by one while the camera stands no more than
 * ALSO_COST times as far from the subject as without them (a thing the view
 * names in `cost`, that many times).
 */
export function viewPose(view, {aspect, fov = 30, free = {}, things = THINGS} = {}) {
  const direction = aspect < 1 && view.tall ? view.tall : view.from;
  const corners = names => names.flatMap(name => thingCorners(things[name], view.room ?? 1));
  let points = corners(view.show), pose = frameView({direction, points, aspect, fov, free});
  // How far the camera stands from the subject's middle, whatever else is in the picture.
  const back = unit(direction), depths = points.map(p => dot(p, back)), middle = (Math.max(...depths) + Math.min(...depths)) / 2;
  const alone = dot(pose.position, back) - middle;
  for (const name of view.also ?? []) {
    const wider = [...points, ...thingCorners(things[name])], next = frameView({direction, points: wider, aspect, fov, free});
    if (dot(next.position, back) - middle <= alone * (view.cost?.[name] ?? ALSO_COST)) {points = wider; pose = next;}
  }
  return pose;
}
