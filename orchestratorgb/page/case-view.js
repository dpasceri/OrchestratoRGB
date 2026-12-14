// The live view of a PC and its desk, on a dark floor: whatever of the
// project's drawings this PC has, and nothing else. The viewer says what that
// is before anything is built (case-desk.js: the PC's config names its parts
// and the things it only draws), and each thing below is built only where it
// stands: the FRAME 5000D with its twelve RGB fans and its front strip, in it
// its HX1500i, the X570 AORUS XTREME with its RAM, its processor and its
// graphics cards; the ZWA-2 antenna and the ST100 headset stand; the MM700
// mouse pad with the NIGHTSWORD on it, the
// LG 39GX950B monitor at the pad's back edge (its glass black, softly lit or
// playing a basic copy of the theme's screen saver, by what the stream's
// screen event says) and the GALLEON 100 SD keyboard in front of it (where
// each stands on the desk is this PC's build's); and the
// other PC on the desk past the pad's far-left corner, its glass turned to the
// eyes of whoever sits at the monitor (its case, power supply, board, memory,
// cooler and graphics card, and
// its fans where that PC's own map puts them). On a PC with devices on a map
// of its own, however each is plugged in, that PC itself stands where the
// FRAME 5000D stands when the page draws it, drawn as the other PC is: the case
// its own map names, with those devices where the map puts each, lit as the
// app lights the real ones. A PC that has none of them
// has the floor, the list of its lights and a line that says so.
// The fans, the strip, the lit RAM sticks, the mouse, the stand, the pad, the
// keyboard and the Stream Deck's keys and dial rings are lit by their observed
// LED colours from the self-describing lighting stream, the fans turning at
// their measured speeds, with the light thrown into the case and onto the
// floor around it; every other light the stream reports is listed with a live
// swatch. The page paints a loader before any script runs; the scene is built
// in short steps that let the loader keep moving, shaders compile before the
// first frame, and the loader fades into the finished frame.
import * as T from 'three';
import { OrbitControls } from './three/OrbitControls.js';
import { createCaseModel, caseSeeThrough, CASE_DIMENSIONS } from './case-model.js';
import { createCaseFan, setCaseFanPose, setFanPower, CASE_MOUNTS, FAN_DEPTH } from './case-fans.js';
import { createCaseBoard, usbSocketFor } from './case-board.js';
import { createCaseMouse, setMouseCable } from './case-mouse.js';
import { createCaseAntenna, setAntennaCable, antennaStatus, ANTENNA_USB, ANTENNA_INFO } from './case-antenna.js';
import { createTower, towerStatus, TOWER_POSES } from './case-towers.js';
import { createCaseStand, setStandCable, standStatus, STAND_USB, STAND_INFO } from './case-stand.js';
import { createCaseMousepad, setPadCable, padStatus, mousePadPort, PAD_HUB_PORTS, PAD_INFO } from './case-mousepad.js';
import { createCaseRam, setRamModules, setRamSlots } from './case-ram.js';
import { createCaseGpus, gpuInfo, gpuStatus, displayPlace, fittedCovers } from './case-gpus.js';
import { createCaseMonitor, setMonitorCable, monitorStatus, monitorScreenGrid, MONITOR_INFO } from './case-monitor.js';
import { createCaseKeyboard, paintKeyboardDeck, setKeyboardCable, keyboardStatus, keyboardScreens, KEYBOARD_USB, KEYBOARD_INFO, KEYBOARD_FACES, KEYBOARD_STRIP } from './case-keyboard.js';
// The keyboard module as a whole, for its press hooks (pressKeyboardDeck, keyboardDeckPart): used only when it has them.
import * as keyboardModule from './case-keyboard.js';
import { createPalmRest } from './case-palm-rest.js';
import { createScreen, SCREEN_SLOW_HZ } from './case-screen.js';
import { SCENE as EMBER_SCREEN } from './case-screen-ember.js';
import { SCENE as BEADS_SCREEN } from './case-screen-beads.js';
import { SCENE as FIREFLY_SCREEN } from './case-screen-firefly.js';
import { createCaseCpu, cpuStatus, CPU_INFO } from './case-cpu.js';
import { createSecondPC, createOwnPC, ownPcStatus, MAPPED_DEVICE_WORDS } from './case-second-pc.js';
import { coolerScreenGrid } from './case-second-cooler.js';
import { createSecondFans } from './case-second-fans.js';
import { createCoolerPainters, createCardPainters } from './case-second-lights.js';
import { createSecondScreen } from './case-second-screen.js';
import { CASE_7000D_BODY } from './case-7000d.js';
import { paintLights, lightWords, lightSwatch, listedLights, lightPlaces, screenPlaces, stands, placeOf, frameOf } from './case-lights.js';
import { validLayout } from './fan-layout.js';
import { DeckPictures, FramePlayout, LiveConnection, MachineLighting, MachineScreen, ViewerActivity, pressWords } from './case-live.js';
import { HOME_VIEW, ORBIT, viewPose as framedPose } from './case-views.js';
import { deskSaid, deskPlan, deskWords, BARE_VIEW } from './case-desk.js';
import { requestParentURL, requestParentPress, ParentEventSource, PRESS_CODES } from './case-parent.js';
import { BUILD } from './case-build.js';
import { createFanMotion, setMotionTelemetry, motionRPM, motionTemperature, advanceFanMotion } from './case-motion.js';
import { patchLights, splitTwoSided, meshCoverage, staticShadows, bakeOcclusion, occlusionState, applyOcclusion, updateOcclusion, bakeSpill, updateSpill, spillOrder, groupSpill, createFloorMirror, mirrorFloor, MIRROR_REACH } from './case-look.js';

const $ = id => document.getElementById(id);
const stage = $('stage'), root = document.documentElement;
const viewerBase = new URL('../', import.meta.url);
const parentTransport = new URLSearchParams(location.search).get('transport') === 'parent';
const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)');
// Each start-up step leaves a performance mark (fans:<step>) for diagnosis.
const step = text => {$('loader-step').textContent = text; performance.mark('fans:' + text);};
const fmt = n => Math.round(n).toLocaleString();
// How far a fan's light reaches into the case, in millimeters.
const SPILL_REACH = 420, SPILL_INSET = 140;
let selected = null, showTags = true, showAir = true, motionRunning = !reduceMotion.matches;
// Yield so the loader can paint; a hidden page has no frames, so never wait long.
const breathe = () => new Promise(resolve => {requestAnimationFrame(() => setTimeout(resolve, 0)); setTimeout(resolve, 60);});
function fail(message) {
  root.classList.add('failed');
  $('error').hidden = false; $('error').textContent = message;
}

async function readJSON(endpoint) {
  const url = parentTransport ? await requestParentURL(endpoint) : new URL('api/' + endpoint, viewerBase);
  const response = await fetch(url, {cache: 'no-store', signal: AbortSignal.timeout(6000)});
  if (!response.ok) throw new Error(`Could not read ${endpoint}`);
  return response.json();
}
// What this PC has, and its saved fans, are asked for before anything is built.
// The viewer says what stands on this PC's page in its topology read (`desk`,
// case-desk.js). While it does not answer, or answers without that word (an
// older viewer, not started again since, or one that cannot
// read this PC's config), or the saved fans of a PC that has fans cannot be
// read, nothing is built: the page draws only what it was told this PC has.
// It asks again every few seconds and the loader says what it waits for, so
// it neither shows another PC's desk nor sits silent; when the answer comes,
// it builds. Until then its tabs and round buttons are not there to press
// (case-view.html: hidden until the page is ready).
const ASK_AGAIN_MS = 3000;
async function askViewer() {
  for (;;) {
    const [topology, layout] = await Promise.allSettled([readJSON('topology'), readJSON('layout')]);
    const said = topology.status === 'fulfilled' ? deskSaid(topology.value) : null, plan = said ? deskPlan(said) : null;
    if (plan && (!plan.pc || layout.status === 'fulfilled')) return {inventory: topology.value, plan, savedLayout: layout.status === 'fulfilled' ? layout.value : null};
    $('loader-step').textContent = topology.status !== 'fulfilled' ? 'The PC viewer does not answer. Asking again…'
      : !plan ? 'The PC viewer cannot say what this PC has: it is older than this page, or this PC\'s config cannot be read. Asking again…'
        : 'The saved fans cannot be read. Asking again…';
    await new Promise(resolve => setTimeout(resolve, ASK_AGAIN_MS));
  }
}
const asked = askViewer();
// What the page builds (case-desk.js, deskPlan): null until the viewer has said.
let plan = null;

// ---- renderer ---------------------------------------------------------------
let renderer;
try {
  renderer = new T.WebGLRenderer({antialias: false, powerPreference: 'high-performance', stencil: false});
} catch (error) {
  fail('This device could not start the 3D view.');
  throw error;
}
const MAX_PIXEL_RATIO = Math.min(devicePixelRatio || 1, 2);
let pixelRatio = MAX_PIXEL_RATIO;
renderer.setPixelRatio(pixelRatio);
renderer.outputColorSpace = T.SRGBColorSpace;
renderer.toneMapping = T.AgXToneMapping; renderer.toneMappingExposure = 1.12;
renderer.shadowMap.enabled = true; renderer.shadowMap.type = T.PCFSoftShadowMap;
// Lights skip the pixels they add nothing to: past a point light's reach, and
// where a surface faces away from the light (case-look.js).
patchLights(T);
const canvas = renderer.domElement; canvas.tabIndex = 0;
canvas.setAttribute('aria-label', 'The 3D view of this PC.');       // what stands in it, once the viewer has said (deskWords)
stage.prepend(canvas);
canvas.addEventListener('webglcontextlost', event => {event.preventDefault(); fail('The graphics were interrupted. Open the tab again to restore them.');});

const scene = new T.Scene();
const BACKGROUND = new T.Color(0x08090b), BLACK = new T.Color(0x000000);
scene.background = BACKGROUND; scene.fog = new T.Fog(BACKGROUND, 2600, 6200);
const camera = new T.PerspectiveCamera(30, 1, 20, 20000);
// Layer 1 holds what the floor's mirror leaves out; the view sees both layers.
const UNMIRRORED = 1;
camera.layers.enable(UNMIRRORED);

// A dim studio for reflections only: a soft box above the front, a long strip
// beside it and a cool rim behind. The backdrop stays dark. The glass reflects
// a brighter studio with two windows on its side, so the pane reads as glass
// without lighting the rest of the case.
const STUDIO = [[[2.4, 4, 2.2], [5, 3.2], [2.6, 2.55, 2.45]], [[4.2, 1.4, -.8], [.7, 4.6], [1.5, 1.55, 1.6]],
  [[-3.6, 2.2, -2.6], [3, 2.4], [.55, .85, 1]], [[-1.5, 1.2, 4], [2.6, 1.2], [.9, .9, .9]]];
// The side window is a bright thin core on a wider, dimmer strip: a glint with soft shoulders.
const WINDOWS = [[[-2.9, -.3, 3.4], [.44, 5.2], [.62, .64, .66], .62], [[-2.84, -.294, 3.33], [.11, 5.2], [2.6, 2.65, 2.7], .62], [[.8, 1.6, 4.6], [4.2, .5], [.5, .52, .55]]];
function studio(panels, soften = .02) {
  const room = new T.Scene(); room.background = new T.Color(0x030405);
  for (const [position, size, rgb, roll = 0] of panels) {
    const panel = new T.Mesh(new T.PlaneGeometry(...size), new T.MeshBasicMaterial({color: new T.Color().setRGB(...rgb), side: T.DoubleSide, toneMapped: false}));
    panel.position.fromArray(position); panel.lookAt(0, 0, 0); panel.rotateZ(roll); room.add(panel);
  }
  const pmrem = new T.PMREMGenerator(renderer), map = pmrem.fromScene(room, soften, .1, 40).texture;
  room.traverse(object => {object.geometry?.dispose(); object.material?.dispose();}); pmrem.dispose();
  return map;
}
// Three more soft boxes only the parts reflect, set where the black steel
// mirrors them in the 3D view: one low off the glass side and one low off the
// front for the upright faces, a cool one high behind for the roof and one
// straight behind for the rear. They give the satin steel its shape against
// the dark; the glass does not show them.
const SHEEN = [[[-3.4, -1.5, 4], [3.2, 1.5], [2.3, 2.4, 2.6]], [[3.6, -1.6, -4.2], [3.4, 1.4], [1.7, 1.8, 2]], [[-3.4, 1.9, -4.2], [3.6, 1.5], [.95, 1.3, 1.5]],
  [[-5.4, .3, .5], [2.6, 2.2], [.6, .66, .75]]];
scene.environment = studio([...STUDIO, ...SHEEN]); scene.environmentIntensity = .5;
const glassStudio = studio([...STUDIO, ...WINDOWS], .011);
scene.add(new T.HemisphereLight(0x8fa9b2, 0x050607, .14));
const key = new T.DirectionalLight(0xfff4ec, 1.35); key.position.set(380, 1400, 640);
key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.bias = -.00035; key.shadow.normalBias = .9; key.shadow.radius = 4;
Object.assign(key.shadow.camera, {left: -520, right: 520, top: 520, bottom: -520, near: 300, far: 2600});
key.target.position.set(0, 240, 0); scene.add(key, key.target);
const rim = new T.DirectionalLight(0x9fd6e6, 1.25); rim.position.set(-520, 1350, -420); scene.add(rim);
const fill = new T.DirectionalLight(0xffffff, .2); fill.position.set(700, 980, 420); scene.add(fill);
// A soft light from behind, so the rear's screws, grilles and slots read.
const back = new T.DirectionalLight(0xdde6f0, .55); back.position.set(-1100, 650, 380); scene.add(back);

