// The 3D page reads one PC's composition from its build: the module ./case-build.js, which
// the viewer writes from the PC's checked build (fan_map.build_module). In the repository
// that file holds the sample build, so that the page's files load from the folder.
//
// Held here: with the sample build the page's files export the sample's numbers; and a
// build that says otherwise is what they export: where the things on the desk stand, what
// is worked out from those places, which graphics card is in which slot, what stands in
// the other PC on the desk, and the words that are one PC's own. Each other build is tried on a copy
// of the page's files in a folder of the test's own, beside a case-build.js written for it
// the way the viewer writes one. Nothing here asks a viewer or opens a device.
//
// tests/test_case_build.py holds the names of a build against the page's files, and that a
// build's words reach the page as text; tests/test_fan_map.py what the viewer answers.
import test, {after} from 'node:test';
import assert from 'node:assert/strict';
import {copyFileSync, mkdtempSync, readdirSync, readFileSync, rmSync, writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';

const assets = new URL('../ledlab/', import.meta.url);
const T = await import(new URL('vendor/three/three.module.min.js', assets));
const {BUILD} = await import(new URL('case-build.js', assets));
const SAMPLE = JSON.parse(readFileSync(new URL('sample-build.json', assets), 'utf8'));
const FILES = readdirSync(assets).filter(name => name.endsWith('.js') && name !== 'case-build.js');

// The page's files beside a build of the test's own: `said` is laid over the sample, part by
// part, as a PC's build.json is. Returns what loads a file of that page.
const folders = [];
after(() => {for (const folder of folders) rmSync(folder, {recursive: true, force: true});});
function pageOf(said) {
  const build = Object.fromEntries(Object.entries(BUILD).map(([part, names]) => [part, {...names, ...said[part]}]));
  const folder = mkdtempSync(join(tmpdir(), 'case-build-'));
  folders.push(folder);
  for (const name of FILES) copyFileSync(new URL(name, assets), join(folder, name));
  writeFileSync(join(folder, 'case-build.js'), `// A build made up for a test.\nexport const BUILD = ${JSON.stringify(build)};\n`);
  const load = name => import(pathToFileURL(join(folder, name)));
  return {build, load};
}
const near = (a, b, tolerance, what) => assert.ok(Math.abs(a - b) <= tolerance, `${what}: ${a} against ${b}`);
const finite = (values, what) => assert.ok(values.flat(3).every(Number.isFinite), `${what}: ${JSON.stringify(values)}`);
const pose = value => ({position: [...value.position], rotationY: value.rotationY});

test('the file in the repository is the sample build, whole', () => {
  assert.deepEqual(BUILD, SAMPLE);
  assert.deepEqual(Object.keys(BUILD), Object.keys(SAMPLE));
  const text = readFileSync(new URL('case-build.js', assets), 'utf8').split('\n');
  assert.equal(text.length, 3); assert.ok(text[0].startsWith('// ') && text[1].startsWith('export const BUILD = {') && text[2] === '');
});

test('with the sample build the page holds what its files held', async () => {
  const at = name => import(new URL(name, assets));
  const {STAND_POSE} = await at('case-stand.js'), {ANTENNA_POSE, ANTENNA_INFO} = await at('case-antenna.js');
  const {PAD_POSE, PAD_DIMENSIONS} = await at('case-mousepad.js'), {MOUSE_POSE} = await at('case-mouse.js');
  assert.deepEqual(pose(STAND_POSE), {position: [510, 0, 80], rotationY: 0});
  assert.deepEqual(pose(ANTENNA_POSE), {position: [561, 0, -80], rotationY: 0});
  assert.deepEqual(pose(PAD_POSE), {position: [-825, 0, 805], rotationY: 85});
  assert.deepEqual(pose(MOUSE_POSE), {position: [-611, PAD_DIMENSIONS.height, 312], rotationY: 155});
  for (const held of [STAND_POSE, ANTENNA_POSE, PAD_POSE, MOUSE_POSE]) assert.ok(Object.isFrozen(held));
  // What is worked out from the pad's place, to the last digit.
  const {KEYBOARD_POSE} = await at('case-keyboard.js'), {MONITOR_POSE} = await at('case-monitor.js');
  assert.deepEqual(pose(KEYBOARD_POSE), {position: [-694.0003972009355, 4, 816.460980171317], rotationY: 85});
  assert.deepEqual(pose(MONITOR_POSE), {position: [-955.9998610071709, 4, 793.5389972384008], rotationY: 85});
  const second = await at('case-second-pc.js');
  assert.deepEqual([second.EYE_DISTANCE, second.SECOND_PC_GAP], [750, 12]);
  assert.deepEqual(pose(second.SECOND_PC_POSE), {position: [-1092.3254606725395, 0, 1678.8104781861437], rotationY: 133.40354874603713});
  assert.deepEqual([...second.SECOND_PC_PARTS], ['board', 'memory', 'cooler', 'graphics card']);
  assert.deepEqual({...second.SECOND_PC_INFO}, {model: 'Corsair 7000D AIRFLOW', kind: 'PC case · Corsair',
    about: 'The other PC on the desk, in a Corsair 7000D AIRFLOW full tower with an HX1200i SHIFT power supply.'});
  assert.equal(ANTENNA_INFO.about, 'A Z-Wave radio on a USB cable. A home automation system reaches the home\'s Z-Wave devices through it.');
  const {SECOND_COOLER_SAID} = await at('case-second-cooler.js');
  assert.deepEqual({...SECOND_COOLER_SAID}, {head: 'rear', tubesAt: 'front'});
  const {GROUPS} = await at('case-views.js');
  assert.deepEqual(GROUPS.map(group => [group.id, group.label]), [['pc', 'This PC'], ['second', 'The other PC'], ['desk', 'The desk']]);
  const {GPUS, FITTED_COVERS} = await at('case-gpus.js'), {CARD_DRAWS} = await at('case-desk.js');
  assert.deepEqual(GPUS.map(card => ({...card, covers: [...card.covers]})), [{id: 'gpu-1', model: 'turbo', slot: 'PCIEX16', covers: [2, 3]},
    {id: 'gpu-2', model: 'turbo', slot: 'PCIEX8', covers: [5, 6]}, {id: 'gpu-3', model: 'powercolor', slot: 'PCIEX4', covers: [7, 8]}]);
  assert.ok(Object.isFrozen(GPUS) && GPUS.every(card => Object.isFrozen(card) && Object.isFrozen(card.covers)));
  assert.deepEqual([...FITTED_COVERS], [1, 4]);
  assert.deepEqual({...CARD_DRAWS}, {PCIEX16: 'card-top', PCIEX8: 'card-middle', PCIEX4: 'card-bottom'});
});

test('a build that says otherwise is what the page stands on the desk', async () => {
  const {build, load} = pageOf({poses: {stand: [400, -300, 90], antenna: [620.5, 40, -45], pad: [-700, 900, 60], mouse: [-500, 950, -30]},
    distances: {keyboard: 120, eyes: 600, 'second-pc': 40}});
  const {STAND_POSE} = await load('case-stand.js'), {ANTENNA_POSE} = await load('case-antenna.js');
  const {PAD_POSE, PAD_DIMENSIONS, caseToPad} = await load('case-mousepad.js'), {MOUSE_POSE} = await load('case-mouse.js');
  assert.deepEqual(pose(STAND_POSE), {position: [400, 0, -300], rotationY: 90});
  assert.deepEqual(pose(ANTENNA_POSE), {position: [620.5, 0, 40], rotationY: -45});
  assert.deepEqual(pose(PAD_POSE), {position: [-700, 0, 900], rotationY: 60});
  assert.deepEqual(pose(MOUSE_POSE), {position: [-500, PAD_DIMENSIONS.height, 950], rotationY: -30}, 'it lies on the pad: its height is the pad\'s');
  // What lies on the pad goes with the pad, and the keyboard as far in from its front edge as the build says.
  const {KEYBOARD_POSE, KEYBOARD_DIMENSIONS} = await load('case-keyboard.js'), {MONITOR_POSE} = await load('case-monitor.js');
  const keys = caseToPad(KEYBOARD_POSE.position), screen = caseToPad(MONITOR_POSE.position);
  near(keys[0], 0, 1e-9, 'the keyboard on the pad\'s centre line'); near(screen[0], 0, 1e-9, 'the monitor on the pad\'s centre line');
  near(PAD_DIMENSIONS.depth / 2 - (keys[2] + KEYBOARD_DIMENSIONS.depth / 2), build.distances.keyboard, 1e-9, 'the keyboard\'s front edge in from the pad\'s');
  assert.deepEqual([KEYBOARD_POSE.rotationY, MONITOR_POSE.rotationY], [60, 60]);
  // The other PC: its front corner the build's length out from the pad's far-left corner, on the corner's diagonal,
  // and its glass square to the eyes, which are the build's length in front of the monitor's glass.
  const second = await load('case-second-pc.js');
  assert.deepEqual([second.EYE_DISTANCE, second.SECOND_PC_GAP], [600, 40]);
  const turn = second.SECOND_PC_POSE.rotationY * Math.PI / 180, [fx, , fz] = second.SECOND_PC_FRONT_CORNER, [px, , pz] = second.SECOND_PC_POSE.position;
  const corner = caseToPad([px + fx * Math.cos(turn) + fz * Math.sin(turn), 0, pz - fx * Math.sin(turn) + fz * Math.cos(turn)]);
  near(corner[0] - second.SECOND_PC_CORNER[0], -40 / Math.SQRT2, 1e-6, 'to the left'); near(corner[2] - second.SECOND_PC_CORNER[2], -40 / Math.SQRT2, 1e-6, 'to the back');
  const eyes = caseToPad(MONITOR_POSE.position);
  near(second.SECOND_PC_EYES[0], eyes[0], 1e-9, 'the eyes on the monitor\'s centre line'); near(second.SECOND_PC_EYES[2] - eyes[2], 600, 1e-9, 'in front of its glass');
  const [gx, , gz] = second.SECOND_PC_GLASS_MIDDLE, middle = caseToPad([px + gx * Math.cos(turn) + gz * Math.sin(turn), 0, pz - gx * Math.sin(turn) + gz * Math.cos(turn)]);
  const sight = [middle[0] - second.SECOND_PC_EYES[0], middle[2] - second.SECOND_PC_EYES[2]], length = Math.hypot(...sight);
  near(sight[0] / length, second.SECOND_PC_SIGHT[0], 1e-9, 'the line of sight, across'); near(sight[1] / length, second.SECOND_PC_SIGHT[2], 1e-9, 'the line of sight, away');
  // The tabs frame the things where they stand now.
  const {THINGS, VIEWS, viewPose} = await load('case-views.js');
  assert.deepEqual([[...THINGS.stand.position], THINGS.stand.rotationY, [...THINGS.pad.position], THINGS.mouse.rotationY], [[400, 0, -300], 90, [-700, 0, 900], -30]);
  assert.deepEqual([...THINGS.secondPc.position], [...second.SECOND_PC_POSE.position]);
  for (const view of VIEWS) for (const aspect of [16 / 9, 390 / 680]) {
    const camera = viewPose(view, {aspect});
    finite([camera.position, camera.target, camera.distance, camera.reach], `${view.id} at ${aspect.toFixed(2)}`);
  }
});

test('a build that says otherwise is which card the page stands in which slot', async () => {
  const {load} = pageOf({cards: {'card-top': 'powercolor', 'card-middle': 'powercolor', 'card-bottom': 'turbo'}});
  const {GPUS, GPU_MODELS, FITTED_COVERS, createCaseGpus, gpuInfo} = await load('case-gpus.js'), {deskPlan, CARD_DRAWS} = await load('case-desk.js');
  assert.deepEqual(GPUS.map(card => [card.id, card.model, card.slot, [...card.covers]]),
    [['gpu-1', 'powercolor', 'PCIEX16', [2, 3]], ['gpu-2', 'powercolor', 'PCIEX8', [5, 6]], ['gpu-3', 'turbo', 'PCIEX4', [7, 8]]]);
  assert.deepEqual([...FITTED_COVERS], [1, 4], 'a card takes its slot\'s covers whichever card it is');
  assert.deepEqual(GPUS.map(card => gpuInfo(card).model), [GPU_MODELS.powercolor.name, GPU_MODELS.powercolor.name, GPU_MODELS.turbo.name]);
  // A config that names one drawing has that slot's card, and it is the build's.
  const plan = deskPlan({parts: ['twelve-fans'], draws: ['frame-5000d', 'board', 'card-top', 'card-bottom']});
  assert.deepEqual(plan.cards.map(card => [CARD_DRAWS[card.slot], card.model]), [['card-top', 'powercolor'], ['card-bottom', 'turbo']]);
  const built = createCaseGpus(T, plan.cards);
  assert.deepEqual(built.cards.map(card => [card.id, card.root.name]), [['gpu-1', `gpu-1 · ${GPU_MODELS.powercolor.name}`], ['gpu-3', `gpu-3 · ${GPU_MODELS.turbo.name}`]]);
});

test('a card this page has no model of leaves its slot empty, and the page stands', async () => {
  // The viewer checks every name (ledlab/build.py), so this is a page older than its viewer; `constructor` and
  // `__proto__` are names every object has, which are no card's.
  for (const model of ['a-card-of-2031', 'constructor', '__proto__', 'hasOwnProperty']) {
    const {load} = pageOf({cards: {'card-middle': model}});
    const {GPUS, FITTED_COVERS, createCaseGpus} = await load('case-gpus.js'), {deskPlan} = await load('case-desk.js');
    assert.deepEqual(GPUS.map(card => card.id), ['gpu-1', 'gpu-3'], model);
    assert.deepEqual([...FITTED_COVERS], [1, 4, 5, 6], model);
    const plan = deskPlan({parts: [], draws: ['frame-5000d', 'board', 'card-top', 'card-middle', 'card-bottom']});
    assert.equal(createCaseGpus(T, plan.cards).cards.length, 2, model);
  }
});

test('a build that says otherwise is what stands in the other PC', async () => {
  const {load} = pageOf({'second-pc': {supply: 'none', 'cable-cover': 'on', cooler: 'none', card: 'none', head: 'front', tubes: 'rear'},
    about: {'second-pc': 'The <b>other</b> PC & its "case".'}});
  const {createSecondPC, secondPcStatus, SECOND_PC_PARTS, SECOND_PC_INFO, SECOND_PC_FITS} = await load('case-second-pc.js');
  assert.deepEqual([...SECOND_PC_PARTS], ['board', 'memory']);
  assert.equal(SECOND_PC_INFO.about, 'The <b>other</b> PC & its "case".', 'a line is kept as it is said: the page writes it as text');
  assert.deepEqual({...(await load('case-second-cooler.js')).SECOND_COOLER_SAID}, {head: 'front', tubesAt: 'rear'});
  const said = [], warn = console.warn;
  console.warn = (...words) => said.push(words.join(' '));
  let built;
  try {built = createSecondPC(T);} finally {console.warn = warn;}
  assert.deepEqual(said, [], 'a part the build does not name is not a part that could not be drawn');
  assert.deepEqual([...built.parts], ['board', 'memory']);
  assert.deepEqual([built.board !== null, built.ram !== null, built.cooler, built.card, built.supply], [true, true, null, null, null]);
  assert.equal(built.drawing, '7000d'); assert.equal(built.info.about, 'The <b>other</b> PC & its "case".');
  // The case is as it comes where no card stands on its bracket, its cable cover on, and the board keeps its own
  // brackets where no cooler takes their place: more stands of each than in the sample's.
  const count = root => {let meshes = 0; root.traverse(object => {if (object.isMesh) meshes += object.geometry.index ? object.geometry.index.count : object.geometry.attributes.position.count;}); return meshes;};
  const sample = (await import(new URL('case-second-pc.js', assets))).createSecondPC(T);
  assert.ok(count(built.board.root) > count(sample.board.root), 'the board with its brackets');
  assert.equal(count(built.ram.root), count(sample.ram.root));
  assert.match(secondPcStatus({live: true}, 2, built.parts).where, /Its board and memory stand in it\.$/);
  assert.deepEqual(Object.keys(SECOND_PC_FITS), Object.keys(BUILD['second-pc']));
  // With no cooler of its own named, its 7000D is given the head its map places, as a case alone is; the sample's,
  // which has its own cooler, is never given one.
  const titan = {name: 'C0DE-13', kind: 'titan', lights: 20, at: [-109.95, 390.5, -10.77], up: [0, 1, 0], out: [0, 0, 1]};
  assert.equal(built.head, null);
  assert.equal(built.dress('7000d', [titan]), true);
  assert.deepEqual([built.head !== null, built.head?.root.parent === built.root, built.late.length], [true, true, 1]);
  assert.equal(sample.dress('7000d', [titan]), false);
  assert.deepEqual([sample.head, sample.late.length], [null, 0]);
});

test('what stands on the other PC\'s board is drawn only where the build names the board, and a bare case says so plainly', async () => {
  const {load} = pageOf({'second-pc': {board: 'none'}});
  const {createSecondPC, secondPcStatus, SECOND_PC_PARTS} = await load('case-second-pc.js');
  assert.deepEqual([...SECOND_PC_PARTS], []);
  const built = createSecondPC(T);
  assert.deepEqual([built.board, built.ram, built.cooler, built.card, built.supply !== null, [...built.parts]], [null, null, null, null, true, []]);
  assert.deepEqual(secondPcStatus(null, 0, built.parts), {state: 'unknown', text: 'Its case is drawn', where: 'Its fans are not on this page yet. Nothing else of it is drawn.'});
  assert.equal(secondPcStatus({live: true}, 1, built.parts).where, '1 fan stands where its map puts them, lit as that PC lights them. Nothing else of it is drawn.');
});

test('a build that says otherwise is what the page calls its two PCs\' groups of tabs, word for word', async () => {
  const names = {'this-pc': 'The <i>big</i> one', 'other-pc': 'Its "twin" & co'};
  const {load} = pageOf({names});
  const {GROUPS} = await load('case-views.js'), {deskPlan} = await load('case-desk.js');
  assert.deepEqual(GROUPS.map(group => [group.id, group.label]), [['pc', names['this-pc']], ['second', names['other-pc']], ['desk', 'The desk']]);
  assert.ok(Object.isFrozen(GROUPS) && GROUPS.every(group => Object.isFrozen(group)));
  // The page's plan hands them on as they are; the page sets them as text (tests/test_case_build.py).
  const plan = deskPlan({parts: [], draws: ['frame-5000d', 'second-pc']});
  assert.deepEqual(plan.groups.map(group => group.label), [names['this-pc'], names['other-pc'], 'The desk']);
});

test('at the edges of what a build may say every place is still a number', async () => {
  // The furthest a checked build goes (ledlab/build.py: DESK_REACH, TURN), each way.
  for (const [reach, turn, length] of [[5000, 360, 0], [-5000, -360, 5000], [5000, -360, 5000], [0, 0, 0]]) {
    const {load} = pageOf({poses: {stand: [reach, -reach, turn], antenna: [-reach, reach, -turn], pad: [reach, reach, turn], mouse: [-reach, -reach, turn]},
      distances: {keyboard: length, eyes: length, 'second-pc': length}});
    const what = `${reach}, ${turn}, ${length}`;
    const {KEYBOARD_POSE} = await load('case-keyboard.js'), {MONITOR_POSE} = await load('case-monitor.js'), second = await load('case-second-pc.js');
    for (const held of [KEYBOARD_POSE, MONITOR_POSE, second.SECOND_PC_POSE]) finite([held.position, held.rotationY], what);
    finite([second.SECOND_PC_EYES, second.SECOND_PC_SIGHT], what);
    assert.ok(Math.abs(second.SECOND_PC_POSE.rotationY) <= 180, what);
    const {VIEWS, viewPose} = await load('case-views.js');
    for (const view of VIEWS) {
      const camera = viewPose(view, {aspect: 390 / 680});
      finite([camera.position, camera.target, camera.distance, camera.reach], `${what}: ${view.id}`);
    }
  }
});
