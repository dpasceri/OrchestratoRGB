// Read-only animation of measured fan RPM. Air is drawn as a few thin
// streamlines along each fan's saved airflow axis: light dashes travel along
// them with the fan's measured speed, they twist the way its rotor turns and
// take a little of its light. They illustrate the saved direction; they are
// not airflow measurements and do not simulate pressure or temperature. The
// lines are fixed geometry; a frame moves them with a few uniforms per fan.
export const ROTATION_TIME_SCALE = 1 / 40;
export const STREAMLINES = 7;
const SAMPLES = 44;
const TAU = Math.PI * 2;
const AIR = [.42, .74, .9];

const VERTEX = `
attribute float side, along;
uniform float uInlet, uOutlet, uSign, uSpin, uWidth;
varying float vAlong, vEdge, vFacing, vLength; varying vec3 vWorld;
void main() {
  // Each line is stored from inlet to outlet over a unit length; place it.
  float axial = -uInlet + along * (uInlet + uOutlet), downstream = max(axial, 0.) / 150.;
  float r = length(position.xy) * (1. + downstream * .3), a = atan(position.y, position.x) + uSpin * downstream * .9;
  vec3 local = vec3(cos(a) * r, sin(a) * r, uSign * axial);
  vec3 tangent = normalize(vec3(-sin(a) * r * uSpin * .006, cos(a) * r * uSpin * .006, uSign));
  vec4 view = modelViewMatrix * vec4(local, 1.);
  vec3 dir = normalize((modelViewMatrix * vec4(tangent, 0.)).xyz);
  vec3 across = normalize(cross(dir, normalize(view.xyz)));
  view.xyz += across * side * max(uWidth, -view.z * .0016);
  gl_Position = projectionMatrix * view;
  vAlong = along; vEdge = side; vFacing = 1. - abs(dot(dir, normalize(view.xyz)));
  vWorld = (modelMatrix * vec4(local, 1.)).xyz; vLength = uInlet + uOutlet;
}`;
const FRAGMENT = `
uniform vec3 uColor; uniform float uAlpha, uTravel, uFloor, uPhase;
varying float vAlong, vEdge, vFacing, vLength; varying vec3 vWorld;
void main() {
  if (vWorld.y < uFloor) discard;
  // Air is drawn inside the case; a line fades out within 24 mm of leaving it.
  float outside = max(max(abs(vWorld.x) - 278., abs(vWorld.z) - 125.), vWorld.y - 542.);
  // Dashes about 30 mm long, 70 mm apart, moving downstream.
  float d = fract(vAlong * vLength / 70. - uTravel + uPhase);
  float dash = smoothstep(0., .18, d) * (1. - smoothstep(.3, .46, d));
  float ends = smoothstep(0., .14, vAlong) * (1. - smoothstep(.58, 1., vAlong));
  gl_FragColor = vec4(uColor, (.07 + .8 * dash) * ends * (1. - vEdge * vEdge) * vFacing * vFacing * (1. - smoothstep(0., 24., outside)) * uAlpha);
}`;

// Unit-length lines at spread radii and angles; the shader places and twists them.
function streamlines(T, size) {
  const position = [], side = [], along = [], index = [];
  for (let line = 0; line < STREAMLINES; line++) {
    const r = size * (.2 + .23 * (line + .5) / STREAMLINES), a = line * 2.39996;
    for (let i = 0; i < SAMPLES; i++) {
      for (const s of [-1, 1]) {position.push(Math.cos(a) * r, Math.sin(a) * r, 0); side.push(s); along.push(i / (SAMPLES - 1));}
      if (i) {const b = (line * SAMPLES + i) * 2; index.push(b - 2, b - 1, b, b - 1, b + 1, b);}
    }
  }
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.Float32BufferAttribute(position, 3));
  g.setAttribute('side', new T.Float32BufferAttribute(side, 1));
  g.setAttribute('along', new T.Float32BufferAttribute(along, 1));
  g.setIndex(index);
  return g;
}