// The floor the case stands on, with a soft contact shadow under it (kept: the
// other PC stands on the same shadow, below).
let floorMaterial, contactShadow;
{
  const floor = new T.Mesh(new T.CircleGeometry(7000, 72), new T.MeshPhysicalMaterial({color: 0x07090a, roughness: .58, metalness: 0, specularIntensity: .28, envMapIntensity: .04}));
  floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; floor.name = 'Floor'; floor.layers.set(UNMIRRORED); scene.add(floor); floorMaterial = floor.material;
  const size = 128, data = new Uint8Array(size * size * 4);
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    const u = (x + .5) / size * 2 - 1, v = (y + .5) / size * 2 - 1, d = Math.max(0, Math.hypot(Math.max(Math.abs(u) - .62, 0) / .38, Math.max(Math.abs(v) - .5, 0) / .5));
    data.set([0, 0, 0, Math.round(255 * .85 * (1 - Math.min(1, d)) ** 2)], (y * size + x) * 4);
  }
  const texture = new T.DataTexture(data, size, size); texture.magFilter = texture.minFilter = T.LinearFilter; texture.needsUpdate = true;
  const contact = new T.Mesh(new T.PlaneGeometry(760, 380), new T.MeshBasicMaterial({map: texture, transparent: true, depthWrite: false, color: 0x000000}));
  contact.rotation.x = -Math.PI / 2; contact.position.y = .6; contact.renderOrder = 1; contact.layers.set(UNMIRRORED); scene.add(contact);
  contactShadow = contact;
}

// ---- glow: the scene is drawn in HDR, its brightest light blooms ------------
// Devices that cannot draw into half floats get an 8-bit glow instead.
const hdr = renderer.extensions.has('EXT_color_buffer_float') || renderer.extensions.has('EXT_color_buffer_half_float');
const msaa = Math.min(4, renderer.capabilities.maxSamples || 0), BUFFER = hdr ? T.HalfFloatType : T.UnsignedByteType;
// The floor's mirror: the scene from under the floor, drawn every other frame.
// It needs the HDR buffers; a device without them keeps its plain floor.
const mirror = createFloorMirror(T, {type: BUFFER, samples: msaa});
mirrorFloor(floorMaterial, mirror);
if (!hdr) mirror.show(false, 1e3);
const post = (() => {
  const target = new T.WebGLRenderTarget(1, 1, {type: BUFFER, samples: msaa});
  let mirrored = false;
  const mips = Array.from({length: 6}, () => new T.WebGLRenderTarget(1, 1, {type: BUFFER, depthBuffer: false}));
  const quad = new T.Mesh(new T.PlaneGeometry(2, 2)), postScene = new T.Scene(), postCamera = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  postScene.add(quad); quad.frustumCulled = false;
  const vertexShader = 'varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }';
  const shader = (fragmentShader, uniforms, extra = {}) => new T.ShaderMaterial({vertexShader, fragmentShader, uniforms, depthTest: false, depthWrite: false, toneMapped: false, ...extra});
  // A 13-tap filter per halving (Jimenez, 2014); the first halving keeps
  // only light above the threshold.
  const down = shader(`uniform sampler2D uSource; uniform vec2 uTexel; uniform float uThreshold; uniform bool uFirst; varying vec2 vUv;
vec3 tap(vec2 o) { return texture2D(uSource, vUv + o * uTexel).rgb; }
void main() {
  vec3 c = tap(vec2(0.)) * .125 + (tap(vec2(-1., -1.)) + tap(vec2(1., -1.)) + tap(vec2(-1., 1.)) + tap(vec2(1., 1.))) * .125
    + (tap(vec2(-2., -2.)) + tap(vec2(2., -2.)) + tap(vec2(-2., 2.)) + tap(vec2(2., 2.))) * .03125
    + (tap(vec2(-2., 0.)) + tap(vec2(2., 0.)) + tap(vec2(0., -2.)) + tap(vec2(0., 2.))) * .0625;
  if (uFirst) { float l = max(c.r, max(c.g, c.b)), k = clamp(l - uThreshold + .45, 0., .9); c *= max(k * k / 1.8, l - uThreshold) / max(l, 1e-4); }
  gl_FragColor = vec4(c, 1.);
}`, {uSource: {value: null}, uTexel: {value: new T.Vector2()}, uThreshold: {value: hdr ? 1.2 : .86}, uFirst: {value: false}});
  const up = shader(`uniform sampler2D uSource; uniform vec2 uTexel; varying vec2 vUv;
vec3 tap(vec2 o) { return texture2D(uSource, vUv + o * uTexel).rgb; }
void main() {
  vec3 c = tap(vec2(0.)) * 4. + (tap(vec2(-1., 0.)) + tap(vec2(1., 0.)) + tap(vec2(0., -1.)) + tap(vec2(0., 1.))) * 2.
    + tap(vec2(-1., -1.)) + tap(vec2(1., -1.)) + tap(vec2(-1., 1.)) + tap(vec2(1., 1.));
  gl_FragColor = vec4(c / 16., 1.);
}`, {uSource: {value: null}, uTexel: {value: new T.Vector2()}}, {blending: T.AdditiveBlending, transparent: true});
  const composite = shader(`uniform sampler2D uScene, uBloom; uniform float uStrength; uniform vec2 uGrade; varying vec2 vUv;
void main() {
  vec3 c = texture2D(uScene, vUv).rgb + texture2D(uBloom, vUv).rgb * uStrength;
  vec2 q = vUv - .5; c *= 1. - .42 * dot(q, q);
  gl_FragColor = vec4(c, 1.);
  #include <tonemapping_fragment>
  // The grade: a little more colour and depth than the tone curve leaves.
  float luma = dot(gl_FragColor.rgb, vec3(.2126, .7152, .0722));
  gl_FragColor.rgb = pow(max(mix(vec3(luma), gl_FragColor.rgb, uGrade.x), 0.), vec3(uGrade.y));
  #include <colorspace_fragment>
  gl_FragColor.rgb += (fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453) - .5) / 255.;
}`, {uScene: {value: target.texture}, uBloom: {value: mips[0].texture}, uStrength: {value: .55}, uGrade: {value: new T.Vector2(1.22, 1.1)}}, {toneMapped: true});
  function pass(material, output) {quad.material = material; renderer.setRenderTarget(output); renderer.render(postScene, postCamera);}
  return {
    target,
    setSize(width, height) {
      target.setSize(width, height); mirror.setSize(width, height); mirrored = false;
      mips.forEach((mip, i) => mip.setSize(Math.max(1, width >> (i + 1)), Math.max(1, height >> (i + 1))));
    },
    render(sheen = true) {
      // The mirror sees the parts against black: the backdrop adds no light to the floor.
      const drawn = sheen && (mirrored = !mirrored);
      if (drawn) {
        mirror.place(camera); scene.background = BLACK;
        mirror.draw(renderer, scene); scene.background = BACKGROUND;
      }
      // The mirror's picture has just brought every part's place up to date and
      // nothing has moved since, so the view's own picture skips doing it again.
      renderer.setRenderTarget(target); scene.matrixWorldAutoUpdate = !drawn;
      try {renderer.render(scene, camera);} finally {scene.matrixWorldAutoUpdate = true;}
      let source = target;
      mips.forEach((mip, i) => {
        down.uniforms.uSource.value = source.texture; down.uniforms.uTexel.value.set(1 / source.width, 1 / source.height); down.uniforms.uFirst.value = i === 0;
        pass(down, mip); source = mip;
      });
      for (let i = mips.length - 1; i > 0; i--) {
        up.uniforms.uSource.value = mips[i].texture; up.uniforms.uTexel.value.set(1 / mips[i].width, 1 / mips[i].height);
        renderer.autoClear = false; pass(up, mips[i - 1]); renderer.autoClear = true;
      }
      pass(composite, null);
    },
    materials: [down, up, composite], postScene, postCamera, quad, composite,
  };
})();

// ---- camera -----------------------------------------------------------------
// The tabs turn the camera to one thing each (case-views.js). A tab's camera
// is worked out for the page as it is: the thing in the middle of the part
// the bars leave free, as large as it fits.
const controls = new OrbitControls(camera, canvas);
Object.assign(controls, {enableDamping: true, dampingFactor: .085, minDistance: ORBIT.near, maxDistance: ORBIT.far, maxPolarAngle: Math.PI * .493, rotateSpeed: .8, zoomSpeed: .9});
controls.touches.ONE = T.TOUCH.ROTATE; controls.touches.TWO = T.TOUCH.DOLLY_PAN;
controls.listenToKeyEvents(canvas);
const ease = t => t < .5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2;
const easeOut = t => 1 - (1 - t) ** 4;
const TAU = Math.PI * 2;
let flight = null, currentView = HOME_VIEW, width = 0, height = 0;
// The floor fades into the dark from FOG_NEAR on, over FOG_DEPTH; a tab that
// stands farther back than that pushes the fade behind the last thing it shows.
const FOG_NEAR = scene.fog.near, FOG_DEPTH = scene.fog.far - scene.fog.near;
function setFog(near) {scene.fog.near = near; scene.fog.far = near + FOG_DEPTH;}
function viewPose(name) {
  // The bars' heights as shares of the page: the tabs above, the round buttons below.
  const free = height ? {top: $('bar').getBoundingClientRect().bottom / height, bottom: 1 - $('dock').getBoundingClientRect().top / height} : {};
  // A tab shows what stands on this PC (the plan's views and things). Before the viewer
  // has said, and on a page with nothing to show, the camera looks at the main place.
  const view = plan?.views.find(one => one.id === name);
  const pose = framedPose(view ?? BARE_VIEW, {aspect: camera.aspect, fov: camera.fov, free, ...(view ? {things: plan.things} : {})});
  return {target: new T.Vector3(...pose.target), position: new T.Vector3(...pose.position), fog: Math.max(FOG_NEAR, pose.reach * 1.03)};
}
// Camera moves orbit round the target: the azimuth takes the short way
// round, the height and the distance ease between the two views.
function flyTo(pose, duration = 900, curve = ease) {
  const fog = pose.fog ?? scene.fog.near;
  if (reduceMotion.matches || duration <= 0) {camera.position.copy(pose.position); controls.target.copy(pose.target); controls.update(); setFog(fog); flight = null; return;}
  const from = new T.Spherical().setFromVector3(camera.position.clone().sub(controls.target));
  const to = new T.Spherical().setFromVector3(pose.position.clone().sub(pose.target));
  const turn = ((to.theta - from.theta + Math.PI) % TAU + TAU) % TAU - Math.PI;
  flight = {start: performance.now(), duration, curve, from, to, turn, target: [controls.target.clone(), pose.target.clone()], fog: [scene.fog.near, fog]};
}
const orbit = new T.Spherical();
function advanceFlight(now) {
  if (!flight) return;
  const t = Math.min(1, (now - flight.start) / flight.duration), k = flight.curve(t), {from, to} = flight;
  orbit.set(Math.exp(Math.log(from.radius) * (1 - k) + Math.log(to.radius) * k), from.phi + (to.phi - from.phi) * k, from.theta + flight.turn * k);
  controls.target.lerpVectors(...flight.target, k); setFog(flight.fog[0] + (flight.fog[1] - flight.fog[0]) * k);
  camera.position.setFromSpherical(orbit).add(controls.target);
  if (t >= 1) flight = null;
}
function setView(name, duration = 950) {
  currentView = name; selectFan(null);
  document.querySelectorAll('[data-view]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.view === name)));
  flyTo(viewPose(name), duration);
  placeOwnWords();         // why the main place is empty is said in the middle of the page only while the page looks there
}
document.querySelectorAll('[data-view]').forEach(b => b.addEventListener('click', () => setView(b.dataset.view)));
let interacting = false;
controls.addEventListener('start', () => {
  interacting = true; flight = null; root.classList.add('touched');
  document.querySelectorAll('[data-view]').forEach(b => b.setAttribute('aria-pressed', 'false'));
});
controls.addEventListener('end', () => {interacting = false;});

function resize() {
  const w = stage.clientWidth, h = stage.clientHeight;
  if (!w || !h) return;
  const first = !width; width = w; height = h;
  camera.aspect = w / h; camera.updateProjectionMatrix();
  renderer.setPixelRatio(pixelRatio); renderer.setSize(w, h, false);
  post.setSize(Math.round(w * pixelRatio), Math.round(h * pixelRatio));
  if (first || (!flight && document.querySelector('[data-view][aria-pressed="true"]'))) flyTo(viewPose(currentView), 0);
}
new ResizeObserver(resize).observe(stage); resize();
// A case name or the status pill can move a group to another row.
// Keep the list below its button, even during a free orbit. Reframe a
// selected view or redirect a flight already on its way.
new ResizeObserver(() => {
  $('fan-list').style.setProperty('--bar-bottom', $('bar').getBoundingClientRect().bottom + 'px');
  if (!width || !document.querySelector('[data-view][aria-pressed="true"]')) return;
  const pose = viewPose(currentView);
  if (!flight) {flyTo(pose, 0); return;}
  const to = new T.Spherical().setFromVector3(pose.position.clone().sub(pose.target));
  Object.assign(flight, {to, turn: ((to.theta - flight.from.theta + Math.PI) % TAU + TAU) % TAU - Math.PI});
  flight.target[1] = pose.target; flight.fog[1] = pose.fog;
}).observe($('bar'));

// ---- what stands here --------------------------------------------------------
// The viewer's word, waited for: from here on `plan` says what is built. Each
// thing that does not stand is null, and everything after goes by that.
const {inventory, plan: said, savedLayout} = await asked;
plan = said;
{
  const words = deskWords(plan);
  canvas.setAttribute('aria-label', words.label); $('hint').textContent = words.hint;
  // The tab's name where the twelve fans' case stands is this PC's own word (its build's `names`): set as text.
  if (plan.pc) document.title = BUILD.names.page;
  // The tabs of what stands; the others, and a group left with none, go from the page.
  for (const button of document.querySelectorAll('[data-view]')) if (!plan.views.some(view => view.id === button.dataset.view)) button.remove();
  for (const group of document.querySelectorAll('#views [role=group]')) if (!group.querySelector('[data-view]')) group.remove();
  // Each group of tabs is named for what its tabs look at (case-views.js, GROUPS: the two PCs' names are this PC's build's), as
  // text. A viewer started before its build had those names says none, and the page's own stand.
  for (const view of plan.views) {
    const label = plan.groups.find(group => group.id === view.group).label;
    if (typeof label === 'string') document.querySelector(`[data-view="${view.id}"]`)?.parentElement?.setAttribute('aria-label', label);
  }
  // The page opens on the first tab that has something in it.
  currentView = plan.home;
  document.querySelectorAll('[data-view]').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.view === plan.home)));
  // With no fans there is no speed to tag, no air to show and nothing that turns.
  $('toggles').hidden = !plan.pc;
  $('fans-title').hidden = !plan.pc && !plan.psuReading; $('fan-rows').hidden = !plan.pc; $('psu').hidden = !plan.psuReading;
  // Nothing stands: the page says so where the case would stand.
  $('nothing-drawn').hidden = !plan.bare;
  // The soft shadow on the floor is the case's.
  contactShadow.visible = plan.pc;
}
// A cable is drawn where its far end is: in a socket of something that stands,
// or, with no socket known, under the case.
const cableShows = socket => Boolean(socket) || plan.pc;

