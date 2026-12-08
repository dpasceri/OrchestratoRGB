import * as THREE from 'three';
import { OrbitControls } from './three/OrbitControls.js';
import { TransformControls } from './three/TransformControls.js';
import { LAYOUT_KEY, LEGACY_KEY, validLayout, migrateLayout, normalizeAngle, ledPositions } from './fan-layout.js';
import { CASE_MOUNTS, layoutToCase } from './case-fans.js';

const $ = id => document.getElementById(id);
const viewport = $('viewport');
const selection = $('fan-select');
const views = new Map();
const scene = new THREE.Scene();
scene.background = new THREE.Color(0x000000);
const camera = new THREE.PerspectiveCamera(42, 1, 0.01, 20000);
camera.position.set(0, 0, 20);
const renderer = new THREE.WebGLRenderer({antialias: true, alpha: false});
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.domElement.tabIndex = 0;
renderer.domElement.setAttribute('aria-label', '3D fan map. Select a fan in the fan menu, then edit its position, orientation and airflow.');
viewport.prepend(renderer.domElement);
const canvas = renderer.domElement;
const orbit = new OrbitControls(camera, canvas);
orbit.enableDamping = true;
orbit.dampingFactor = 0.12;
orbit.minDistance = 1;
orbit.maxDistance = 15000;
const transform = new TransformControls(camera, canvas);
transform.setSize(0.75);
transform.setMode('translate');
transform.setSpace('world');
transform.minX = transform.minY = transform.minZ = -1000;
transform.maxX = transform.maxY = transform.maxZ = 1000;
scene.add(transform.getHelper());
const raycaster = new THREE.Raycaster();
const mouse = new THREE.Vector2();
const ledGeometry = new THREE.CircleGeometry(0.037, 12);
const rimGeometry = new THREE.RingGeometry(0.039, 0.047, 12);
const rimMaterial = new THREE.MeshBasicMaterial({color: 0x393939, side: THREE.DoubleSide});
const discGeometry = new THREE.CircleGeometry(1.075, 64);
const textMaterials = new Map();
const pendingKey = LAYOUT_KEY + '-pending';
let selected = null;
let metadata = [];
let mode = 'translate';
let directDrag = null;
let hover = null;
let saveTimer = 0;
let saving = false;
let saveAgain = false;
let initialLoad = true;
let dirty = false;
let lastObservation = 0;

function textSprite(text, width, color = '#c0c0c0') {
  const key = `${text}:${color}`;
  if (!textMaterials.has(key)) {
    const c = document.createElement('canvas');
    c.width = text.length <= 2 ? 64 : 256; c.height = 64;
    const context = c.getContext('2d');
    context.font = '500 32px monospace';
    context.fillStyle = color;
    context.textAlign = 'center'; context.textBaseline = 'middle';
    context.fillText(text, c.width / 2, 32);
    const texture = new THREE.CanvasTexture(c);
    texture.colorSpace = THREE.SRGBColorSpace;
    textMaterials.set(key, new THREE.SpriteMaterial({map: texture, transparent: true, depthTest: false}));
  }
  const sprite = new THREE.Sprite(textMaterials.get(key));
  const texture = textMaterials.get(key).map;
  sprite.scale.set(width, width * texture.image.height / texture.image.width, 1);
  return sprite;
}