export function createFanMotion(T, view, {flow = true} = {}) {
  const state = {view, rpm: null, expires: 0, temperature: null, temperatureExpires: 0, smoothed: 0, travel: 0, flow: null};
  if (!flow) return state;
  const uniforms = {uInlet: {value: 46}, uOutlet: {value: 150}, uSign: {value: 1}, uSpin: {value: 1}, uWidth: {value: 1.1},
    uColor: {value: new T.Color()}, uAlpha: {value: 0}, uTravel: {value: 0}, uFloor: {value: 8}, uPhase: {value: Math.random()}};
  const material = new T.ShaderMaterial({uniforms, vertexShader: VERTEX, fragmentShader: FRAGMENT, transparent: true, depthWrite: false,
    blending: T.AdditiveBlending, side: T.DoubleSide});
  const mesh = new T.Mesh(streamlines(T, view.mount.size), material);
  mesh.name = 'Airflow streamlines'; mesh.frustumCulled = false; mesh.visible = false; mesh.raycast = () => {}; mesh.renderOrder = 3;
  view.root.add(mesh);
  state.flow = {mesh, uniforms, alpha: 0, worldPosition: new T.Vector3(), worldQuaternion: new T.Quaternion(), normal: new T.Vector3()};
  return state;
}

export function setMotionTelemetry(state, sample, receivedAt) {
  const valid=sample?.status==='ok'&&Number.isFinite(sample.rpm)&&sample.rpm>=0&&sample.rpm<=20000
    &&Number.isFinite(sample.valid_for_ms)&&sample.valid_for_ms>0&&sample.valid_for_ms<=5000;
  state.rpm=valid?sample.rpm:null;
  state.expires=valid?receivedAt+sample.valid_for_ms:0;
  if(!valid||sample.rpm===0)state.smoothed=0;
  const temperature=sample?.temperature_c;
  const validTemperature=temperature?.status==='ok'&&Number.isFinite(temperature.value)&&temperature.value>=-40&&temperature.value<=150
    &&Number.isFinite(temperature.valid_for_ms)&&temperature.valid_for_ms>0&&temperature.valid_for_ms<=5000;
  state.temperature=validTemperature?temperature.value:null;
  state.temperatureExpires=validTemperature?receivedAt+temperature.valid_for_ms:0;
}

export function motionRPM(state, now) {
  return state.rpm!==null&&now<state.expires?state.rpm:null;
}

export function motionTemperature(state, now) {
  return state.temperature!==null&&now<state.temperatureExpires?state.temperature:null;
}

export function advanceFanMotion(T, state, delta, now, {running = true, trails = true, selected = false} = {}) {
  const rpm = motionRPM(state, now), dt = Number.isFinite(delta) ? Math.max(0, Math.min(delta, .1)) : 0, view = state.view, spin = view.spin ?? -1;
  if (rpm === null || rpm === 0) state.smoothed = 0;
  else if (running) state.smoothed += (rpm - state.smoothed) * (1 - Math.exp(-dt * 9));
  if (running && rpm > 0) {
    // RPM telemetry supplies magnitude only; the sense is the drawn rotor's.
    const turn = state.smoothed / 60 * TAU * ROTATION_TIME_SCALE * dt;
    view.rotor.rotation.z = (view.rotor.rotation.z + spin * turn) % TAU;
    state.travel = (state.travel + state.smoothed / 1000 * .55 * dt) % 1000;
  }
  if (view.light) view.light.uniforms.uRotor.value = view.rotor.rotation.z;
  const f = state.flow; if (!f) return;
  const sign = view.pose?.airflow, show = Boolean(trails && rpm > 0 && (sign === 1 || sign === -1));
  // Streamlines fade in and out instead of popping.
  f.alpha += ((show ? (selected ? .85 : .42) : 0) - f.alpha) * (1 - Math.exp(-dt * 5));
  f.mesh.visible = f.alpha > .004;
  if (!f.mesh.visible) return;
  const u = f.uniforms;
  // Clip the illustrative inlet and outlet against the floor, tilted fans too.
  view.root.getWorldPosition(f.worldPosition); view.root.getWorldQuaternion(f.worldQuaternion);
  f.normal.set(0, 0, sign || 1).applyQuaternion(f.worldQuaternion);
  let inlet = 46, outlet = 128;
  if (f.normal.y > .001) inlet = Math.min(inlet, Math.max(0, (f.worldPosition.y - 8) / f.normal.y));
  if (f.normal.y < -.001) outlet = Math.min(outlet, Math.max(0, (f.worldPosition.y - 8) / -f.normal.y));
  const average = view.average ?? [0, 0, 0], peak = Math.max(...average);
  const tint = peak > 1e-4 ? average.map(v => v / peak) : AIR;
  u.uColor.value.setRGB(...AIR.map((v, i) => (v * .45 + tint[i] * .55) * (selected ? 1.25 : .8)));
  u.uTravel.value = state.travel; u.uSign.value = sign || 1; u.uSpin.value = spin;
  u.uInlet.value = inlet; u.uOutlet.value = outlet; u.uAlpha.value = f.alpha;
}