// ---- the case ---------------------------------------------------------------
// The main place: the FRAME 5000D where this PC has the twelve fans, its slot
// covers left off where a drawn card's bracket stands, its power supply in it
// where the PC has that drawn. (Another case in the main place, for a PC whose
// fans are those of its own map, is a branch here: case-desk.js.)
step(plan.pc ? 'Building the case' : 'Building the desk');
await breathe();
const model = plan.pc ? createCaseModel(T, {anisotropy: Math.min(8, renderer.capabilities.getMaxAnisotropy()), covers: fittedCovers(plan.cards), psu: plan.psu}) : null;
if (model) {
  performance.mark('fans:case built');
  scene.add(model.root);
  model.glass.envMap = glassStudio;
}
// On a PC whose fans are those of its own map (plan.own) the main place is
// that PC's own, drawn as a mapped PC is (case-second-pc.js): the case its map
// names, with the devices of that map. Which case and what stands in it the
// stream says (the `machines` event's `own`): nothing of it is built until
// then, and a line says what the page waits for. Its panes reflect the same
// studio as every glass here, and it stands on the soft shadow a case has.
const ownPc = plan.own ? createOwnPC(T, {anisotropy: Math.min(8, renderer.capabilities.getMaxAnisotropy())}) : null;
// The soft contact shadow for a mapped PC's case, fitted to its body: one more draw of that plane.
function caseShade() {
  const shade = contactShadow.clone(), body = CASE_7000D_BODY;
  shade.scale.set((body.front - body.rear) / CASE_DIMENSIONS.length, 2 * body.half / CASE_DIMENSIONS.width, 1);
  shade.position.set((body.front + body.rear) / 2, contactShadow.position.y, 0); shade.raycast = () => {};
  return shade;
}
const ownShade = ownPc ? caseShade() : null;
if (ownPc) {
  scene.add(ownPc.root); ownPc.reflect(glassStudio);
  document.querySelector('[data-view="pc"]').textContent = ownPc.tab;
  ownShade.visible = false; ownPc.root.add(ownShade);          // shown once a case stands on it
}
const board = plan.board ? createCaseBoard(T) : null;
if (board) {
  scene.add(board.root);
  performance.mark('fans:board built');
}
// The MM700 mouse pad on the desk, where the build puts it,
// and the mouse on it. The pad's cable goes under the case (its port is not
// mapped); the mouse's goes there too until the stream's usb event puts it in
// the pad's hub or a rear socket.
const pad = plan.pad ? createCaseMousepad(T) : null;
if (pad) {scene.add(pad.root, pad.cable); setPadCable(T, pad, null); pad.cable.visible = cableShows(null);}
const mouse = plan.mouse ? createCaseMouse(T) : null;
if (mouse) {scene.add(mouse.root, mouse.cable); setMouseCable(T, mouse, null); mouse.cable.visible = cableShows(null);}
// The LG 39GX950B on the pad's back edge, facing the owner's chair. Its
// DisplayPort cable goes under the case until the stream's display event names
// a card socket seen on a real card (case-gpus.js). The page never sees the real screen:
// the glass shows what the stream's screen event allows (case-screen.js).
const monitor = plan.monitor ? createCaseMonitor(T) : null;
if (monitor) {scene.add(monitor.root, monitor.cable); setMonitorCable(T, monitor, null); monitor.cable.visible = cableShows(null);}
const glass = monitor ? createScreen(T, renderer, [EMBER_SCREEN, BEADS_SCREEN, FIREFLY_SCREEN]) : null;
// The copies this PC's own themes bring (case-screens.js names them: the viewer writes it, fan_map.py).
// Each is loaded by itself, after the page, so one that does not load, or whose GLSL does not compile
// here, is left out alone: its theme's glass then glows, as for any theme with no copy (case-screen.js).
if (glass) {
  import('./case-screens.js').then(({OWN_SCREENS}) => {
    for (const name of Array.isArray(OWN_SCREENS) ? OWN_SCREENS : []) {
      if (typeof name !== 'string' || !/^[a-z]{2,12}$/.test(name)) continue;
      import(`./case-screen-${name}.js`)
        .then(module => {if (!glass.add({...module.SCENE, name})) console.warn(`The monitor's copy of ${name} is not shown`);})
        .catch(error => console.warn(`The monitor's copy of ${name} did not load: ${error}`));
    }
  }).catch(error => console.warn(`The list of the monitor's copies did not load: ${error}`));
}
// Its glass is glossy black that mirrors the studio a little, with the
// picture as its own light. SCREEN_LIGHT is how much light the glass gives
// for each brightness of the picture, so that after this view's tone curve,
// exposure and grade the picture shows its own colours: 17 values for
// picture brightnesses (i / 16)², measured on this page by
// showing greys on the glass and reading the drawn pixels back. The picture's
// white is 1.11, just under the glow threshold (it shows at 83 % of the page's
// white), so the screen reads as a lit screen and its light stays on its own
// glass; black stays black. Measure it again if the tone curve changes. In
// front of the glass the picture throws a short soft pool on the pad, in its
// own colours (its smallest, blurred copies).
const SCREEN_LIGHT = [0, .0082, .0172, .0282, .0421, .0596, .0816, .1096, .1445, .1888, .245, .3183, .413, .5408, .7001, .8937, 1.1121];
const POOL_GAIN = .1, POOL_REACH = 360;
if (monitor) {
  const material = new T.MeshStandardMaterial({name: 'Monitor glass', color: 0x030304, roughness: .5, metalness: 0, envMapIntensity: .12,
    emissive: 0xffffff, emissiveMap: glass.texture, fog: false});
  // The picture is small (384 × 162). Enlarged, it is read through a cubic
  // B-spline (four filtered reads) and stays soft instead of showing its
  // texels as squares; shrunk, through its smaller copies as any texture.
  // Its brightness then goes through SCREEN_LIGHT; its colour is kept.
  material.onBeforeCompile = shader => {
    shader.fragmentShader = shader.fragmentShader.replace('#include <common>', `#include <common>
const float SCREEN_LIGHT[ 17 ] = float[ 17 ]( ${SCREEN_LIGHT.map(v => v.toFixed(4)).join(', ')} );
vec3 pictureSoft( sampler2D map, vec2 uv ) {
	vec2 size = vec2( textureSize( map, 0 ) ), st = uv * size - .5, i = floor( st ), f = st - i, f2 = f * f, f3 = f2 * f;
	vec2 w0 = ( 1. - 3. * f + 3. * f2 - f3 ) / 6., w1 = ( 4. - 6. * f2 + 3. * f3 ) / 6., w3 = f3 / 6., g0 = w0 + w1, g1 = 1. - g0;
	vec2 h0 = ( i - .5 + w1 / g0 ) / size, h1 = ( i + 1.5 + w3 / g1 ) / size;
	vec3 soft = ( textureLod( map, vec2( h0.x, h0.y ), 0. ).rgb * g0.x + textureLod( map, vec2( h1.x, h0.y ), 0. ).rgb * g1.x ) * g0.y
		+ ( textureLod( map, vec2( h0.x, h1.y ), 0. ).rgb * g0.x + textureLod( map, vec2( h1.x, h1.y ), 0. ).rgb * g1.x ) * g1.y;
	float texels = max( length( dFdx( uv * size ) ), length( dFdy( uv * size ) ) );
	return mix( soft, texture2D( map, uv ).rgb, smoothstep( .75, 1.25, texels ) );
}`)
      .replace('#include <emissivemap_fragment>', `
	totalEmissiveRadiance *= pictureSoft( emissiveMap, vEmissiveMapUv );
	{
		float pictureY = dot( totalEmissiveRadiance, vec3( .2126, .7152, .0722 ) );
		float pictureS = sqrt( clamp( pictureY, 0., 1. ) ) * 16.;
		int pictureI = int( min( pictureS, 15. ) );
		totalEmissiveRadiance *= mix( SCREEN_LIGHT[ pictureI ], SCREEN_LIGHT[ pictureI + 1 ], pictureS - float( pictureI ) ) / max( pictureY, 1e-5 );
	}`);
  };
  material.customProgramCacheKey = () => 'monitor-glass';
  monitor.screen.material = material;
  monitor.root.updateMatrixWorld(true); monitor.screen.geometry.computeBoundingBox();
  const box = monitor.screen.geometry.boundingBox.clone().applyMatrix4(monitor.screen.matrix), half = (box.max.x - box.min.x) / 2 + 90;
  const pool = new T.Mesh(new T.PlaneGeometry(2 * half, POOL_REACH + 80, 16, 8), new T.ShaderMaterial({name: 'Monitor light on the pad',
    uniforms: {uPicture: {value: glass.texture}, uGain: {value: POOL_GAIN}},
    vertexShader: 'varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
    // Across: the picture's colours under it, blurred to a few patches. Away from the glass: fading out.
    fragmentShader: `uniform sampler2D uPicture; uniform float uGain; varying vec2 vUv;
void main() {
  vec3 c = textureLod(uPicture, vec2(mix(.08, .92, vUv.x), .3), 5.).rgb;
  float away = 1. - vUv.y, side = min(vUv.x, 1. - vUv.x);
  float fall = smoothstep(0., .16, away) * (1. - smoothstep(.16, 1., away)) * smoothstep(0., .14, side);
  gl_FragColor = vec4(c * uGain * fall * fall, 1.);
}`, transparent: true, depthWrite: false, blending: T.AdditiveBlending, fog: false}));
  // Flat on the surface the foot stands on, from just behind the glass toward the owner.
  pool.rotation.x = -Math.PI / 2; pool.position.set((box.min.x + box.max.x) / 2, .35, box.max.z - 80 + (POOL_REACH + 80) / 2);
  pool.name = 'Monitor · Light on the pad'; pool.renderOrder = 1; pool.raycast = () => {}; pool.visible = false; pool.layers.set(UNMIRRORED);
  monitor.root.add(pool); monitor.pool = pool;
  // The glass and that pool, as boxes in the scene: while both are out of the picture the glass is not drawn.
  monitor.root.updateMatrixWorld(true);
  monitor.reach = [monitor.screen, pool].map(mesh => {mesh.geometry.computeBoundingBox(); return mesh.geometry.boundingBox.clone().applyMatrix4(mesh.matrixWorld);});
}
// The keyboard's legends, which its module cannot print itself (it has no
// DOM): KEYBOARD_PRINT's cells, white on black, cell i at column i % columns
// and row i / columns from the top, each `width` by `height` pixels. A cell
// brings its shapes in pixels from its top-left, y down, already drawn to scale
// (Corsair's lettering and signs as lines and shapes: no font is needed):
// `fills` (closed shapes), `strokes` (lines with round ends and joins,
// `weights[k]` pixels wide) and `holes` (closed shapes cut out again), and
// nothing of it leaves its cell. Mipmapped, and filtered at the steepest angle
// the graphics allow (up to 8), so the legends stay crisp on the Keyboard tab
// and close up. Null where there is no 2D canvas.
function printLegends({columns, rows, width, height, cells}) {
  if (!(columns > 0 && rows > 0 && width > 0 && height > 0) || !Array.isArray(cells)) return null;
  let canvas, ctx;
  try {canvas = document.createElement('canvas'); ctx = canvas.getContext('2d');} catch (_) {return null;}
  if (!ctx) return null;
  canvas.width = columns * width; canvas.height = rows * height;
  ctx.fillStyle = '#000'; ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.lineCap = ctx.lineJoin = 'round';
  const list = value => (Array.isArray(value) ? value.filter(Array.isArray) : []);
  cells.forEach((item, i) => {
    const left = (i % columns) * width, above = Math.floor(i / columns) * height;
    const trace = flat => {ctx.beginPath(); for (let k = 0; k + 1 < flat.length; k += 2) ctx[k ? 'lineTo' : 'moveTo'](left + flat[k], above + flat[k + 1]);};
    ctx.save(); ctx.beginPath(); ctx.rect(left, above, width, height); ctx.clip();
    ctx.fillStyle = '#fff';
    for (const shape of list(item?.fills)) {trace(shape); ctx.closePath(); ctx.fill();}
    ctx.strokeStyle = '#fff';
    list(item?.strokes).forEach((line, k) => {ctx.lineWidth = item.weights?.[k] > 0 ? item.weights[k] : 1; trace(line); ctx.stroke();});
    ctx.fillStyle = '#000';
    for (const shape of list(item?.holes)) {trace(shape); ctx.closePath(); ctx.fill();}
    ctx.restore();
  });
  const texture = new T.CanvasTexture(canvas);
  Object.assign(texture, {magFilter: T.LinearFilter, minFilter: T.LinearMipmapLinearFilter, generateMipmaps: true,
    anisotropy: Math.min(8, renderer.capabilities.getMaxAnisotropy())});
  return texture;
}
// The GALLEON 100 SD on the pad, centred in front of the monitor, its Stream
// Deck at the right end. It shows the stream's lights and nothing else: the
// page never listens to typing for it, as the app never sees it
// (docs/HARDWARE.md). Its one cable goes under the case until the stream's
// usb event names the socket its own hub is in (placeUSB).
// The deck's key pictures and its screen are drawn into these two canvases as
// they arrive; the model reads them as textures. Null where there is no 2D canvas.
function pictureCanvas(width, height, fill) {
  let canvas, ctx;
  try {canvas = document.createElement('canvas'); ctx = canvas.getContext('2d');} catch (_) {return null;}
  if (!ctx) return null;
  canvas.width = width; canvas.height = height; ctx.fillStyle = fill; ctx.fillRect(0, 0, width, height);
  const texture = new T.CanvasTexture(canvas);
  Object.assign(texture, {magFilter: T.LinearFilter, minFilter: T.LinearMipmapLinearFilter, generateMipmaps: true});
  return texture;
}
const deckFaces = plan.keyboard ? pictureCanvas(KEYBOARD_FACES.columns * KEYBOARD_FACES.cell, KEYBOARD_FACES.rows * KEYBOARD_FACES.cell, '#000') : null;
const deckStrip = plan.keyboard ? pictureCanvas(KEYBOARD_STRIP.width, KEYBOARD_STRIP.height, '#000') : null;
const keyboard = plan.keyboard ? createCaseKeyboard(T, {print: printLegends, faces: deckFaces, strip: deckStrip}) : null;
if (keyboard) {
  // Its palm rest, held to its front edge by magnets: part of the keyboard, so a
  // tap on it opens the keyboard's card. It has no lights.
  if (plan.palmRest) keyboard.root.add(createPalmRest(T).root);
  scene.add(keyboard.root, keyboard.cable); setKeyboardCable(T, keyboard, null); keyboard.cable.visible = cableShows(null);
}
// They come from the stream's deck and deck-screen events (DeckPictures), each
// still decoded from a `data:` URL (the page's policy allows those images and
// nothing fetched). A key's still goes into its cell at the deck's brightness,
// scaled as the deck scales its pictures (each value times the level), so the
// model is handed level 1; the screen's goes in as it is: the engine drew its
// brightness into it, under gauges it keeps legible.
const loadStill = url => new Promise((resolve, reject) => {const image = new Image(); image.onload = () => resolve(image); image.onerror = reject; image.src = url;});
// A key's still in its cell, `scale` of its size in the middle (1 but while it
// squeezes under a tap, on black as on the deck).
function paintKey(key, image, level, scale = 1) {
  const ctx = deckFaces?.image?.getContext('2d'), {columns, cell} = KEYBOARD_FACES;
  if (!ctx) return;
  const x = key % columns * cell, y = Math.floor(key / columns) * cell, size = cell * scale;
  ctx.globalCompositeOperation = 'source-over';
  if (scale < 1) {ctx.fillStyle = '#000'; ctx.fillRect(x, y, cell, cell);}
  ctx.drawImage(image, x + (cell - size) / 2, y + (cell - size) / 2, size, size);
  if (level < 1) {
    const v = Math.round(255 * level);
    ctx.globalCompositeOperation = 'multiply'; ctx.fillStyle = `rgb(${v},${v},${v})`; ctx.fillRect(x, y, cell, cell);
    ctx.globalCompositeOperation = 'source-over';
  }
  deckFaces.needsUpdate = true;
}
const deckPictures = keyboard ? new DeckPictures({
  decode: loadStill,
  drawKey: (key, image, level) => paintKey(key, image, level),
  drawScreen(image) {
    const canvas = deckStrip?.image, ctx = canvas?.getContext('2d');
    if (!ctx) return;
    ctx.drawImage(image, 0, 0, canvas.width, canvas.height); deckStrip.needsUpdate = true;
  },
  show({shown, strip}) {paintKeyboardDeck(T, keyboard, {shown, level: 1, strip}); updateDialCard();},
}) : null;