function makeFan(fan, pose) {
  const group = new THREE.Group();
  group.userData.fanId = fan.id;
  group.position.fromArray(pose.position);
  group.rotation.set(...pose.rotation.map(THREE.MathUtils.degToRad), 'XYZ');
  group.scale.setScalar((CASE_MOUNTS[fan.id]?.size || 140) / 140);
  const discMaterial = new THREE.MeshBasicMaterial({color: 0x282828, transparent: true, opacity: 0.18, side: THREE.DoubleSide, depthWrite: false});
  const disc = new THREE.Mesh(discGeometry, discMaterial);
  group.add(disc);
  const edgePoints = Array.from({length: 80}, (_, i) => new THREE.Vector3(Math.sin(i * Math.PI / 40) * 1.075, Math.cos(i * Math.PI / 40) * 1.075, 0));
  const edge = new THREE.LineLoop(new THREE.BufferGeometry().setFromPoints(edgePoints), new THREE.LineBasicMaterial({color: 0x444444}));
  group.add(edge);
  const numbers = new THREE.Group();
  numbers.visible = false;
  const pixels = ledPositions(fan.model, fan.id).map(point => {
    const rim = new THREE.Mesh(rimGeometry, rimMaterial);
    rim.position.set(point.x, point.y, 0.008);
    group.add(rim);
    const mesh = new THREE.Mesh(ledGeometry, new THREE.MeshBasicMaterial({color: 0x000000, side: THREE.DoubleSide}));
    mesh.position.set(point.x, point.y, 0.012);
    mesh.userData.ledIndex = point.index;
    group.add(mesh);
    const label = textSprite(String(point.index), 0.23);
    label.position.set(point.x * (point.radius - 0.13) / point.radius, point.y * (point.radius - 0.13) / point.radius, 0.025);
    numbers.add(label);
    return mesh;
  });
  group.add(numbers);
  const faceTexture = textSprite('F', 0.23, '#ffffff').material.map;
  const face = new THREE.Mesh(new THREE.PlaneGeometry(0.23, 0.23), new THREE.MeshBasicMaterial({map: faceTexture, transparent: true, side: THREE.FrontSide, depthWrite: false}));
  face.position.set(0.12, -0.10, 0.04);
  group.add(face);
  const backTexture = textSprite('B', 0.23, '#aaaaaa').material.map;
  const back = new THREE.Mesh(new THREE.PlaneGeometry(0.23, 0.23), new THREE.MeshBasicMaterial({map: backTexture, transparent: true, side: THREE.FrontSide, depthWrite: false}));
  back.position.set(-0.12, -0.10, -0.04);
  back.rotation.y = Math.PI;
  group.add(back);
  const arrow = new THREE.ArrowHelper(new THREE.Vector3(0, 0, 1), new THREE.Vector3(0, 0, -0.55), 1.65, 0xdedede, 0.23, 0.13);
  group.add(arrow);
  const label = textSprite(`FAN ${String(fan.channel).padStart(2, '0')}`, 1.65);
  scene.add(label, group);
  const view = {fan, group, disc, pixels, numbers, edge, discMaterial, face, arrow, label, airflow: pose.airflow};
  views.set(fan.id, view);
  updateArrow(view);
  const option = document.createElement('option');
  option.value = fan.id; option.textContent = `Fan ${fan.channel} · ${fan.model}`;
  selection.append(option);
  return view;
}