// Pressing the drawn deck. It is the real deck's mirror, whatever page the
// deck shows: a tap on a key the app names presses it as the same press on
// the real deck would, and a tap on either knob opens their card, one click a
// tap. A press names what the key showed, as the app named it with its
// pictures (DeckPictures.pressName), never a key number. The app keys and the
// monitor and screen saver keys have no name, so a tap on them opens the
// keyboard's card. Only taps on the model and clicks on the card's
// buttons: nothing here listens to a key.
const PRESS_MS = 220;                       // the real deck's squeeze (deck_icons.PRESS_S)
const PRESS_WAIT_MS = 10000;                // the page waits longest of every hop (the contract's waits nest)
// To this page's own viewer, or through the Home Assistant card when the page
// lives in it, once and never again (a press that got no answer may still have
// happened): {ok: true}, accepted, or {ok: false, error: a code of PRESS_CODES}.
async function sendPress(press) {
  if (parentTransport) return requestParentPress(press, window, new MessageChannel(), PRESS_WAIT_MS);
  try {
    const response = await fetch(new URL('api/press', viewerBase).href, {method: 'POST', cache: 'no-store',
      headers: {'Content-Type': 'application/json'}, body: JSON.stringify(press), signal: AbortSignal.timeout(PRESS_WAIT_MS)});
    const answer = await response.json().catch(() => null);
    if (response.ok && answer?.ok === true) return {ok: true};
    return {ok: false, error: PRESS_CODES.includes(answer?.error) && answer.error !== 'timeout' ? answer.error : 'unavailable'};
  } catch (error) {return {ok: false, error: error?.name === 'TimeoutError' ? 'timeout' : 'unavailable'};}
}
// Which of the deck's keys or dials a tap's hit is on, as the keyboard module places
// them (keyboardDeckPart): {key: 0 to 11}, {dial: 'left' | 'right'} or null. A
// module without it leaves every tap on the keyboard opening its card.
function deckPart(hit) {
  return hit && keyboard && typeof keyboardModule.keyboardDeckPart === 'function' ? keyboardModule.keyboardDeckPart(keyboard, hit) ?? null : null;
}
// The tapped key answers at once, as the real deck's does: its picture squeezes
// to 90 % and back over PRESS_MS, and the keyboard module dips its cushion when it
// can (pressKeyboardDeck: how far key `key` is down, 0 to 1). The first frame goes
// no further than halfway, all the way down, so a page drawing slower than the
// squeeze still shows it for a frame.
function answerTap(key) {
  const slot = deckPictures.keys[key], dip = keyboardModule.pressKeyboardDeck, start = performance.now();
  let first = true;
  const step = now => {
    const p = Math.min(first ? .5 : 1, (now - start) / PRESS_MS), down = Math.sin(Math.PI * p);
    first = false;
    if (typeof dip === 'function') dip(T, keyboard, key, p < 1 ? down : 0);
    if (slot?.image) paintKey(key, slot.image, deckPictures.level, p < 1 ? 1 - .1 * down : 1);
    if (p < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}
// A tap on the drawn deck: true when it pressed a key or opened the knobs' card.
function tapDeck(hit) {
  const part = deckPart(hit);
  if (part?.dial && deckPictures.dialInfo(part.dial)) {showDials(); return true;}
  const name = Number.isInteger(part?.key) ? deckPictures.pressName(part.key) : null;
  if (!name) return false;
  answerTap(part.key);
  sendPress({key: name}).then(answer => {if (!answer.ok) showPressTrouble(answer.error);});
  return true;
}
// The knobs' card, opened by a tap on either: both knobs, what each sets now
// (the app's own words, from the deck event) and three big buttons each, one
// click of the real knob a tap.
let dialShown = null;           // the card shows the knobs
const DIAL_SETS = {brightness: 'Brightness', blades: 'The held fans\' blades', fans: 'Fan speed'};
function showDials() {
  selectFan(null); shownDevice = null; dialShown = 'knobs';
  $('device-model').textContent = 'The deck\'s knobs'; $('device-kind').textContent = 'Stream Deck';
  $('device-about').textContent = 'A tap is one click of the knob, as on the deck: minus and plus turn it, Press presses it. '
    + 'The left knob sets the brightness, and while Time Warp is on it turns the held fans\' blades; the right knob sets the fans\' speed.';
  $('device-stats').hidden = true; if ($('device-note')) $('device-note').hidden = true; if ($('device-dials')) $('device-dials').hidden = false;
  updateDialCard(); $('device-card').hidden = false; root.classList.add('touched');
}
function updateDialCard() {
  if (dialShown === null) return;
  const blocks = [...document.querySelectorAll('#device-dials [data-dial]')], live = blocks.some(block => deckPictures?.dialInfo(block.dataset.dial));
  $('device-status').dataset.state = live ? 'connected' : 'missing';
  $('device-status-text').textContent = live ? 'On the deck now' : 'Not available now';
  $('device-where').textContent = live ? '' : 'The deck is not there';
  for (const block of blocks) {
    const info = deckPictures?.dialInfo(block.dataset.dial);
    block.querySelector('[data-sets]').textContent = info ? DIAL_SETS[info.sets] ?? '' : '';
    block.querySelector('[data-value]').textContent = info ? info.value : '—';
    for (const button of block.querySelectorAll('button')) button.disabled = !info;
  }
}
// What went wrong with a press, in the page's own words, in the open card (the
// keyboard's after a key).
function showPressTrouble(code) {
  if (dialShown === null || $('device-card').hidden) showDevice('keyboard');
  const note = $('device-note');
  if (note) {note.textContent = pressWords(code, parentTransport); note.hidden = false;}
}
for (const button of document.querySelectorAll('#device-dials button')) button.addEventListener('click', () => {
  const dial = button.closest('[data-dial]')?.dataset.dial;
  if (dialShown === null || !dial) return;
  const press = 'press' in button.dataset ? {dial, press: true} : {dial, turn: Number(button.dataset.turn)};
  sendPress(press).then(answer => {
    if (answer.ok) {if ($('device-note')) $('device-note').hidden = true;}
    else showPressTrouble(answer.error);
  });
});
// The ZWA-2 on the desk; its cable goes under the case until the
// stream's usb event says which front socket it is in.
const antenna = plan.antenna ? createCaseAntenna(T) : null;
if (antenna) {scene.add(antenna.root, antenna.cable); setAntennaCable(T, antenna, null); antenna.cable.visible = cableShows(null);}
// The ST100 headset stand on the desk; its cable
// likewise goes under the case until the usb event names its front socket.
const stand = plan.stand ? createCaseStand(T) : null;
if (stand) {scene.add(stand.root, stand.cable); setStandCable(T, stand, null); stand.cable.visible = cableShows(null);}
// The RAM, in the drawn board's slots: a stick in each slot the stream's
// memory event reports one in, where this PC has its memory drawn
// (plan.memory), the lit ones tied to the lights whose layout names their
// slots; with the lit sticks alone, a stick in each slot such a light names.
const rack = board ? createCaseRam(T) : null;
if (rack) scene.add(rack.root);
// The R9700s that stand, each in the slot this PC's build names, their brackets in
// place of the slot covers they take.
const gpus = plan.cards.length ? createCaseGpus(T, plan.cards) : null;
if (gpus) scene.add(gpus.root);
// The Ryzen 9 5900XT in the AM4 socket (its cooler is not drawn).
const cpu = plan.processor ? createCaseCpu(T) : null;
if (cpu) scene.add(cpu.root);
// The other PC on the desk, past the pad's far-left corner, its glass turned
// to the eyes of whoever sits at the monitor (case-second-pc.js): its
// case with the power supply, and in it its board, its memory, its cooler and
// its graphics card on the case's vertical bracket, each left out by itself
// if it cannot be built. Its fans come from that machine's own map (below).
// Its glass reflects the same studio as this PC's. It builds in its own step:
// it takes longer than the case. The cooler's lit parts
// (`second.cooler.pump.lights`), its screen (`second.cooler.screen`) and the
// card's five lit parts (`second.card.lights`) are built dark and lit below,
// as that PC shows them. It stands only where this PC leads a PC whose map it
// holds (plan.second); elsewhere there is none, and nothing below is built.
if (plan.second) {step('Building the other PC'); await breathe();}
const second = plan.second ? createSecondPC(T, {anisotropy: Math.min(8, renderer.capabilities.getMaxAnisotropy())}) : null;
if (second) {
  performance.mark('fans:other PC built');
  scene.add(second.root);
  second.glass.envMap = glassStudio;
  // Its first tab is named for the case that stands (case-second-pc.js, SECOND_PC_TABS), as its map changes it (dressMapped).
  const tab = document.querySelector('[data-view="second"]');
  if (tab) tab.textContent = second.tab;
}
// The key light's shadow does not reach this far out on the desk (its map
// covers this PC's case), so the other PC stands on the same soft contact
// shadow as this PC's case, fitted to its body: one more draw of that plane.
if (second) {
  const shade = caseShade();
  shade.visible = true;           // its own, whether or not this PC's case stands
  second.root.add(shade);
}
// The floor's mirror shows what stands within a hand's width of the floor: its
// parts wholly above twice that (the top) show nothing in it, as the fans'
// rule (measured: one level on about a hundred pixels of the Desk tab). Its
// power supply stays in it: through the rear opening and the glass it shows.
// Its board, memory, cooler and graphics card (with its bracket) stand deep in
// the case and are left out of it as this PC's are (trimMirror): the board's
// lowest parts, which that rule would keep, changed 0.46 % of the Desk tab's
// pixels by one level at most at 1600 × 900 and cost about 0.2 ms a frame
// (measured).
if (second) {
  second.root.updateMatrixWorld(true);
  const drawn = new T.Box3();
  second.root.traverse(object => {if (object.isMesh && drawn.setFromObject(object).min.y > 2 * MIRROR_REACH) object.layers.set(UNMIRRORED);});
  for (const part of [second.board, second.ram, second.cooler, second.card]) part?.root.traverse(object => {if (object.isMesh) object.layers.set(UNMIRRORED);});
}
// Its fans, where that PC's own map says each sits (case-second-fans.js, from
// the stream's `machines` event): none until the event comes. They are not in
// the floor's mirror. `secondMachine` is that PC as the event last told it.
// Its cooler's two groups of lights and its graphics card's five lit parts are painted from the same frames, each by
// its own painter (case-second-lights.js); a part that could not be drawn has none.
// A mapped PC's cooler is the one that stands in its case: the one its own 7000D is built with, or the head a case
// without one is given where its map places a cooler (`pc.head`), whose painters are made when it first stands.
function mappedPainters(pc) {
  const built = createCoolerPainters(T, pc.cooler?.pump, pc.root), card = createCardPainters(T, pc.card);
  let head = null, spare = {};
  const cooler = kind => (device, colors) => {
    const stands = pc.head;
    if (stands && stands !== head) {head = stands; spare = createCoolerPainters(T, head, pc.root);}
    const paint = (stands ? spare : built)[kind];
    return typeof paint === 'function' ? paint(device, colors) : false;
  };
  return {titan: cooler('titan'), cap: cooler('cap'), ...card};
}
const secondFans = second ? createSecondFans(T, second.root, {painters: mappedPainters(second)}) : null;
let secondMachine = null;
// Its colours, kept from the last `machine-lighting` frame and painted when its `machines` entry comes (case-live.js).
const secondLighting = second ? new MachineLighting((key, rgb) => secondFans.light(key, rgb)) : null;
// This PC itself, where it stands in the main place: its fans, its cooler's lights and its colours in the very way
// (the event's `own` is its `machines` entry, and its frames go by the same event as the machine `own`). `ownMachine`
// is that entry as last told: null when the app does not say, undefined before the stream has said anything.
// `ownSaid` is what stands of it and why, in words (ownPcStatus); `ownFrame` its last frame of colours, for the list.
const ownFans = ownPc ? createSecondFans(T, ownPc.root, {painters: mappedPainters(ownPc), called: 'This PC', device: 'own-pc', ids: 'own'}) : null;
let ownMachine, ownSaid = ownPc ? ownPcStatus(undefined) : null, ownFrame = null;
const ownLighting = ownPc ? new MachineLighting((key, rgb) => {
  ownFrame = rgb && typeof ownMachine?.key === 'string' && key === ownMachine.key ? rgb : null; lightsDirty = true;
  return ownFans.light(key, rgb);
}) : null;
placeOwnWords();          // until the stream has said: what the page waits for
// Its cooler's round screen shows the frame the real one shows: the pictures come once, a small sheet a theme, and
// then only the number of the frame (case-second-screen.js; nothing of it comes from that PC).
const secondScreen = second ? createSecondScreen(T, second.cooler?.screen ?? null, {decode: loadStill}) : null;
// Which frame it shows, kept from the last `machine-screen` and shown when that PC's `machines` entry comes (case-live.js).
const secondScreenFrame = second ? new MachineScreen(entry => secondScreen.show(entry)) : null;
// Printed chassis, board, RAM and card markings from the reference photos, on their surfaces.
function printMarkings(marks) {
  for (const mark of marks) {
    const c = document.createElement('canvas'), ctx = c.getContext('2d'), font = mark.font ?? '500 64px system-ui,sans-serif';
    ctx.font = font; c.width = Math.ceil(ctx.measureText(mark.label).width) + 16; c.height = 88;
    ctx.font = font; ctx.fillStyle = mark.color ?? '#91989e'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle'; ctx.fillText(mark.label, c.width / 2, 46);
    const texture = new T.CanvasTexture(c); texture.colorSpace = T.SRGBColorSpace; texture.anisotropy = 4;
    const scale = Math.min(mark.width / c.width, mark.height / 64);
    const plane = new T.Mesh(new T.PlaneGeometry(c.width * scale, c.height * scale),
      new T.MeshStandardMaterial({map: texture, transparent: true, depthWrite: false, roughness: .55, metalness: 0, emissive: 0xffffff, emissiveMap: texture, emissiveIntensity: .05}));
    plane.position.fromArray(mark.position); plane.rotation.set(...mark.rotation); plane.name = mark.label + ' marking'; plane.renderOrder = 1; plane.layers.set(UNMIRRORED);
    mark.parent.add(plane);
  }
}
printMarkings([model, board, gpus, cpu, second].flatMap(thing => thing?.markings ?? []));
// The floor's mirror is small and soft: it leaves out what would not show in
// it, the parts deep in the case and the pad and what lies on it behind it.
// Only their meshes move layer; a stick's glow stays a light in both pictures.
function trimMirror() {
  for (const root of [board?.root, rack?.root, gpus?.root, cpu?.root, pad?.root, pad?.cable, mouse?.root, mouse?.cable, monitor?.root, monitor?.cable,
    keyboard?.root, keyboard?.cable])
    root?.traverse(object => {if (object.isMesh) object.layers.set(UNMIRRORED);});
}
trimMirror();
// The power supply's fan turns where the supply is drawn; where the PC has its
// readings and no drawing of it (plan.psuReading), its speed is kept for the list.
const psuMotion = plan.psu || plan.psuReading ? createFanMotion(T, {root: model?.psuFan ?? new T.Group(), rotor: model?.psuRotor ?? new T.Group(),
  mount: {size: 140}, pose: {airflow: 1}, spin: -1}, {flow: false}) : null;
// The Y lattices keep their share of steel when a hole is smaller than a
// pixel; that needs the multisampled target, without it the panels would close up.
if (msaa > 1) meshCoverage(T, scene);

// A thin teal frame, drawn over everything, marks the selected fan.
const marker = (() => {
  const shape = new T.Shape(), path = (p, half, r) => {
    p.moveTo(-half + r, -half); p.lineTo(half - r, -half); p.quadraticCurveTo(half, -half, half, -half + r); p.lineTo(half, half - r);
    p.quadraticCurveTo(half, half, half - r, half); p.lineTo(-half + r, half); p.quadraticCurveTo(-half, half, -half, half - r);
    p.lineTo(-half, -half + r); p.quadraticCurveTo(-half, -half, -half + r, -half); p.closePath(); return p;
  };
  path(shape, 76.5, 14); shape.holes.push(path(new T.Path(), 74.6, 12.5));
  const material = new T.MeshBasicMaterial({color: new T.Color(0x81d8c6).multiplyScalar(2), toneMapped: false, side: T.DoubleSide, transparent: true, depthWrite: false, depthTest: false});
  const group = new T.Mesh(new T.ShapeGeometry(shape, 6), material);
  group.visible = false; group.renderOrder = 10; group.layers.set(UNMIRRORED); scene.add(group);
  return {group, material};
})();

// ---- the fans ---------------------------------------------------------------
// The twelve fans of the FRAME 5000D, where it stands: on any other PC there
// are none here, and no saved fan map is asked of it.
const initialLayout = savedLayout;
const ids = Object.keys(CASE_MOUNTS);
if (plan.pc) {
  step('Connecting to the fans');
  if (!validLayout(initialLayout, ids) || !Array.isArray(inventory?.fans) || !ids.every(id => inventory.fans.some(f => f.id === id))) {
    fail('The saved fan map is incomplete.');
    throw new Error('The complete saved fan map could not be loaded.');
  }
}
const fanViews = new Map(), motions = new Map(), glows = new Map(), tags = new Map(), rows = new Map();
for (const fan of plan.pc ? inventory.fans : []) {
  if (!CASE_MOUNTS[fan.id]) continue;
  const view = createCaseFan(T, fan, initialLayout.fans[fan.id]);
  setFanPower(view, 0); scene.add(view.root); fanViews.set(fan.id, view); motions.set(fan.id, createFanMotion(T, view));
  motions.get(fan.id).flow.mesh.layers.set(UNMIRRORED);
  const light = new T.PointLight(0x000000, 0, SPILL_REACH, 1); light.userData.color = new T.Color(0, 0, 0); light.userData.level = 0;
  scene.add(light); glows.set(fan.id, light);
  const tag = document.createElement('div'); tag.className = 'tag'; tag.innerHTML = '<b>—</b><span class="unit">rpm</span><span class="temp"></span>';
  $('tags').append(tag); tags.set(fan.id, tag);
  const row = document.createElement('li'), button = document.createElement('button');
  button.type = 'button'; button.innerHTML = `<i class="swatch"></i><span class="name"></span><span class="sub"></span><span class="value">—</span>`;
  button.querySelector('.name').textContent = fan.name || CASE_MOUNTS[fan.id].location;
  button.querySelector('.sub').textContent = `${fan.model}${CASE_MOUNTS[fan.id].size} · ${CASE_MOUNTS[fan.id].location}`;
  button.addEventListener('click', () => {closeList(); selectFan(fan.id, true);});
  row.append(button); $('fan-rows').append(row); rows.set(fan.id, button);
}
// Build the towers after the fans. Making meshes consumes random numbers
// that would otherwise change the starting points of the airflow trails.
// Keep the two wire positions even when a build fails. The second tower
// must never take the first one's colours or card.
const towers = plan.towers ? TOWER_POSES.map((_, i) => {
  try {
    const tower = createTower(T, i);
    scene.add(tower.root);
    return tower;
  } catch (error) {
    console.warn('Could not draw LT100 tower', i + 1, error);
    return null;
  }
}) : null;
// The front light line's glow into the case: the case's own, as the line is.
const stripGlow = model ? new T.PointLight(0x000000, 0, SPILL_REACH, 1) : null;
if (stripGlow) {stripGlow.position.set(300, 70, 0); stripGlow.userData = {color: new T.Color(0, 0, 0), level: 0}; scene.add(stripGlow);}
// The lights that spill into the case: each fan's and the line's.
const spillLights = () => [...glows.values(), ...(stripGlow ? [stripGlow] : [])];

let lastLayoutBody = '';
function applyLayout(layout) {
  if (!validLayout(layout, ids)) throw new Error('Saved fan layout unavailable');
  const body = JSON.stringify(layout); if (body === lastLayoutBody) return;
  fanViews.forEach((view, id) => {
    setCaseFanPose(T, view, layout.fans[id]);
    // Each fan's light sits well inside the case, toward the middle of its own
    // part of the case (below or above the glass's lower edge at 200 mm), so it
    // lights the case round the fan; close to its own blades it would wash
    // them out to white, and on a panel it would leave a hot spot.
    const toward = new T.Vector3(0, view.root.position.y < 200 ? 110 : 330, 0).sub(view.root.position);
    const inward = toward.clone().normalize().multiplyScalar(Math.min(SPILL_INSET, toward.length() * .9));
    glows.get(id).position.copy(view.root.position).add(inward);
    // The floor's mirror fades a hand's width up: a fan wholly above twice
    // that has nothing to show in it, and no fan's hub has.
    const high = view.root.position.y - view.size / 2 > 2 * MIRROR_REACH;
    for (const mesh of [view.frame, view.lights, view.blades]) mesh.layers.set(high ? UNMIRRORED : 0);
    view.hub.layers.set(UNMIRRORED);
  });
  lastLayoutBody = body; placeMarker(); updateDetails();
}
let liveFans = 0, connected = false, lights = new Map(), lightingLayout = null, lightStates = {}, lightsDirty = true, lastRows = 0, statusShown = '';
// Every light arrives by id; the view draws the fans, the strip, the mouse,
// the headset stand, lighting towers, mouse pad, keyboard with its Stream Deck's keys
// and dial rings, and the RAM sticks it has slots for.
function paintLighting(next) {
  lights = next;
  const live = paintLights(T, {fanViews, model, mouse, rams: rack?.sticks, stand, towers, pad, keyboard}, lights);
  deckPictures?.setLive(keyboard.deckLive);         // the deck's pictures only while its light is live
  fanViews.forEach((view, id) => glows.get(id).userData.color.setRGB(...view.average));
  stripGlow?.userData.color.setRGB(...model.lighting.average);
  liveFans = live.fans; updateStatus(); lightsDirty = true;
}
if (plan.pc) applyLayout(initialLayout);
paintLighting(new Map());
// The key light's shadow is drawn again only when a part that casts one moves.
const redrawShadows = staticShadows(renderer, [...[...fanViews.values()].map(view => view.rotor), model?.psuRotor]);
// The occlusion and spill volumes: the materials compile against ones that
// occlude nothing, and they are baked from the parts where they stand once
// the stream has placed the sticks (or after 3 s without it), and again only
// when the fans or the sticks have moved, coalesced into one bake. The spill
// also stops at the stand, antenna and lighting towers on the desk.
const solids = [model, board, rack, gpus, cpu].filter(Boolean).map(thing => thing.root).concat([...fanViews.values()].map(view => view.root));
// Spill lights that stand close together share a channel of the spill volume.
function spillGroups() {
  const lights = spillLights(), {groups, channelOf} = groupSpill(lights.map(light => ({position: light.position.toArray(), reach: light.distance})));
  lights.forEach((light, i) => {light.userData.spill = channelOf[i];});
  spillOrder(scene, occlusion);
  return groups;
}
const occlusion = occlusionState(T); applyOcclusion(T, scene, occlusion);
const arrangement = () => lastLayoutBody + [...(rack?.slots ?? [])].map(([slot, view]) => `|${slot}:${view.key}`).join('');
let arranged = null, bakePending = false;
function moved() {
  // A stick's glow is a light too: each light keeps reading its own channel.
  spillOrder(scene, occlusion); trimMirror();
  const now = arrangement(); if (now === arranged) return;
  arranged = now; redrawShadows(); applyOcclusion(T, scene, occlusion);
  // The volumes are the case's: where none stands nothing occludes and nothing spills, as before any bake.
  if (bakePending || !plan.pc) return;
  bakePending = true;
  setTimeout(() => {
    bakePending = false; updateOcclusion(occlusion, bakeOcclusion(T, solids));
    updateSpill(occlusion, bakeSpill(T, [...solids, ...[stand, antenna, ...(towers ?? [])].filter(Boolean).map(thing => thing.root)], spillGroups()));
  }, 0);
}
spillOrder(scene, occlusion);
setTimeout(() => {if (arranged === null) moved();}, 3000);

// ---- interface --------------------------------------------------------------
// The saved airflow in plain words, against the case wall nearest the fan.
const WALLS = [['the front', [1, 0, 0], 278], ['the back', [-1, 0, 0], 278], ['the glass side', [0, 0, 1], 125],
  ['the cable side', [0, 0, -1], 125], ['the floor', [0, -1, 0], -34], ['the top', [0, 1, 0], 542]];
function words(view) {
  if (!view.pose.airflow) return 'Airflow direction not set in the fan editor.';
  const d = new T.Vector3(0, 0, view.pose.airflow).applyQuaternion(view.root.getWorldQuaternion(new T.Quaternion())), p = view.root.position;
  const [name, outward] = WALLS.map(([wall, n, at]) => [wall, n, Math.abs(at - (n[0] * p.x + n[1] * p.y + n[2] * p.z))]).sort((a, b) => a[2] - b[2])[0];
  const out = d.x * outward[0] + d.y * outward[1] + d.z * outward[2];
  if (out < -.5) return `Pulls air in through ${name}.`;
  if (out > .5) return `Pushes air out through ${name}.`;
  return `Moves air along ${name}.`;
}
// The list's other lights: everything the stream reports that is not a drawn
// fan, a new kind of light included, with its LED count, a swatch of its live
// colours and its state in words.
// (DRAWN: the lights this page paints on a drawing that stands here; a light whose drawing does not is listed like any other.)
const lightRows = new Map(), DRAWN = new Set(plan.lights);
if (towers && !towers.every(Boolean)) DRAWN.delete('light-towers');
// The keyboard's lights and its deck's: one USB device, in one socket (its own hub's).
const KEYBOARD_LIGHTS = ['keyboard', 'deck-keys', 'deck-rings', 'deck-lcd'];
function buildLightRows() {
  const list = $('light-rows'); list.textContent = ''; lightRows.clear();
  for (const device of listedLights(lightingLayout, new Set(fanViews.keys()))) {
    const row = document.createElement('li');
    row.innerHTML = '<i class="swatch"></i><span class="name"></span><span class="sub"></span><span class="value"></span>';
    row.querySelector('.name').textContent = device.name || device.id;
    row.querySelector('.sub').textContent = lightSub(device);
    list.append(row); lightRows.set(device.id, row);
  }
  // After them, where this PC itself stands in the main place: every lit device of its own map, by its name in its
  // map, placed or not. One nobody has placed is lit all the same and drawn nowhere: here it is never dropped.
  ownRows.clear();
  for (const device of ownListed) {
    const row = document.createElement('li');
    row.innerHTML = '<i class="swatch"></i><span class="name"></span><span class="sub"></span><span class="value"></span>';
    row.querySelector('.name').textContent = `${device.name} · ${MAPPED_DEVICE_WORDS[device.kind] ?? MAPPED_DEVICE_WORDS.other}`;
    // (a device the viewer tells a place and no pose of has no drawing here: it is placed, and not in the view)
    const where = !device.place ? 'not placed yet' : Array.isArray(device.at) ? `in the view · ${device.place}` : `${device.place} · not drawn`;
    row.querySelector('.sub').textContent = `${device.lights} LED${device.lights === 1 ? '' : 's'} · ${where}`;
    list.append(row); ownRows.set(device.name, row);
  }
  $('lights-empty').hidden = lightRows.size + ownRows.size > 0;
  lightsDirty = true;
}
// This PC's own devices for that list, as the stream last told them, and what their rows were built from.
const ownRows = new Map();
let ownListed = [], ownListedKey = '[]';
// What stands of this PC in the main place, in words: said in the middle of the page while nothing stands there and
// the page looks there, else in the line at the bottom; nothing when it stands lit and whole. From what the app says
// of its own map (ownPcStatus). Its devices are counted with the lights and listed with them.
function showOwn() {
  ownSaid = ownPcStatus(ownMachine);
  ownListed = Array.isArray(ownMachine?.devices) ? ownMachine.devices.filter(d => typeof d?.name === 'string' && Number.isInteger(d.lights) && d.lights > 0) : [];
  const key = JSON.stringify(ownListed.map(d => [d.name, d.kind, d.lights, d.place ?? null, Array.isArray(d.at)]));
  if (key !== ownListedKey) {ownListedKey = key; buildLightRows();}
  placeOwnWords(); updateStatus(); lightsDirty = true;
}
function placeOwnWords() {
  if (!ownPc) return;
  const middle = !ownPc.drawing && ['pc', 'front', 'back'].includes(currentView) && Boolean(ownSaid.line);
  if (middle) $('nothing-drawn').textContent = ownSaid.line;
  $('nothing-drawn').hidden = !middle;
  $('caption').textContent = middle ? '' : ownSaid.line;
  // The line at the bottom has the row to itself: beside it the hint is squeezed to a word a line on a phone.
  $('hint').hidden = !middle && Boolean(ownSaid.line);
}
// Each of this PC's own devices' colours in its last frame, by its name: the frame runs over the devices of its
// `machines` entry, in that order. Empty when there is no frame for them.
function ownColours() {
  const devices = Array.isArray(ownMachine?.devices) ? ownMachine.devices : [], out = new Map();
  // (as the fans take a frame, case-second-fans.js: only for devices that each say a name and a whole count of lights)
  if (!devices.every(d => typeof d?.name === 'string' && Number.isInteger(d.lights) && d.lights >= 0)) return out;
  if (!ownFrame || ownFrame.length !== 3 * devices.reduce((sum, d) => sum + d.lights, 0)) return out;
  let at = 0;
  for (const d of devices) {
    out.set(d.name, Array.from({length: d.lights}, (_, i) => [ownFrame[at + 3 * i], ownFrame[at + 3 * i + 1], ownFrame[at + 3 * i + 2]]));
    at += 3 * d.lights;
  }
  return out;
}
function lightSub(device) {
  const socket = device.id === 'mouse' ? mouseSocket : device.id === 'headset-stand' ? standSocket : KEYBOARD_LIGHTS.includes(device.id) ? keyboardSocket : null;
  const where = socket ? ` · in ${socket.name}` : '';
  const drawn = DRAWN.has(device.id) || Boolean(rack?.sticks.has(device.id));
  return `${device.led_count} LED${device.led_count === 1 ? '' : 's'}${drawn ? ' · in the view' : device.kind === 'unknown' ? ' · new light' : ''}${where}`;
}
function updateLightRows() {
  lightsDirty = false;
  lightRows.forEach((row, id) => {
    const light = lights.get(id), words = lightWords(light, lightStates[id]);
    row.querySelector('.swatch').style.background = lightSwatch(light);
    row.dataset.state = words.state; row.querySelector('.value').textContent = words.text;
  });
  rows.forEach((button, id) => {button.querySelector('.swatch').style.background = lightSwatch(lights.get(id));});
  if (!ownRows.size) return;
  // This PC's own devices: what the app does with their lights now, and each one's colours in the last frame.
  const colours = ownColours(), held = Boolean(ownMachine?.live);
  const text = !held ? 'Not held' : ownMachine.test ? 'Test picture' : !ownMachine.follows ? 'Still colour' : 'Live';
  ownRows.forEach((row, name) => {
    row.querySelector('.swatch').style.background = lightSwatch(colours.has(name) ? {status: 'ok', colors: colours.get(name)} : null);
    row.dataset.state = held ? 'live' : 'unavailable'; row.querySelector('.value').textContent = text;
  });
}

// Asked for on every lighting frame; the pill is written only when what it says
// changes, so a steady stream does not rebuild it (and restyle the page) 32 times a second.
function updateStatus() {
  const pill = $('status'), text = $('status-text');
  // A PC with the twelve fans counts them, as ever. Any other counts its lights, whatever they
  // are (but a light that reports no colours, the deck's screen), and says so when it has none.
  // (Where this PC itself stands in the main place, each lit device of its own map is one more light: live while the app lights them.)
  const fans = fanViews.size > 0, mapped = ownSaid?.devices ?? 0;
  const all = (fans ? fanViews.size : (lightingLayout?.devices ?? []).filter(device => device.kind !== 'lcd').length) + mapped;
  const on = (fans ? liveFans : [...lights.values()].filter(light => light?.status === 'ok' && light.kind !== 'lcd').length) + (ownMachine?.live ? mapped : 0);
  const state = !connected ? 'connecting' : on === all ? 'live' : on ? 'partial' : 'offline';
  const words = state === 'connecting' ? 'Connecting' : !all ? 'No lights' : state === 'offline' ? 'Lights offline'
    : `${on}/${all} <span class="wide">${fans ? 'fans' : all === 1 ? 'light' : 'lights'} live</span>`;
  if (statusShown === state + '|' + words) return;
  statusShown = state + '|' + words;
  pill.dataset.state = state;
  text.innerHTML = words;
}
function updateDetails(now = performance.now()) {
  // The changed tags' widths are read once all their words are in: the page is
  // laid out once, not once for each tag (a tag's width is its own words').
  const resized = [];
  fanViews.forEach((view, id) => {
    const rpm = motionRPM(motions.get(id), now), temperature = motionTemperature(motions.get(id), now), tag = tags.get(id);
    const rpmText = rpm === null ? '—' : fmt(rpm), tempText = view.fan.model === 'QX' ? (temperature === null ? '—°' : `${temperature.toFixed(1)}°`) : '';
    if (tag.dataset.text !== rpmText + tempText) {
      tag.dataset.text = rpmText + tempText;
      tag.querySelector('b').textContent = rpmText; tag.querySelector('.temp').textContent = tempText;
      resized.push(tag);
      rows.get(id).querySelector('.value').textContent = rpm === null ? '—' : `${rpmText} rpm${tempText ? ' · ' + tempText.replace('°', ' °C') : ''}`;
    }
    tag.classList.toggle('stale', rpm === null);
  });
  for (const tag of resized) tag.dataset.width = String(tag.offsetWidth);
  const psu = psuMotion ? motionRPM(psuMotion, now) : null;
  $('psu').textContent = psu === null ? 'PSU fan —' : `PSU fan ${fmt(psu)} rpm`;
  if (!selected) return;
  const view = fanViews.get(selected), rpm = motionRPM(motions.get(selected), now), temperature = motionTemperature(motions.get(selected), now);
  $('card-rpm').textContent = rpm === null ? '—' : fmt(rpm);
  $('card-rpm-unit').textContent = rpm === null ? 'speed unavailable' : rpm === 0 ? 'rpm · stopped' : 'rpm';
  $('card-temp').hidden = view.fan.model !== 'QX';
  $('card-temp-value').textContent = temperature === null ? '—' : temperature.toFixed(1);
  $('card-air').textContent = words(view);
  $('card-lights').textContent = view.live ? 'Lights live' : 'Lights unavailable';
}
function selectFan(id, fly = false) {
  selected = fanViews.has(id) ? id : null;
  const card = $('fan-card');
  rows.forEach((button, key) => button.setAttribute('aria-current', String(key === selected)));
  $('device-card').hidden = true;
  if (!selected) {card.hidden = true; placeMarker(); return;}
  const view = fanViews.get(selected), mount = CASE_MOUNTS[selected];
  $('card-name').textContent = view.fan.name || mount.location;
  $('card-sub').textContent = `${view.fan.model}${mount.size} · ${mount.location} · channel ${view.fan.channel}`;
  card.hidden = false; root.classList.add('touched');
  placeMarker(); updateDetails();
  if (fly) {
    // Come at the fan from the side it can be seen from: the front fans from
    // the front, the exhaust from behind, floor fans from above the glass
    // side, every other fan through the glass.
    const p = view.root.position, axis = new T.Vector3(0, 0, 1).applyQuaternion(view.root.quaternion);
    const direction = new T.Vector3(...(p.x > 200 ? [1, .3, .42] : p.x < -200 ? [-1, .34, .5] : Math.abs(axis.y) > .7 ? [.3, .95, .85] : [.34, .24, 1])).normalize();
    flyTo({target: p.clone(), position: p.clone().addScaledVector(direction, 600 * mount.size / 140)}, 1000);
    document.querySelectorAll('[data-view]').forEach(b => b.setAttribute('aria-pressed', 'false'));
  }
}
function placeMarker() {
  const view = fanViews.get(selected);
  marker.group.visible = Boolean(view);
  if (!view) return;
  marker.group.scale.setScalar(view.size / 140); marker.group.position.copy(view.root.position); marker.group.quaternion.copy(view.root.quaternion);
}
$('card-close').addEventListener('click', () => selectFan(null));
// A device's card, the ZWA-2's, the stand's, a tower's, the mouse pad's, the
// monitor's, the keyboard's, a graphics card's, the processor's or the other
// PC's: its model, whether the PC sees it and where, what it does. The other
// PC's says whether it is on the line and what is drawn of it.
let usbReading = null, antennaSocket = null, standSocket = null, keyboardSocket = null, gpuReading = null, cpuReading = null, shownDevice = null;
// The monitor: what its glass shows (the stream's screen event) and the card
// socket its cable is in (the display event, through displayPlace).
// The cards that stand, for the monitor's socket and each card's own status.
const drawnCards = gpus?.cards ?? [];
let screenReading = null, monitorPlace = displayPlace(null, drawnCards);
// A card for each device that stands here, and for no other.
const DEVICES = new Map([antenna && ['antenna', {info: ANTENNA_INFO, status: () => antennaStatus(usbReading, antennaSocket)}],
  stand && ['stand', {info: STAND_INFO, status: () => standStatus(usbReading, standSocket)}],
  ...(towers ?? []).map((tower, i) => tower && ['tower-' + (i + 1), {info: tower.info, status: () => towerStatus(usbReading)}]),
  // The pad's port is never mapped: its controller sits behind the pad's own hub.
  pad && ['pad', {info: PAD_INFO, status: () => padStatus(usbReading, null)}],
  monitor && ['monitor', {info: MONITOR_INFO, status: () => monitorStatus(screenReading, monitorPlace.where)}],
  keyboard && ['keyboard', {info: KEYBOARD_INFO, status: () => keyboardStatus(usbReading, keyboardSocket)}],
  ...drawnCards.map(card => [card.id, {info: gpuInfo(card), status: () => gpuStatus(gpuReading, card, drawnCards)}]),
  cpu && ['cpu', {info: CPU_INFO, status: () => cpuStatus(cpuReading)}],
  // (its card is the 7000D's, or the plain box's for a mapped PC in another case: case-second-pc.js, dress)
  second && ['second-pc', {get info() {return second.info;}, status: () => second.status(secondMachine, secondFans.views.size)}],
  // (this PC itself in the main place: the case that stands there, and what the app says of its own map)
  ownPc && ['own-pc', {get info() {return ownPc.info;}, status: () => ownPc.status(ownMachine, ownFans.views.size)}]].filter(Boolean));
function updateDeviceCard() {
  const device = DEVICES.get(shownDevice);
  if (!device) return;
  const status = device.status();
  $('device-status').dataset.state = status.state; $('device-status-text').textContent = status.text; $('device-where').textContent = status.where;
}
function showDevice(id) {
  selectFan(null); shownDevice = id; dialShown = null;
  if ($('device-dials')) $('device-dials').hidden = true;
  if ($('device-note')) $('device-note').hidden = true;
  const {info} = DEVICES.get(id);
  $('device-model').textContent = info.model; $('device-kind').textContent = info.kind; $('device-about').textContent = info.about;
  // A device's own figures (the monitor's size, resolution and refresh rate), when it has any.
  const stats = Array.isArray(info.stats) ? info.stats : [];
  $('device-stats').replaceChildren(...stats.map(text => Object.assign(document.createElement('li'), {textContent: text}))); $('device-stats').hidden = !stats.length;
  updateDeviceCard(); $('device-card').hidden = false; root.classList.add('touched');
}
$('device-close').addEventListener('click', () => {$('device-card').hidden = true; dialShown = null;});
addEventListener('keydown', event => {if (event.key === 'Escape') {closeList(); selectFan(null);}});
function toggle(button, value) {button.setAttribute('aria-pressed', String(value)); return value;}
$('toggle-tags').addEventListener('click', event => {showTags = toggle(event.currentTarget, !showTags); root.classList.toggle('no-tags', !showTags);});
$('toggle-air').addEventListener('click', event => {showAir = toggle(event.currentTarget, !showAir);});
$('toggle-motion').addEventListener('click', event => {motionRunning = !toggle(event.currentTarget, motionRunning);});
toggle($('toggle-motion'), !motionRunning);
reduceMotion.addEventListener('change', event => {if (event.matches) motionRunning = !toggle($('toggle-motion'), true);});
function closeList() {$('fan-list').hidden = true; $('status').setAttribute('aria-expanded', 'false');}
$('status').addEventListener('click', () => {
  const open = $('fan-list').hidden; $('fan-list').hidden = !open; $('status').setAttribute('aria-expanded', String(open));
  if (open) updateLightRows();
});
$('list-close').addEventListener('click', closeList);

// A tap that did not drag picks a fan or opens the antenna's, the headset
// stand's, the mouse pad's, the monitor's, the keyboard's, a graphics card's,
// the processor's or the other PC's card, whichever is nearest (a tap on the
// keyboard hits the pad under it too, further away); a tap on nothing clears
// the choice.
const raycaster = new T.Raycaster(), pointer = new T.Vector2(); let press = null;
raycaster.layers.enableAll();
const cardOf = object => {while (object && !object.userData.gpu) object = object.parent; return object?.userData.gpu;};
canvas.addEventListener('pointerdown', event => {if (event.button === 0) press = {x: event.clientX, y: event.clientY, id: event.pointerId};});
canvas.addEventListener('pointerup', event => {
  const start = press; press = null;
  if (!start || event.pointerId !== start.id || Math.hypot(event.clientX - start.x, event.clientY - start.y) > 6) return;
  const rect = canvas.getBoundingClientRect();
  pointer.set((event.clientX - rect.left) / rect.width * 2 - 1, -(event.clientY - rect.top) / rect.height * 2 + 1);
  raycaster.setFromCamera(pointer, camera);
  const hit = raycaster.intersectObjects([...fanViews.values()].map(v => v.pick), false)[0];
  // What a tap meets of a thing that stands: its model, and its cable while that is drawn.
  const met = thing => thing ? raycaster.intersectObjects([thing.root, ...(thing.cable?.visible ? [thing.cable] : [])], true)[0] : undefined;
  const antennaHit = met(antenna), standHit = met(stand), padHit = met(pad), monitorHit = met(monitor), keyboardHit = met(keyboard);
  const gpuHit = met(gpus), cpuHit = met(cpu), secondHit = met(second), ownHit = met(ownPc);
  closeList();
  const device = [antennaHit && {id: 'antenna', distance: antennaHit.distance}, standHit && {id: 'stand', distance: standHit.distance},
    ...(towers ?? []).map((tower, i) => {
      const hit = met(tower);
      return hit && {id: 'tower-' + (i + 1), distance: hit.distance};
    }),
    padHit && {id: 'pad', distance: padHit.distance}, monitorHit && {id: 'monitor', distance: monitorHit.distance},
    keyboardHit && {id: 'keyboard', distance: keyboardHit.distance},
    gpuHit && {id: cardOf(gpuHit.object), distance: gpuHit.distance},
    cpuHit && {id: 'cpu', distance: cpuHit.distance}, secondHit && {id: 'second-pc', distance: secondHit.distance},
    ownHit && {id: 'own-pc', distance: ownHit.distance}]
    .filter(Boolean).sort((a, b) => a.distance - b.distance)[0];
  if (device && !(hit?.distance < device.distance)) {
    // the deck's keys and its left dial press as on the deck itself; the rest opens the keyboard's card
    if (device.id === 'keyboard' && tapDeck(keyboardHit)) return;
    showDevice(device.id); return;
  }
  selectFan(hit ? hit.object.parent.userData.fanId : null, false);
});

// ---- frame ------------------------------------------------------------------
const anchor = new T.Vector3(), normal = new T.Vector3(), toCamera = new T.Vector3(), worldQuaternion = new T.Quaternion();
// A tag shows only for a fan seen through glass or mesh. Tags of nearer
// fans are placed first; a tag that would cover one already placed moves
// down a row, and fades out if it still cannot fit.
// The tags' working list lives across frames (one entry per fan, refilled in
// the fans' order each frame), and a tag's style is written only when it
// changes, so a still view neither allocates nor restyles the page.
const tagItems = [], placedTags = [];
const tagFree = (item, w, y, count) => {
  for (let k = 0; k < count; k++) {const p = placedTags[k]; if (Math.abs(p.x - item.x) < (p.w + w) / 2 + 3 && Math.abs(p.y - y) < 20 + 2) return false;}
  return true;
};
const byTagOrder = (a, b) => (b.id === selected) - (a.id === selected) || a.depth - b.depth;
function placeTags() {
  if (!showTags) return;
  let n = 0;
  fanViews.forEach((view, id) => {
    view.root.getWorldQuaternion(worldQuaternion); normal.set(0, 0, 1).applyQuaternion(worldQuaternion);
    toCamera.copy(camera.position).sub(view.root.position).normalize();
    const facing = normal.dot(toCamera); if (facing < 0) normal.negate();
    // A fan seen face-on carries its tag on its face; seen edge-on, at its middle.
    anchor.copy(view.root.position).addScaledVector(normal, Math.abs(facing) > .45 ? FAN_DEPTH / 2 + 4 : 0);
    const clear = caseSeeThrough(camera.position, anchor); anchor.project(camera);
    const item = tagItems[n] ??= {id: null, facing: 0, x: 0, y: 0, depth: 0, visible: false};
    item.id = id; item.facing = Math.abs(facing); item.x = (anchor.x + 1) / 2 * width; item.y = (1 - anchor.y) / 2 * height; item.depth = anchor.z;
    item.visible = clear && anchor.z < 1 && Math.abs(anchor.x) < 1.1 && Math.abs(anchor.y) < 1.1;
    n++;
  });
  tagItems.length = n; tagItems.sort(byTagOrder);
  let placed = 0;
  for (const item of tagItems) {
    const tag = tags.get(item.id), w = Number(tag.dataset.width) || 64, h = 20;
    let y = item.y;
    for (let i = 0; i < 2 && !tagFree(item, w, y, placed); i++) y += h + 3;
    const shown = item.visible && tagFree(item, w, y, placed);
    if (shown) {
      const p = placedTags[placed] ??= {x: 0, y: 0, w: 0}; p.x = item.x; p.y = y; p.w = w; placed++;
      const transform = `translate3d(${item.x.toFixed(1)}px,${y.toFixed(1)}px,0) translate(-50%,-50%)`;
      if (tag.lastTransform !== transform) tag.style.transform = tag.lastTransform = transform;
    }
    const opacity = shown ? String(item.id === selected ? 1 : .5 + .5 * item.facing) : '0';
    if (tag.lastOpacity !== opacity) tag.style.opacity = tag.lastOpacity = opacity;
    if (tag.lastChosen !== (item.id === selected)) tag.classList.toggle('chosen', tag.lastChosen = item.id === selected);
  }
}
// The light each fan throws stays round the fan: it rises gently with the
// fan's brightness (about a third of linear at full brightness), falls off
// with distance rather than its square and ends within SPILL_REACH, and
// follows colour changes over half a second, so a bright scene changing
// eight times a second neither floods nor strobes the case.
const LIGHT_GAIN = 1400, hue = new T.Color(), spill = level => level / (level + .3) * .45;
const inView = new T.Frustum(), viewProjection = new T.Matrix4();
let power = 0, revealAt = Infinity, lastDrawn = performance.now(), lastDetails = 0, slow = 0, lastQuality = 0, sheen = hdr;
function renderFrame(now) {
  if (document.hidden) return;
  // An idle view draws at most 60 frames a second; a moving one draws every frame.
  if (!interacting && !flight && now - lastDrawn < 15.5) return;
  const delta = Math.min(.1, (now - lastDrawn) / 1000); lastDrawn = now;
  const due = playout.take(performance.now()); if (due) paintLighting(due);
  advanceFlight(now); controls.update();
  const fade = reduceMotion.matches ? 1 : Math.min(1, Math.max(0, (now - revealAt) / 1100));
  if (fade !== power) {power = fade; fanViews.forEach(view => setFanPower(view, easeOut(power)));}
  motions.forEach((motion, id) => advanceFanMotion(T, motion, delta, now, {running: motionRunning, trails: showAir && power > .5, selected: id === selected}));
  if (psuMotion) advanceFanMotion(T, psuMotion, delta, now, {running: motionRunning, trails: false});
  const k = 1 - Math.exp(-delta * 2);
  for (const light of spillLights()) {
    const c = light.userData.color, level = Math.max(c.r, c.g, c.b);
    light.userData.level += (level - light.userData.level) * k;
    if (level > 1e-5) light.color.lerp(hue.setRGB(c.r / level, c.g / level, c.b / level), k);
    light.intensity = LIGHT_GAIN * spill(light.userData.level) * easeOut(power) * (light === stripGlow ? .1 : 1);
  }
  if (marker.group.visible) marker.material.opacity = .62 + .3 * Math.sin(now / 420);
  if (now - lastDetails > 500) {updateDetails(now); lastDetails = now;}
  if (lightsDirty && !$('fan-list').hidden && now - lastRows > 250) {updateLightRows(); lastRows = now;}
  placeTags();
  // The glass's picture is drawn only while the glass, or its light on the pad, is in the picture.
  camera.updateMatrixWorld(); inView.setFromProjectionMatrix(viewProjection.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
  const glassSeen = Boolean(monitor) && (inView.intersectsBox(monitor.reach[0]) || inView.intersectsBox(monitor.reach[1]));
  if (monitor) {glass.update(now, glassSeen); monitor.pool.visible = glass.lit;}
  post.render(mirror.show(sheen, delta));
  // If the device keeps missing frames, the monitor's moving picture halves
  // its rate first (while one plays in view), then the floor's sheen goes (its
  // second picture of the scene with it), then the resolution a step at a
  // time, never below 1.25; a phone holding a steady 30 in low-power mode is
  // not slow.
  slow = slow * .98 + (delta > .038 ? .02 : 0);
  const glassBusy = glassSeen && glass.playing && glass.rate > SCREEN_SLOW_HZ;
  if (slow > .6 && now - lastQuality > 4000 && (glassBusy || sheen || pixelRatio > 1.25)) {
    if (glassBusy) glass.rate = SCREEN_SLOW_HZ;
    else if (sheen) sheen = false; else {pixelRatio = Math.max(1.25, pixelRatio - .25); resize();}
    lastQuality = now; slow = 0;
  }
}

// ---- first frame ------------------------------------------------------------
step('Preparing the light');
await breathe();
// The see-through two-sided parts drawn as two groups, without a shader
// rebuild per pass (case-look.js); the selection frame keeps its one
// material, whose opacity pulses.
splitTwoSided(T, scene, object => object === marker.group);
// The case a mapped PC's own map names: the 7000D, or the plain box for any
// other name, and its cooler's head where the map places one in a case that
// has no cooler of its own (case-second-pc.js, dress). `machine` is that PC as
// the stream's `machines` event tells it: the other PC, or this PC itself in
// the main place. What is built for it is built here, after the passes over
// every material of the page have run (the holes' coverage, the occlusion,
// the two-sided split above), so it is given them itself, once (`pc.late`),
// after its print and before its place in the floor's mirror or out of it, as
// every part is at the page's start. Its tab (`tab`, when it has one of its
// own) and its card (`card`) say which case stands; the card only if it is
// open. Returns true when the picture changed.
const latePassed = new WeakSet();
function dressMapped(pc, machine, tab, card) {
  if (!pc.dress(machine?.case, machine?.devices)) return false;
  for (const built of pc.late) {
    if (latePassed.has(built.root)) continue;
    latePassed.add(built.root);
    printMarkings(built.markings ?? []);
    if (msaa > 1) meshCoverage(T, built.root);
    applyOcclusion(T, built.root, occlusion); splitTwoSided(T, built.root);
    trimHigh(built.root);
  }
  if (tab) document.querySelector(tab).textContent = pc.tab;
  if (shownDevice === card && !$('device-card').hidden) showDevice(card);
  return true;
}
// A mesh wholly above twice the floor mirror's reach shows nothing in it and is left out of it, as the other
// PC's case is at its start.
const mirrorBox = new T.Box3();
function trimHigh(root) {
  root.updateWorldMatrix(true, true);
  root.traverse(object => {if (object.isMesh && mirrorBox.setFromObject(object).min.y > 2 * MIRROR_REACH) object.layers.set(UNMIRRORED);});
}
flyTo(viewPose(plan.home), 0);
const intro = !reduceMotion.matches;
if (intro) {
  // Start a little wide and to the left, then settle into the home view.
  const pose = viewPose(plan.home), offset = pose.position.clone().sub(pose.target);
  offset.applyAxisAngle(new T.Vector3(0, 1, 0), -.62).multiplyScalar(1.28).setY(offset.y * 1.5);
  camera.position.copy(pose.target).add(offset); controls.update();
}
try {
  if (renderer.compileAsync) await renderer.compileAsync(scene, camera);
} catch (_) { /* the first frame compiles anything left */ }
for (const material of post.materials) {post.quad.material = material; renderer.compile(post.postScene, post.postCamera);}
performance.mark('fans:compiled');
post.render();
performance.mark('fans:first frame');
await breathe();
root.classList.add('ready'); revealAt = performance.now() + 250;
if (intro) flyTo(viewPose(plan.home), 1600, easeOut);
setTimeout(() => $('loader').remove(), 900);

// ---- live data --------------------------------------------------------------
// The mouse's, the antenna's, the headset stand's, the mouse pad's and the
// keyboard's real sockets, from the host's USB tree on the stream's usb event
// (usb_ports.py): the mouse's cable reaches the socket of the pad's own hub it
// is plugged into (it shares the pad controller's root port and hubs;
// PAD_HUB_PORTS), otherwise the rear sockets; the antenna's and the stand's
// the front ones (the stand by its own USB hub, 0a36, which sits straight in
// the port); the keyboard's whichever socket its own hub, 2b19, sits straight
// in (the keyboard and the deck are behind it). A socket not mapped yet
// leaves the cable under the case.
// A socket is one of a thing that stands: with no board or no case drawn its
// sockets are not there, and the cable has no socket to go to.
let mouseSocket = null;
function placeUSB(reading) {
  const id = usbSocketFor(reading, '1b1c', '1b5c');
  const port = mousePadPort(reading);
  mouseSocket = port !== null ? pad?.sockets[PAD_HUB_PORTS[port]] ?? null : id ? board?.sockets[id] ?? null : null;
  if (mouse) {setMouseCable(T, mouse, mouseSocket); mouse.cable.visible = cableShows(mouseSocket);}
  const front = usbSocketFor(reading, ANTENNA_USB.vendor, ANTENNA_USB.product), hub = usbSocketFor(reading, STAND_USB.vendor, STAND_USB.product);
  usbReading = reading; antennaSocket = front ? model?.sockets[front] ?? null : null; standSocket = hub ? model?.sockets[hub] ?? null : null;
  const keyboardHub = usbSocketFor(reading, KEYBOARD_USB.vendor, KEYBOARD_USB.product);
  keyboardSocket = keyboardHub ? board?.sockets[keyboardHub] ?? model?.sockets[keyboardHub] ?? null : null;
  for (const id of ['mouse', 'headset-stand', ...KEYBOARD_LIGHTS]) {
    const row = lightRows.get(id), device = lightingLayout?.devices?.find(d => d.id === id);
    if (row && device) row.querySelector('.sub').textContent = lightSub(device);
  }
  if (antenna) {setAntennaCable(T, antenna, antennaSocket); antenna.cable.visible = cableShows(antennaSocket);}
  if (stand) {setStandCable(T, stand, standSocket); stand.cable.visible = cableShows(standSocket);}
  if (keyboard) {setKeyboardCable(T, keyboard, keyboardSocket); keyboard.cable.visible = cableShows(keyboardSocket);}
  updateDeviceCard(); redrawShadows(); trimMirror();
}
const playout = new FramePlayout();
const live = new LiveConnection({
  url: new URL('api/stream', viewerBase).href,
  ...(parentTransport ? {createSource: () => new ParentEventSource()} : {}),
  // A frame with the engine's clock is shown on that clock (FramePlayout); one without, at once.
  onLighting(next, clock) {
    connected = true;
    if (clock) playout.push(next, clock.engine_ms, performance.now());
    else {playout.clear(); paintLighting(next);}
  },
  onLightingLayout(layout) {
    lightingLayout = layout;
    printMarkings(rack ? setRamSlots(T, rack, layout.devices) : []); paintLighting(lights); moved();
    buildLightRows();
  },
  onLightingState(value) {lightStates = value?.devices && typeof value.devices === 'object' ? value.devices : {}; lightsDirty = true;},
  onUSB: placeUSB,
  // Every stick the board lists stands where this PC has its memory drawn; without that, only the lit ones the layout names.
  onMemory(memory) {printMarkings(rack && plan.memory ? setRamModules(T, rack, memory) : []); paintLighting(lights); buildLightRows(); moved();},
  onGPUs(reading) {gpuReading = reading; updateDeviceCard();},
  onCPU(reading) {cpuReading = reading; updateDeviceCard();},
  onScreen(reading) {screenReading = reading; glass?.set(reading); updateDeviceCard();},
  onDeck(value) {deckPictures?.onDeck(value); updateDialCard();},
  onDeckScreen(value) {deckPictures?.onScreen(value);},
  // A mapped PC's events are heard only where one stands: the other PC, or this PC itself in the main place.
  ...(second || ownPc ? {
  onMachines(value) {
    // The other PC's fans: built anew only when its map changed, painted when a test picture stands on one.
    if (second) {
      secondMachine = Array.isArray(value?.machines) ? value.machines[0] ?? null : null;
      if (dressMapped(second, secondMachine, '[data-view="second"]', 'second-pc')) moved();
      if (secondFans.set(secondMachine)) {
        secondFans.group.traverse(object => {if (object.isMesh) object.layers.set(UNMIRRORED);});
        moved();
      }
      secondLighting.machineIs(secondMachine?.machine); secondScreenFrame.machineIs(secondMachine?.machine);
    }
    // This PC's own map, the same way, from the event's `own`. It stands under the key light, so its shadow is drawn again.
    if (ownPc) {
      ownMachine = value?.own && typeof value.own === 'object' ? value.own : null;
      const dressed = dressMapped(ownPc, ownMachine, '[data-view="pc"]', 'own-pc'), stood = ownFans.set(ownMachine);
      if (stood) trimHigh(ownFans.group);
      if (dressed || stood) {ownShade.visible = Boolean(ownPc.drawing); redrawShadows(); moved();}
      ownLighting.machineIs(ownMachine?.machine);
      showOwn();
    }
    updateDeviceCard();
  },
  // What a mapped PC shows of the theme, frame by frame, on its drawn fans; dark when it shows none.
  onMachineLighting(value) {secondLighting?.lighting(value); ownLighting?.lighting(value);},
  // The pictures the other PC's cooler's screen shows, and which of them it shows now; dark when it follows no beat
  // or the theme has no picture for the screen. (The app shows no picture on this PC's own cooler: its drawn screen stays dark.)
  onMachineScreenPictures(value) {secondScreen?.pictures(value);},
  onMachineScreen(value) {secondScreenFrame?.screen(value);},
  } : {}),
  // The cable moves only when the report names another socket; a monitor asleep keeps its last one.
  onDisplay(reading) {
    monitorPlace = displayPlace(reading, drawnCards);
    if (monitor) {setMonitorCable(T, monitor, monitorPlace.socket); monitor.cable.visible = cableShows(monitorPlace.socket);}
    updateDeviceCard(); trimMirror();
  },
  onMotion(data, receivedAt) {
    connected = true;
    const samples = new Map((data.fans ?? []).map(f => [f.id, f]));
    motions.forEach((motion, id) => setMotionTelemetry(motion, samples.get(id), receivedAt));
    if (psuMotion) setMotionTelemetry(psuMotion, samples.get('psu'), receivedAt);
    updateDetails();
  },
  // The saved fans are the FRAME 5000D's: a PC without it has none to place, and none to miss.
  onLayout(layout) {if (!plan.pc) return; applyLayout(layout); moved(); $('caption').textContent = '';},
  onLayoutError() {if (plan.pc) $('caption').textContent = 'Saved positions unavailable · showing the last arrangement';},
  onOffline() {
    playout.clear(); paintLighting(new Map()); lightStates = {}; motions.forEach(motion => setMotionTelemetry(motion, null, performance.now()));
    if (psuMotion) setMotionTelemetry(psuMotion, null, performance.now());
    cpuReading = null; screenReading = null; glass?.set(null); updateDeviceCard(); updateDetails();
    deckPictures?.offline(); updateDialCard(); secondScreenFrame?.screen(null); secondLighting?.lighting(null);
    // This PC's own map: unlit, and nothing is known of it until the stream says it again.
    if (ownPc) {ownLighting.lighting(null); ownMachine = undefined; showOwn();}
  },
});
const activity = new ViewerActivity({
  start() {live.start(); lastDrawn = performance.now(); renderer.setAnimationLoop(renderFrame);},
  stop() {renderer.setAnimationLoop(null); live.stop();},
});
new IntersectionObserver(entries => activity.update({visible: entries.some(entry => entry.isIntersecting)})).observe(stage);
document.addEventListener('visibilitychange', () => activity.update({pageVisible: !document.hidden}));
window.addEventListener('pagehide', () => activity.update({pageVisible: false}));
window.addEventListener('pageshow', () => activity.update({pageVisible: !document.hidden}));
activity.update({pageVisible: !document.hidden});
updateStatus();

// ---- for a browser that drives the page ---------------------------------------
// Where things stand on this page, in its own millimetres, for tools/twin.py map (it
// asks through tools/twin_shot.mjs): `layout`, whether the lights' layout has come;
// `lights`, where each light the page draws shows, read off its drawing as it stands
// (case-lights.js, lightPlaces); `fans`, the middle of each of the twelve fans where
// the page stands it; `cases`, for each mapped PC that stands here (`own`, this PC in
// the main place; `second`, the other PC on the desk), the matrix, column by column,
// that takes its case's own millimetres to the page's; `screens`, where each screen the
// page shows a picture on stands (case-lights.js, screenPlaces): the monitor's picture
// (`monitor`), the deck's screen and its twelve keys (`deck-screen`, `deck-key-0` to
// `deck-key-11`) and the round screen on the other PC's cooler (`second-cooler`: only
// while the case that cooler is drawn in stands there, not when that PC's map names
// another case and the furnished one is put away). Only read: nothing on the page calls
// it, and calling it changes and draws nothing.
window.__case = Object.freeze({places: () => ({
  layout: lightingLayout !== null,
  lights: lightPlaces(T, {model, mouse, rams: rack?.sticks, stand, towers, pad, keyboard}, lightingLayout),
  fans: Object.fromEntries([...fanViews].map(([id, view]) => [id, placeOf(T, view.root)])),
  cases: Object.fromEntries([['own', ownPc], ['second', second]].filter(([, pc]) => pc).map(([name, pc]) => [name, frameOf(T, pc.root).toArray()])),
  screens: screenPlaces(T, {...(monitor ? {monitor: monitorScreenGrid(monitor)} : {}), ...(keyboard ? keyboardScreens(keyboard) : {}),
    ...(second?.cooler?.screen && stands(second.cooler.screen.mesh, second.root) ? {'second-cooler': coolerScreenGrid(second.cooler.screen)} : {})}),
})});