function updateArrow(view) {
  view.arrow.visible = view.airflow !== 0;
  const sign = view.airflow || 1;
  view.arrow.position.set(0, 0, -0.55 * sign);
  view.arrow.setDirection(new THREE.Vector3(0, 0, sign));
}
function updateDirection() {
  if (!selected) return;
  if (!selected.airflow) { $('direction').textContent = 'Airflow direction unconfirmed.'; return; }
  const d = new THREE.Vector3(0, 0, selected.airflow).applyQuaternion(selected.group.quaternion).normalize();
  const words = [];
  if (Math.abs(d.x) > 0.15) words.push(d.x > 0 ? 'right (+X)' : 'left (−X)');
  if (Math.abs(d.y) > 0.15) words.push(d.y > 0 ? 'up (+Y)' : 'down (−Y)');
  if (Math.abs(d.z) > 0.15) words.push(d.z > 0 ? 'forward (+Z)' : 'back (−Z)');
  $('direction').textContent = `Air flows ${words.join(' / ')}.`;
}
function syncFields(force = false) {
  if (!selected) return;
  const coordinates = selected.group.position.toArray();
  const angles = [selected.group.rotation.x, selected.group.rotation.y, selected.group.rotation.z].map(n => normalizeAngle(THREE.MathUtils.radToDeg(n)));
  ['px', 'py', 'pz', 'rx', 'ry', 'rz'].forEach((id, i) => {
    if (force || document.activeElement !== $(id)) $(id).value = Number((i < 3 ? coordinates[i] : angles[i - 3]).toFixed(2));
  });
  $('airflow').value = String(selected.airflow);
  const depth = $('depth-slider');
  // Keep slider bounds steady during a gesture, but include typed/saved values.
  if (force || coordinates[2] < Number(depth.min) || coordinates[2] > Number(depth.max)) {
    depth.min = Math.max(-1000, Math.min(-5, Math.floor(coordinates[2] - 1)));
    depth.max = Math.min(1000, Math.max(5, Math.ceil(coordinates[2] + 1)));
  }
  if (document.activeElement !== depth || force) depth.value = coordinates[2];
  updateFanInfo();
  updateDirection();
}
function selectFan(id) {
  const view = views.get(id);
  if (!view) return;
  if (selected) {
    selected.edge.material.color.setHex(0x444444);
    selected.discMaterial.opacity = 0.18;
    selected.numbers.visible = false;
  }
  selected = view;
  selected.edge.material.color.setHex(0xc5c5c5);
  selected.discMaterial.opacity = 0.35;
  selected.numbers.visible = true;
  selection.value = id;
  transform.attach(view.group);
  syncFields(true);
}
function snapshot() {
  return {version: 2, fans: Object.fromEntries([...views].map(([id, view]) => [id, {
    position: view.group.position.toArray().map(n => Number(n.toFixed(5))),
    rotation: [view.group.rotation.x, view.group.rotation.y, view.group.rotation.z].map(n => Number(normalizeAngle(THREE.MathUtils.radToDeg(n)).toFixed(5))),
    airflow: view.airflow,
  }]))};
}
function changed() {
  if (initialLoad) return;
  dirty = true;
  try {
    localStorage.setItem(LAYOUT_KEY, JSON.stringify(snapshot()));
    localStorage.setItem(pendingKey, 'true');
  } catch (_) { /* The local service remains the primary save. */ }
  $('saved').textContent = 'Saving layout…';
  clearTimeout(saveTimer);
  saveTimer = setTimeout(saveLayout, 250);
}
async function saveLayout() {
  clearTimeout(saveTimer);
  if (!dirty) return;
  if (saving) { saveAgain = true; return; }
  saving = true;
  const body = JSON.stringify(snapshot());
  try {
    const response = await fetch('/api/layout', {method: 'PUT', headers: {'Content-Type': 'application/json'}, body, signal: AbortSignal.timeout(4000)});
    if (!response.ok) throw new Error('Save failed');
    if (body === JSON.stringify(snapshot())) {
      dirty = false;
      try { localStorage.removeItem(pendingKey); } catch (_) { /* Optional local cache. */ }
      $('saved').textContent = 'Layout saved on this PC';
    }
  } catch (_) {
    $('saved').textContent = 'PC save unavailable · retrying';
    saveTimer = setTimeout(saveLayout, 3000);
  } finally {
    saving = false;
    if (saveAgain) { saveAgain = false; saveLayout(); }
  }
}
function readStorage(key) {
  try { return JSON.parse(localStorage.getItem(key)); } catch (_) { return null; }
}
function updateFanInfo() {
  if (!selected) return;
  const mm = layoutToCase(selected.group.position.toArray()).map(n => Math.round(n));
  $('fan-info').textContent = `${selected.fan.led_count} LEDs · ${selected.fan.status === 'ok' ? 'live' : 'unavailable'} · case XYZ ${mm.join(', ')} mm`;
}
async function refreshLayout() {
  // Another view/placement action may update the shared map. An idle editor
  // must not replay its old arrangement when a tab is hidden or reopened.
  try {
    if (!initialLoad && !dirty && !saving && !directDrag && !transform.dragging && !['INPUT', 'SELECT'].includes(document.activeElement?.tagName)) {
      const response = await fetch('/api/layout', {cache: 'no-store', signal: AbortSignal.timeout(3000)});
      if (!response.ok) throw new Error('Layout read failed');
      const layout = await response.json();
      if (!dirty && !saving && !directDrag && !transform.dragging && validLayout(layout, metadata.map(fan => fan.id)) && JSON.stringify(layout) !== JSON.stringify(snapshot())) {
        views.forEach((view, id) => { const pose = layout.fans[id]; view.group.position.fromArray(pose.position); view.group.rotation.set(...pose.rotation.map(THREE.MathUtils.degToRad), 'XYZ'); view.airflow = pose.airflow; updateArrow(view); });
        syncFields(true);
        try { localStorage.setItem(LAYOUT_KEY, JSON.stringify(layout)); } catch (_) { /* Optional cache. */ }
      }
    }
  } catch (_) { /* Keep the last arrangement and retry without writing it. */ }
  setTimeout(refreshLayout, 1000);
}
function bounds() {
  const box = new THREE.Box3();
  views.forEach(view => {
    box.expandByPoint(view.group.position.clone().addScalar(1.9));
    box.expandByPoint(view.group.position.clone().addScalar(-1.9));
  });
  return box.isEmpty() ? new THREE.Box3(new THREE.Vector3(-5, -5, -1), new THREE.Vector3(5, 5, 1)) : box;
}
function fit(direction = null) {
  const sphere = bounds().getBoundingSphere(new THREE.Sphere());
  const vector = direction || camera.position.clone().sub(orbit.target).normalize();
  const distance = sphere.radius / Math.sin(THREE.MathUtils.degToRad(camera.fov / 2)) / Math.min(1, camera.aspect);
  orbit.target.copy(sphere.center);
  camera.position.copy(sphere.center).addScaledVector(vector.clone().normalize(), distance);
  orbit.update();
}
function setView(name) {
  const directions = {front: [0, 0, 1], side: [1, 0, 0], top: [0, 1, 0.0001], '3d': [1, 0.7, 1.5]};
  fit(new THREE.Vector3(...directions[name]));
}
function pointerRay(event) {
  const rect = canvas.getBoundingClientRect();
  mouse.set((event.clientX - rect.left) / rect.width * 2 - 1, -(event.clientY - rect.top) / rect.height * 2 + 1);
  raycaster.setFromCamera(mouse, camera);
}
function pickFan(event) {
  pointerRay(event);
  const hit = raycaster.intersectObjects([...views.values()].flatMap(view => [view.disc, ...view.pixels]), false)[0];
  return hit ? {view: views.get(hit.object.parent.userData.fanId), hit} : null;
}
canvas.addEventListener('pointerdown', event => {
  if (event.button !== 0 || transform.dragging || (transform.axis && selected)) return;
  const picked = pickFan(event);
  if (!picked) return;
  selectFan(picked.view.fan.id);
  event.stopImmediatePropagation(); event.preventDefault();
  canvas.focus({preventScroll: true});
  if (mode === 'rotate') return;
  orbit.enabled = false; transform.enabled = false;
  const plane = new THREE.Plane().setFromNormalAndCoplanarPoint(camera.getWorldDirection(new THREE.Vector3()), selected.group.position);
  const point = raycaster.ray.intersectPlane(plane, new THREE.Vector3());
  if (!point) { orbit.enabled = transform.enabled = true; return; }
  const origin = selected.group.position.clone();
  const screenOrigin = origin.clone().project(camera);
  const screenZ = origin.clone().add(new THREE.Vector3(0, 0, 1)).project(camera);
  const rect = canvas.getBoundingClientRect();
  const depthAxis = new THREE.Vector2((screenZ.x - screenOrigin.x) * rect.width / 2, -(screenZ.y - screenOrigin.y) * rect.height / 2);
  if (depthAxis.lengthSq() < 64) {
    // In a straight-on view, dragging upward brings the fan forward.
    const pixelsPerUnit = rect.height / (2 * origin.distanceTo(camera.position) * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)));
    depthAxis.set(0, -Math.max(1, pixelsPerUnit));
  }
  directDrag = {id: event.pointerId, view: selected, plane, point, origin, depthAxis, depthOnly: mode === 'depth', startX: event.clientX, startY: event.clientY, moved: false};
  canvas.setPointerCapture(event.pointerId);
}, true);
canvas.addEventListener('pointermove', event => {
  if (!directDrag || event.pointerId !== directDrag.id) {
    if (!transform.dragging && !directDrag) {
      pointerRay(event);
      const hit = raycaster.intersectObjects([...views.values()].flatMap(view => view.pixels), false)[0];
      hover = hit ? {view: views.get(hit.object.parent.userData.fanId), index: hit.object.userData.ledIndex} : null;
      describePixel();
    }
    return;
  }
  event.stopImmediatePropagation();
  if (!directDrag.moved && Math.hypot(event.clientX - directDrag.startX, event.clientY - directDrag.startY) < 3) return;
  if (directDrag.depthOnly) {
    const delta = new THREE.Vector2(event.clientX - directDrag.startX, event.clientY - directDrag.startY);
    const z = directDrag.origin.z + delta.dot(directDrag.depthAxis) / directDrag.depthAxis.lengthSq();
    directDrag.view.group.position.copy(directDrag.origin);
    directDrag.view.group.position.z = THREE.MathUtils.clamp(z, -1000, 1000);
    directDrag.moved = true;
    syncFields(); changed();
    return;
  }
  pointerRay(event);
  const point = raycaster.ray.intersectPlane(directDrag.plane, new THREE.Vector3());
  if (point) {
    directDrag.view.group.position.copy(directDrag.origin).add(point.sub(directDrag.point)).clampScalar(-1000, 1000);
    directDrag.moved = true;
    syncFields(); changed();
  }
}, true);
function finishDrag(event, cancel = false) {
  if (!directDrag || (event.pointerId !== undefined && event.pointerId !== directDrag.id)) return;
  const active = directDrag;
  directDrag = null;
  if (cancel) active.view.group.position.copy(active.origin);
  if (canvas.hasPointerCapture(active.id)) canvas.releasePointerCapture(active.id);
  orbit.enabled = transform.enabled = true;
  syncFields();
  if (active.moved) changed();
}
canvas.addEventListener('pointerup', event => finishDrag(event), true);
canvas.addEventListener('pointercancel', event => finishDrag(event, true), true);
canvas.addEventListener('lostpointercapture', event => finishDrag(event, true));
transform.addEventListener('dragging-changed', event => { orbit.enabled = !event.value; });
transform.addEventListener('objectChange', () => { syncFields(); changed(); });
transform.addEventListener('mouseUp', () => changed());
function setMode(value) {
  mode = value;
  transform.axis = null;
  transform.setMode(value === 'depth' ? 'translate' : value);
  transform.setSpace(value === 'rotate' ? 'local' : 'world');
  transform.showX = transform.showY = value !== 'depth';
  transform.showZ = true;
  $('move').setAttribute('aria-pressed', String(value === 'translate'));
  $('depth').setAttribute('aria-pressed', String(value === 'depth'));
  $('rotate').setAttribute('aria-pressed', String(value === 'rotate'));
  if (value === 'depth' && Math.abs(camera.getWorldDirection(new THREE.Vector3()).z) > 0.94) setView('3d');
  $('interaction-help').textContent = value === 'depth'
    ? 'Drag a fan along depth only · Back/Forward or Page Up/Down also change Z'
    : 'Drag fan to move · Depth locks movement to Z · Drag background to orbit · Scroll to zoom';
}
$('move').addEventListener('click', () => setMode('translate'));
$('depth').addEventListener('click', () => setMode('depth'));
$('rotate').addEventListener('click', () => setMode('rotate'));
selection.addEventListener('change', () => selectFan(selection.value));
document.querySelectorAll('[data-view]').forEach(button => button.addEventListener('click', () => setView(button.dataset.view)));
$('fit').addEventListener('click', () => fit());
document.querySelectorAll('[data-mount]').forEach(button => button.addEventListener('click', () => {
  if (!selected) return;
  const rotation = {face: [0, 0, 0], side: [0, Math.PI / 2, 0], floor: [-Math.PI / 2, 0, 0]}[button.dataset.mount];
  selected.group.rotation.set(...rotation, 'XYZ');
  syncFields(true); changed();
}));
['px', 'py', 'pz', 'rx', 'ry', 'rz'].forEach((id, index) => {
  $(id).addEventListener('change', () => {
    if (!selected) return;
    const input = $(id), value = input.valueAsNumber;
    if (!Number.isFinite(value) || value < Number(input.min) || value > Number(input.max)) { syncFields(true); return; }
    const axis = ['x', 'y', 'z'][index % 3];
    if (index < 3) selected.group.position[axis] = value;
    else selected.group.rotation[axis] = THREE.MathUtils.degToRad(value);
    syncFields(); changed();
  });
});
$('airflow').addEventListener('change', () => {
  if (!selected) return;
  selected.airflow = Number($('airflow').value);
  updateArrow(selected); updateDirection(); changed();
});
function setDepth(value) {
  if (!selected || !Number.isFinite(value)) return;
  selected.group.position.z = THREE.MathUtils.clamp(value, -1000, 1000);
  syncFields(); changed();
}
$('depth-slider').addEventListener('input', () => setDepth($('depth-slider').valueAsNumber));
$('depth-back').addEventListener('click', () => { if (selected) setDepth(selected.group.position.z - 0.25); });
$('depth-forward').addEventListener('click', () => { if (selected) setDepth(selected.group.position.z + 0.25); });
canvas.addEventListener('keydown', event => {
  if (event.key === 'Escape') {
    if (directDrag) finishDrag({}, true);
    else if (transform.dragging) transform.reset();
    return;
  }
  if (!selected || directDrag || transform.dragging) return;
  const directions = {ArrowLeft: [-1, 0, 0], ArrowRight: [1, 0, 0], ArrowUp: [0, 1, 0], ArrowDown: [0, -1, 0], PageUp: [0, 0, 1], PageDown: [0, 0, -1]};
  if (!directions[event.key]) return;
  event.preventDefault();
  selected.group.position.addScaledVector(new THREE.Vector3(...directions[event.key]), event.shiftKey ? 0.5 : 0.1).clampScalar(-1000, 1000);
  syncFields(); changed();
});
function describePixel() {
  if (!hover) return;
  const rgb = hover.view.fan.colors?.[hover.index];
  $('pixel-detail').textContent = `Fan ${hover.view.fan.channel} · LED ${hover.index} · ${rgb ? `RGB ${rgb.join(', ')}` : 'unavailable'}`;
}
function paint(data) {
  let available = 0;
  data.fans.forEach(fan => {
    const view = views.get(fan.id);
    if (!view) return;
    view.fan = fan;
    if (fan.status === 'ok' && Array.isArray(fan.colors)) available++;
    view.pixels.forEach((pixel, index) => {
      const rgb = fan.status === 'ok' ? fan.colors?.[index] : null;
      if (rgb) pixel.material.color.setRGB(rgb[0] / 255, rgb[1] / 255, rgb[2] / 255, THREE.SRGBColorSpace);
      else pixel.material.color.setHex(0x000000);
    });
  });
  $('connection').textContent = `${available === metadata.length ? 'Live' : `${available}/${metadata.length} live`} · ${metadata.length} fans · ${metadata.reduce((n, fan) => n + fan.led_count, 0)} LEDs`;
  updateFanInfo();
  describePixel();
}
function unavailable() {
  paint({fans: metadata.map(fan => ({...fan, status: 'unavailable', colors: null}))});
  $('connection').textContent = 'Engine unavailable · reconnecting';
}
async function poll() {
  const start = performance.now();
  try {
    const response = await fetch('/api/fans', {cache: 'no-store', signal: AbortSignal.timeout(2500)});
    const data = await response.json();
    if (!response.ok) throw new Error('Unavailable');
    paint(data); lastObservation = performance.now();
  } catch (_) { unavailable(); }
  setTimeout(poll, Math.max(20, 250 - (performance.now() - start)));
}
function resize() {
  const width = Math.max(1, viewport.clientWidth), height = Math.max(1, viewport.clientHeight);
  renderer.setSize(width, height, false);
  camera.aspect = width / height; camera.updateProjectionMatrix();
}
new ResizeObserver(resize).observe(viewport);
resize();
const labelOffset = new THREE.Vector3(0, 1.3, 0);
renderer.setAnimationLoop(() => {
  if (document.hidden) return;
  orbit.update();
  views.forEach(view => view.label.position.copy(view.group.position).add(labelOffset));
  renderer.render(scene, camera);
});
document.addEventListener('visibilitychange', () => {
  if (!document.hidden && performance.now() - lastObservation > 5000) unavailable();
  if (document.hidden && !initialLoad && dirty) saveLayout();
});
canvas.addEventListener('webglcontextlost', event => {
  event.preventDefault();
  $('scene-error').textContent = '3D graphics paused. Reload this page to reconnect; your saved layout is preserved.';
});
const [fanResponse, layoutResponse] = await Promise.all([
  fetch('/api/fans', {cache: 'no-store', signal: AbortSignal.timeout(4000)}).then(response => response.json()),
  fetch('/api/layout', {cache: 'no-store', signal: AbortSignal.timeout(4000)}).then(response => {
    if (!response.ok) throw new Error('Saved layout unavailable');
    return response.json();
  }),
]);
metadata = fanResponse.fans;
if (!Array.isArray(metadata) || !metadata.length) throw new Error('Fan inventory unavailable. Reload to retry.');
const ids = metadata.map(fan => fan.id);
const browserLayout = readStorage(LAYOUT_KEY);
const browserValid = validLayout(browserLayout, ids);
const layout = browserValid && readStorage(pendingKey) === true ? browserLayout
  : validLayout(layoutResponse, ids) ? layoutResponse
  : browserValid ? browserLayout : migrateLayout(metadata, readStorage(LEGACY_KEY));
metadata.forEach(fan => makeFan(fan, layout.fans[fan.id]));
selection.disabled = false;
['pose-fields', 'rotation-fields', 'airflow-fields'].forEach(id => { $(id).disabled = false; });
const requestedFan = new URLSearchParams(location.search).get('fan');
selectFan(views.has(requestedFan) ? requestedFan : metadata[0].id);
paint(fanResponse);
setView('3d');
initialLoad = false;
if (!validLayout(layoutResponse, ids) || (browserValid && readStorage(pendingKey) === true)) changed();
else $('saved').textContent = 'Layout saved on this PC';
poll();
refreshLayout();
