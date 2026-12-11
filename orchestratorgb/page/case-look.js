// How the case view shades and draws: the same picture as plain three.js with
// less work a frame, and a closer look where it costs nothing extra.
//   lights    - a point light ends at its reach and no light reaches a surface
//               facing away from it, so the shading skips both instead of
//               adding zero (`patchLights`).
//   two sides - see-through two-sided parts (the glass, the dust filters) are
//               drawn as two material groups, back faces then front, as
//               three.js draws them, without rebuilding their shader state
//               twice a frame (`splitTwoSided`).
//   mesh      - the Y lattices keep their share of steel when a hole is smaller
//               than a pixel, so a fine mesh reads as an even screen instead of
//               a stippled moire, and shimmers less as the view turns.
//   shadow    - the key light's shadow map is drawn once and again only when a
//               part that casts a shadow moves (a fan, a cable, a stick); the
//               turning rotors cast none.
//   occlusion - a volume baked from the parts' own triangles darkens corners,
//               the gaps between cards and slots and the space under the
//               shroud, so parts sit in the case instead of floating. It dims
//               only the studio's light (environment, sky and the unshadowed
//               lamps), never the fans' spill.
//   spill     - the fans' spill keeps its inset, reach, falloff and smoothing,
//               and stops at solid parts: a second small volume holds, for each
//               spill light, how much of it reaches every place in and round
//               the case past the cards, the panels and the PSU (a lattice
//               passes half), so the light stays where the fans can throw it.
//   floor     - the floor has a satin sheen: the scene is drawn once more from
//               under it, a third the size and every other frame, and the
//               floor shows it faintly from above and clearly at a low angle,
//               sharp where a part meets the floor, softer and fainter the
//               higher the reflected part stands, gone a hand's width up.
// Pure rendering helpers: no hardware, storage, network or DOM access.

// Chains a shader edit after a material's own, with a cache key of its own.
function patch(material, name, edit) {
  const before = material.onBeforeCompile, key = material.customProgramCacheKey() + '|' + name;
  material.onBeforeCompile = (shader, renderer) => {before.call(material, shader, renderer); edit(shader);};
  material.customProgramCacheKey = () => key;
  material.needsUpdate = true;
}
function replaceOnce(text, pattern, replacement) {
  const next = text.replace(pattern, replacement);
  if (next === text) throw new Error('three.js light chunk changed');
  return next;
}

// ---- lights --------------------------------------------------------------------
// Past its reach three.js weighs a point light by exactly zero, and a light
// meeting a surface at 90° or more by max(0, N·L) = 0, so skipping the light's
// BRDF there (and the key light's shadow lookup) gives the same picture. Lit
// (standard and physical) materials without clearcoat only. The same chunk
// carries the occlusion volume's hooks, inert unless a material reads it.
export function patchLights(T) {
  const C = T.ShaderChunk;
  if (C.lights_fragment_begin.includes('LIGHT_FACES')) return;
  let chunk = C.lights_fragment_begin;
  chunk = replaceOnce(chunk, /(getPointLightInfo\( pointLight, geometryPosition, directLight \);[\s\S]*?)(RE_Direct\( directLight)/,
    '$1if ( directLight.visible && LIGHT_FACES ) $2');
  // A spill light reaches a place by its share in the spill volume; a point
  // light that is not a spill light (a RAM stick's glow) is left as it is.
  chunk = replaceOnce(chunk, /(\tPointLight pointLight;\n)/, `$1\t#if defined( USE_SPILL_VIS ) && NUM_POINT_LIGHTS <= SPILL_SLOTS
	vec3 spillUV = ( vVolumeP + inverseTransformDirection( normal, viewMatrix ) * uSpillOffset - uSpillMin ) / uSpillSize;
	vec4 spillA = texture( uSpillVis0, spillUV ), spillB = texture( uSpillVis1, spillUV );
	#endif
`);
  chunk = replaceOnce(chunk, /(getPointLightInfo\( pointLight, geometryPosition, directLight \);\n)/, `$1\t\t#if defined( USE_SPILL_VIS ) && NUM_POINT_LIGHTS <= SPILL_SLOTS
		directLight.color *= spillShare( uSpillChannel[ i ], spillA, spillB );
		#endif
`);
  chunk = replaceOnce(chunk, /(getDirectionalLightInfo\( directionalLight, directLight \);)([\s\S]*?RE_Direct\( directLight[^;]*;)/,
    '$1\n\t\tif ( LIGHT_FACES ) {$2\n\t\t}');
  // The occlusion dims the directional lamps that cast no shadow (the key
  // light's own shadow already darkens what it cannot reach).
  chunk = replaceOnce(chunk, /(directLight\.color \*= \( directLight\.visible && receiveShadow \) \? getShadow\( directionalShadowMap\[ i \][^\n]*\n\t\t#endif)/, `$1
		#if defined( USE_VOLUME_AO ) && ( !defined( USE_SHADOWMAP ) || UNROLLED_LOOP_INDEX >= NUM_DIR_LIGHT_SHADOWS )
		directLight.color *= volumeAO;
		#endif`);
  C.lights_fragment_begin = `#if defined( STANDARD ) && ! defined( USE_CLEARCOAT )
#define LIGHT_FACES ( dot( geometryNormal, directLight.direction ) > 0.0 )
#else
#define LIGHT_FACES true
#endif
#ifdef USE_VOLUME_AO
	vec3 volumeP = vVolumeP + inverseTransformDirection( normal, viewMatrix ) * 4.;
	vec3 volumeUV = ( volumeP - uVolumeMin ) / uVolumeSize;
	float volumeAO = all( greaterThanEqual( volumeUV, vec3( 0. ) ) ) && all( lessThanEqual( volumeUV, vec3( 1. ) ) ) ? texture( uVolumeAO, volumeUV ).r : 1.;
#endif
` + chunk;
  // And the studio's light: the sky, the environment and its reflections.
  C.aomap_fragment += `
#ifdef USE_VOLUME_AO
	reflectedLight.indirectDiffuse *= volumeAO;
	#if defined( USE_ENVMAP ) && defined( STANDARD )
	reflectedLight.indirectSpecular *= computeSpecularOcclusion( saturate( dot( geometryNormal, geometryViewDir ) ), volumeAO, material.roughness );
	#endif
#endif`;
}

// ---- two sides -----------------------------------------------------------------
// Three.js draws a see-through two-sided surface in two passes, back faces
// then front faces, flipping the material's side and rebuilding its shader
// state for each, every frame. Two groups over the same triangles, a
// back-face and a front-face copy of the material, draw the same two passes
// in the same order without the rebuild; the copy keeps the material's shader
// edits. (A shader material, the airflow's, is drawn in one pass already.)
export function splitTwoSided(T, root, except = () => false) {
  const pairs = new Map();
  root.traverse(object => {
    const m = object.material;
    if (!object.isMesh || Array.isArray(m) || !m.transparent || m.side !== T.DoubleSide || m.forceSinglePass || except(object)) return;
    if (!pairs.has(m)) {
      const front = m.clone();
      front.onBeforeCompile = m.onBeforeCompile;
      if (Object.hasOwn(m, 'customProgramCacheKey')) front.customProgramCacheKey = m.customProgramCacheKey;
      if (m.defines) front.defines = {...m.defines};
      front.side = T.FrontSide;
      pairs.set(m, [m, front]);
    }
    object.geometry.clearGroups(); object.geometry.addGroup(0, Infinity, 0); object.geometry.addGroup(0, Infinity, 1);
    object.material = pairs.get(m);
  });
  for (const m of pairs.keys()) m.side = T.BackSide;
  return pairs.size;
}

// ---- mesh ----------------------------------------------------------------------
// Alpha to coverage, sharpened to a one-pixel edge while a hole spans several
// pixels (as three.js does), easing to the filtered average once a texel is
// smaller than a pixel, so the share of steel is kept instead of aliasing.
// Only with a multisampled target: without one, coverage cannot blend.
const COVERAGE = `
#ifdef USE_ALPHATEST
	#if defined( ALPHA_TO_COVERAGE ) && defined( USE_ALPHAMAP )
	{
		float a = diffuseColor.a;
		float sharp = saturate( ( a - alphaTest ) / max( fwidth( a ), 1e-4 ) + .5 );
		vec2 texel = vAlphaMapUv * vec2( textureSize( alphaMap, 0 ) );
		float footprint = max( length( dFdx( texel ) ), length( dFdy( texel ) ) );
		diffuseColor.a = mix( sharp, a, smoothstep( .7, 1.8, footprint ) );
		if ( diffuseColor.a <= .02 ) discard;
	}
	#elif defined( ALPHA_TO_COVERAGE )
	diffuseColor.a = smoothstep( alphaTest, alphaTest + fwidth( diffuseColor.a ), diffuseColor.a );
	if ( diffuseColor.a == 0.0 ) discard;
	#else
	if ( diffuseColor.a < alphaTest ) discard;
	#endif
#endif`;
export function meshCoverage(T, root) {
  const seen = new Set();
  root.traverse(object => {
    const material = object.material;
    if (!object.isMesh || !material?.alphaToCoverage || !material.alphaMap || seen.has(material)) return;
    seen.add(material);
    patch(material, 'mesh', shader => {shader.fragmentShader = shader.fragmentShader.replace('#include <alphatest_fragment>', COVERAGE);});
  });
  return seen.size;
}

// ---- shadow --------------------------------------------------------------------
// The shadow map is drawn on the next frame after the returned function is
// called, never otherwise. Rotors turn, so they cast no shadow.
export function staticShadows(renderer, rotors) {
  for (const rotor of rotors) rotor?.traverse(o => {if (o.isMesh) o.castShadow = false;});
  renderer.shadowMap.autoUpdate = false;
  const redraw = () => {renderer.shadowMap.needsUpdate = true;};
  redraw();
  return redraw;
}

// ---- occlusion -----------------------------------------------------------------
// Every solid part's triangles are sampled into a grid of occupancy (a lattice
// counts as half steel), blurred into the local share of solid round each
// cell, and turned into occlusion above the share a flat wall has on its own.
export const AO_BOX = Object.freeze({min: Object.freeze([-281, 0, -125]), max: Object.freeze([281, 542, 125]), cells: Object.freeze([64, 64, 32])});
const SKIP = /fan rotor|fan blades|fan hub|airflow|marking/i;
function solidWeight(object) {
  const m = object.material;
  if (!object.isMesh || Array.isArray(m) || !m?.isMeshStandardMaterial) return 0;
  for (let o = object; o; o = o.parent) if (!o.visible || SKIP.test(o.name ?? '')) return 0;
  if (m.alphaTest > 0 && m.alphaMap) return .5;
  if (m.transparent) return 0;
  return 1;
}
function voxelize(roots, box) {
  const [nx, ny, nz] = box.cells, size = box.max.map((v, i) => v - box.min[i]), cell = size.map((s, i) => s / box.cells[i]);
  const occupied = new Float32Array(nx * ny * nz), step = Math.min(...cell) * .75, step2 = step * step;
  const [x0, y0, z0] = box.min, [sx, sy, sz] = cell.map(v => 1 / v);
  const mark = (x, y, z, w) => {
    const i = Math.floor((x - x0) * sx), j = Math.floor((y - y0) * sy), k = Math.floor((z - z0) * sz);
    if (i < 0 || j < 0 || k < 0 || i >= nx || j >= ny || k >= nz) return;
    const at = (k * ny + j) * nx + i; if (occupied[at] < w) occupied[at] = w;
  };
  let triangles = 0, world = new Float32Array(0);
  for (const root of roots) {
    root.updateWorldMatrix(true, true);
    root.traverse(object => {
      const w = solidWeight(object); if (!w) return;
      const g = object.geometry, source = g.attributes.position, index = g.index?.array, e = object.matrixWorld.elements;
      // The vertices in world space, once.
      const vertices = source.count, flat = source.isInterleavedBufferAttribute ? null : source.array;
      if (world.length < vertices * 3) world = new Float32Array(vertices * 3);
      for (let v = 0; v < vertices; v++) {
        const x = flat ? flat[v * 3] : source.getX(v), y = flat ? flat[v * 3 + 1] : source.getY(v), z = flat ? flat[v * 3 + 2] : source.getZ(v);
        world[v * 3] = e[0] * x + e[4] * y + e[8] * z + e[12];
        world[v * 3 + 1] = e[1] * x + e[5] * y + e[9] * z + e[13];
        world[v * 3 + 2] = e[2] * x + e[6] * y + e[10] * z + e[14];
      }
      const count = index ? index.length : vertices;
      for (let t = 0; t + 2 < count; t += 3) {
        const a = (index ? index[t] : t) * 3, b = (index ? index[t + 1] : t + 1) * 3, c = (index ? index[t + 2] : t + 2) * 3;
        // Ordered so that p→q is the longest edge and r the apex.
        const ab = (world[b] - world[a]) ** 2 + (world[b + 1] - world[a + 1]) ** 2 + (world[b + 2] - world[a + 2]) ** 2;
        const bc = (world[c] - world[b]) ** 2 + (world[c + 1] - world[b + 1]) ** 2 + (world[c + 2] - world[b + 2]) ** 2;
        const ca = (world[a] - world[c]) ** 2 + (world[a + 1] - world[c + 1]) ** 2 + (world[a + 2] - world[c + 2]) ** 2;
        let p = c, q = a, r = b, base2 = ca;
        if (ab >= bc && ab >= ca) {p = a; q = b; r = c; base2 = ab;} else if (bc >= ca) {p = b; q = c; r = a; base2 = bc;}
        triangles++;
        const px = world[p], py = world[p + 1], pz = world[p + 2];
        const ux = world[q] - px, uy = world[q + 1] - py, uz = world[q + 2] - pz, vx = world[r] - px, vy = world[r + 1] - py, vz = world[r + 2] - pz;
        // A triangle smaller than the sample step marks its middle.
        if (base2 <= step2) {mark(px + (ux + vx) / 3, py + (uy + vy) / 3, pz + (uz + vz) / 3, w); continue;}
        // Otherwise rows from the long edge to the apex, a step apart both ways.
        const edge = Math.sqrt(base2), cx = uy * vz - uz * vy, cy = uz * vx - ux * vz, cz = ux * vy - uy * vx;
        const rows = Math.ceil(Math.sqrt(cx * cx + cy * cy + cz * cz) / edge / step), along = edge / step;
        for (let i = 0; i <= rows; i++) {
          const t = i / rows, sx0 = px + vx * t, sy0 = py + vy * t, sz0 = pz + vz * t, k = 1 - t, m = Math.ceil(along * k);
          for (let j = 0; j <= m; j++) {const s = m ? j / m * k : 0; mark(sx0 + ux * s, sy0 + uy * s, sz0 + uz * s, w);}
        }
      }
    });
  }
  return {occupied, triangles, size};
}
export function bakeOcclusion(T, roots, box = AO_BOX, {strength = 2.6, base = .12, floor = .3} = {}) {
  const [nx, ny, nz] = box.cells, {occupied, triangles, size} = voxelize(roots, box);
  // The floor the case stands on.
  for (let k = 0; k < nz; k++) for (let i = 0; i < nx; i++) occupied[k * ny * nx + i] = 1;
  // Two box blurs, radius 3, along each axis: a soft, triangular share of solid.
  const density = blur3(blur3(occupied, nx, ny, nz, 3), nx, ny, nz, 3);
  const data = new Uint8Array(nx * ny * nz);
  for (let i = 0; i < data.length; i++) data[i] = Math.round(255 * Math.max(floor, Math.min(1, 1 - strength * (density[i] - base))));
  return {texture: volumeTexture(T, data, nx, ny, nz), triangles, min: new T.Vector3(...box.min), size: new T.Vector3(...size)};
}
function blur3(src, nx, ny, nz, r) {
  let a = src, out;
  for (const [n, stride, lines] of [[nx, 1, ny * nz], [ny, nx, nx * nz], [nz, nx * ny, nx * ny]]) {
    out = new Float32Array(a.length);
    for (let line = 0; line < lines; line++) {
      const start = stride === 1 ? line * nx : stride === nx ? Math.floor(line / nx) * nx * ny + line % nx : line;
      let sum = 0;
      for (let i = -r; i <= r; i++) if (i >= 0 && i < n) sum += a[start + i * stride];
      for (let i = 0; i < n; i++) {
        out[start + i * stride] = sum / (2 * r + 1);
        const add = i + r + 1, drop = i - r;
        if (add < n) sum += a[start + add * stride];
        if (drop >= 0) sum -= a[start + drop * stride];
      }
    }
    a = out;
  }
  return a;
}
function volumeTexture(T, data, nx, ny, nz, format = T.RedFormat) {
  const texture = new T.Data3DTexture(data, nx, ny, nz);
  Object.assign(texture, {format, type: T.UnsignedByteType, minFilter: T.LinearFilter, magFilter: T.LinearFilter,
    wrapS: T.ClampToEdgeWrapping, wrapT: T.ClampToEdgeWrapping, wrapR: T.ClampToEdgeWrapping, unpackAlignment: 1, needsUpdate: true});
  return texture;
}
// The volume's uniforms, shared by every material that reads it. They start
// with a volume that occludes nothing and a spill that reaches everywhere, so
// materials compile before the bakes.
export function occlusionState(T, box = AO_BOX, spillBox = SPILL_BOX) {
  const volume = {texture: volumeTexture(T, new Uint8Array([255]), 1, 1, 1), min: new T.Vector3(...box.min), size: new T.Vector3(...box.max.map((v, i) => v - box.min[i]))};
  const open = () => volumeTexture(T, new Uint8Array(4).fill(255), 1, 1, 1, T.RGBAFormat);
  return {uniforms: {uVolumeAO: {value: volume.texture}, uVolumeMin: {value: volume.min}, uVolumeSize: {value: volume.size},
    uSpillVis0: {value: open()}, uSpillVis1: {value: open()},
    uSpillMin: {value: new T.Vector3(...spillBox.min)}, uSpillSize: {value: new T.Vector3(...spillBox.max.map((v, i) => v - spillBox.min[i]))},
    uSpillOffset: {value: SPILL_OFFSET}, uSpillFloor: {value: SPILL_FLOOR}, uSpillChannel: {value: new Int32Array(SPILL_SLOTS).fill(-1)}}};
}

// ---- spill ---------------------------------------------------------------------
// How much of each spill light reaches each cell of a grid in and round the
// case. The light spreads outward from its own cell one layer of cells at a
// time: a cell takes what reached the cells between it and the light and
// passes on what its own steel lets through (nothing through a solid part,
// half through a lattice). Mixing the nearer cells softens a shadow's edge
// the further it falls, as a light the size of a fan's would. The volume keeps
// what arrives at a cell, so a part is lit on the side it faces the light with
// and dark behind. Two RGBA volumes hold eight channels; spill lights that
// stand within a fan's hub of each other (the lower fans' all meet near the
// middle of their chamber) share one, spread from the middle of the group.
export const SPILL_BOX = Object.freeze({min: Object.freeze([-560, 0, -420]), max: Object.freeze([560, 560, 420]), cells: Object.freeze([80, 40, 60])});
export const SPILL_CHANNELS = 8, SPILL_SLOTS = 24, SPILL_GROUP = 48;
// A surface asks a cell's width off itself, on the side it faces; the least
// of a light that still reaches a place it cannot see (light off the walls).
const SPILL_OFFSET = 14, SPILL_FLOOR = .08;
function spread(occupied, [nx, ny, nz], light, reach, arrives, leaves) {
  const n = [nx, ny, nz], stride = [1, nx, nx * ny], slabs = [];
  arrives.fill(1); leaves.fill(1);
  for (let a = 0; a < 3; a++) for (const s of [1, -1]) {
    for (let c = s > 0 ? Math.ceil(light[a]) : Math.floor(light[a]); c >= 0 && c < n[a]; c += s) {
      const d = Math.abs(c - light[a]); if (d > reach) break;
      if (d >= 1) slabs.push([d, a, s, c]);
    }
  }
  // Nearest layers first: every cell a layer reads from is then already done.
  slabs.sort((p, q) => p[0] - q[0]);
  for (const [d, a, s, c] of slabs) {
    const b = (a + 1) % 3, e = (a + 2) % 3, from = (c - s) * stride[a], reach2 = reach * reach;
    const b0 = Math.max(0, Math.ceil(light[b] - d)), b1 = Math.min(n[b] - 1, Math.floor(light[b] + d));
    const e0 = Math.max(0, Math.ceil(light[e] - d)), e1 = Math.min(n[e] - 1, Math.floor(light[e] + d));
    for (let v = e0; v <= e1; v++) for (let u = b0; u <= b1; u++) {
      const du = u - light[b], dv = v - light[e], far2 = d * d + du * du + dv * dv;
      if (far2 > reach2) continue;
      // The point one layer nearer the light on the way to it, between four cells.
      const pu = Math.min(n[b] - 1, Math.max(0, u - du / d)), pv = Math.min(n[e] - 1, Math.max(0, v - dv / d));
      const u0 = Math.min(n[b] - 2, Math.floor(pu)), v0 = Math.min(n[e] - 2, Math.floor(pv)), fu = pu - u0, fv = pv - v0;
      const at0 = from + u0 * stride[b] + v0 * stride[e];
      const reached = (leaves[at0] * (1 - fu) + leaves[at0 + stride[b]] * fu) * (1 - fv)
        + (leaves[at0 + stride[e]] * (1 - fu) + leaves[at0 + stride[b] + stride[e]] * fu) * fv;
      const at = c * stride[a] + u * stride[b] + v * stride[e];
      arrives[at] = reached;
      // The light's own cells let it out, wherever it was put.
      leaves[at] = far2 < 6.25 ? reached : reached * (1 - occupied[at]);
    }
  }
}
// The channel of each spill light ({position: [x, y, z] in mm, reach in mm})
// and each channel's own light, at the middle of the lights that share it. A
// light joins the nearest group within SPILL_GROUP mm; once every channel is
// taken, the nearest group whatever the distance.
export function groupSpill(lights, channels = SPILL_CHANNELS, within = SPILL_GROUP) {
  const groups = [], channelOf = [];
  for (const light of lights) {
    let best = -1, near = Infinity;
    groups.forEach((group, i) => {const d = Math.hypot(...group.position.map((v, k) => v - light.position[k])); if (d < near) {near = d; best = i;}});
    if (best < 0 || (near > within && groups.length < channels)) {best = groups.length; groups.push({position: [...light.position], reach: light.reach, count: 0});}
    const group = groups[best];
    group.position = group.position.map((v, k) => (v * group.count + light.position[k]) / (group.count + 1));
    group.reach = Math.max(group.reach, light.reach); group.count++; channelOf.push(best);
  }
  return {groups, channelOf};
}
// `lights` are the spill's lights by channel (groupSpill's groups), or nothing
// for an unused channel.
export function bakeSpill(T, roots, lights, box = SPILL_BOX) {
  const cells = box.cells, [nx, ny, nz] = cells, count = nx * ny * nz, {occupied, size} = voxelize(roots, box);
  const cell = size.map((s, i) => s / cells[i]), arrives = new Float32Array(count), leaves = new Float32Array(count);
  const data = Array.from({length: SPILL_CHANNELS / 4}, () => new Uint8Array(count * 4).fill(255));
  lights.slice(0, SPILL_CHANNELS).forEach((light, channel) => {
    if (!light) return;
    spread(occupied, cells, light.position.map((v, i) => (v - box.min[i]) / cell[i] - .5), light.reach / Math.min(...cell) + 1, arrives, leaves);
    const out = data[channel >> 2], c = channel & 3;
    for (let i = 0; i < count; i++) out[i * 4 + c] = Math.round(255 * arrives[i]);
  });
  return {textures: data.map(d => volumeTexture(T, d, nx, ny, nz, T.RGBAFormat)), min: new T.Vector3(...box.min), size: new T.Vector3(...size)};
}
// A bake swaps its volumes in under the same uniforms, without a recompile.
export function updateSpill(state, volume) {
  volume.textures.forEach((texture, i) => {
    const uniform = state.uniforms['uSpillVis' + i];
    uniform.value.dispose(); uniform.value = texture;
  });
  state.uniforms.uSpillMin.value.copy(volume.min); state.uniforms.uSpillSize.value.copy(volume.size);
}
// Which channel each of the scene's point lights reads, in the order three.js
// hands them to the shaders: the scene's own order, hidden branches left out.
// A spill light carries its channel as `userData.spill`.
export function spillOrder(root, state) {
  const channels = state.uniforms.uSpillChannel.value; channels.fill(-1);
  let at = 0;
  root.traverseVisible(object => {
    if (!object.isPointLight) return;
    if (at < channels.length && Number.isInteger(object.userData.spill) && object.userData.spill < SPILL_CHANNELS) channels[at] = object.userData.spill;
    at++;
  });
  return at;
}
// Every lit, solid material under `root` not reading it yet starts to.
export function applyOcclusion(T, root, state) {
  patchLights(T);
  const uniforms = state.uniforms, seen = new Set();
  root.traverse(object => {
    const m = object.material;
    if (!object.isMesh || Array.isArray(m) || !m?.isMeshStandardMaterial || (m.transparent && !m.alphaTest) || seen.has(m) || m.defines?.USE_VOLUME_AO !== undefined) return;
    seen.add(m);
    m.defines = {...m.defines, USE_VOLUME_AO: '', USE_SPILL_VIS: '', SPILL_SLOTS};
    patch(m, 'ao', shader => {
      Object.assign(shader.uniforms, uniforms);
      shader.vertexShader = shader.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vVolumeP;')
        .replace('#include <project_vertex>', '#include <project_vertex>\nvVolumeP = ( modelMatrix * vec4( transformed, 1. ) ).xyz;');
      shader.fragmentShader = shader.fragmentShader.replace('#include <common>', `#include <common>
varying vec3 vVolumeP; uniform highp sampler3D uVolumeAO; uniform vec3 uVolumeMin, uVolumeSize;
uniform lowp sampler3D uSpillVis0, uSpillVis1; uniform vec3 uSpillMin, uSpillSize; uniform float uSpillOffset, uSpillFloor;
uniform int uSpillChannel[ SPILL_SLOTS ];
float spillShare( int channel, vec4 a, vec4 b ) {
	if ( channel < 0 ) return 1.;
	vec4 v = channel < 4 ? a : b;
	int k = channel - ( channel / 4 ) * 4;
	return mix( uSpillFloor, 1., k < 2 ? ( k == 0 ? v.x : v.y ) : ( k == 2 ? v.z : v.w ) );
}`);
    });
  });
  return seen.size;
}
// A bake swaps its texture in under the same uniforms, without a recompile.
export function updateOcclusion(state, volume) {
  state.uniforms.uVolumeAO.value.dispose();
  state.uniforms.uVolumeAO.value = volume.texture;
  state.uniforms.uVolumeMin.value.copy(volume.min); state.uniforms.uVolumeSize.value.copy(volume.size);
}

// ---- floor ---------------------------------------------------------------------
// The mirror camera is the view's own, turned over under the floor (y = 0), so
// it sees what the floor would reflect. Parts on layer 1 alone are left out of
// it (the floor itself, printed markings, airflow); the view's camera sees
// both layers. `place` moves the mirror camera and fixes the matrix the floor
// reads the picture with, so a picture a frame old still lies where it was
// taken. `draw` takes the picture and, from its depths, how far away the
// nearest part round each pixel is (the nearest of nine, so a mesh reads as
// its steel and not as a scatter of holes), which the floor reads for the
// sheen's softness and fade. That needs a float target: without one, keep the
// sheen off (`show(false)`).
export function createFloorMirror(T, {type, samples = 0, scale = 1 / 3} = {}) {
  const depth = new T.DepthTexture(1, 1); depth.type = T.UnsignedIntType; depth.minFilter = depth.magFilter = T.NearestFilter;
  const target = new T.WebGLRenderTarget(1, 1, {type, samples, depthTexture: depth});
  Object.assign(target.texture, {generateMipmaps: true, minFilter: T.LinearMipmapLinearFilter, magFilter: T.LinearFilter});
  const reach = new T.WebGLRenderTarget(1, 1, {type: T.HalfFloatType, depthBuffer: false});
  const camera = new T.PerspectiveCamera(); camera.matrixAutoUpdate = false;
  const over = new T.Matrix4().makeScale(1, -1, 1), handed = new T.Matrix4().makeScale(-1, 1, 1);
  const bias = new T.Matrix4().set(.5, 0, 0, .5, 0, .5, 0, .5, 0, 0, .5, .5, 0, 0, 0, 1);
  const uniforms = {uMirror: {value: target.texture}, uMirrorReach: {value: reach.texture}, uMirrorMatrix: {value: new T.Matrix4()},
    uMirrorLens: {value: new T.Vector4(1, 2, 1, 1)}, uMirrorSheen: {value: new T.Vector4(...MIRROR_SHEEN, MIRROR_REACH, 1)}};
  const nearest = new T.Mesh(new T.PlaneGeometry(2, 2), new T.ShaderMaterial({uniforms: {uDepth: {value: depth}, uLens: uniforms.uMirrorLens}, depthTest: false, depthWrite: false, toneMapped: false,
    vertexShader: 'void main() { gl_Position = vec4( position.xy, 0., 1. ); }',
    fragmentShader: `uniform highp sampler2D uDepth; uniform vec4 uLens;
void main() {
	ivec2 at = ivec2( gl_FragCoord.xy ), top = textureSize( uDepth, 0 ) - 1;
	float z = 1.;
	for ( int j = -1; j <= 1; j ++ ) for ( int i = -1; i <= 1; i ++ ) z = min( z, texelFetch( uDepth, clamp( at + ivec2( i, j ), ivec2( 0 ), top ), 0 ).x );
	gl_FragColor = vec4( uLens.x * uLens.y / ( uLens.y - z * ( uLens.y - uLens.x ) ), 0., 0., 1. );
}`}));
  nearest.frustumCulled = false;
  const stage = new T.Scene(), flat = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1); stage.add(nearest);
  let level = 1;
  return {
    target, reach, camera, uniforms,
    setSize(width, height) {
      const w = Math.max(1, Math.round(width * scale)), h = Math.max(1, Math.round(height * scale));
      target.setSize(w, h); reach.setSize(w, h);
    },
    // Eases the sheen in or out over a quarter second; says whether the
    // mirror still shows and is worth drawing.
    show(on, delta) {
      level += ((on ? 1 : 0) - level) * (1 - Math.exp(-delta * 8)); if (Math.abs(level - (on ? 1 : 0)) < .004) level = on ? 1 : 0;
      uniforms.uMirrorSheen.value.x = MIRROR_SHEEN[0] * level; uniforms.uMirrorSheen.value.y = MIRROR_SHEEN[1] * level;
      return level > 0;
    },
    place(view) {
      camera.matrix.copy(over).multiply(view.matrixWorld).multiply(handed); camera.updateMatrixWorld(true);
      camera.projectionMatrix.copy(view.projectionMatrix); camera.projectionMatrixInverse.copy(view.projectionMatrixInverse);
      camera.near = view.near; camera.far = view.far;
      uniforms.uMirrorMatrix.value.copy(bias).multiply(camera.projectionMatrix).multiply(camera.matrixWorldInverse);
      // Near, far, the picture's height in pixels over the lens's (a pixel at
      // distance 1) and its top mip level.
      uniforms.uMirrorLens.value.set(view.near, view.far, target.height * view.projectionMatrix.elements[5] / 2, Math.floor(Math.log2(Math.max(target.width, target.height))));
      // The eye's height over the floor, to tell how high a reflected part is.
      uniforms.uMirrorSheen.value.w = Math.abs(camera.matrixWorld.elements[13]);
    },
    // The mirror's picture. It never draws the key light's shadow: three.js draws a
    // shadow that waits to be drawn again (shadowMap.needsUpdate) in the first picture
    // taken after the wait began, with only the parts that picture's camera sees, and
    // this camera sees layer 0 alone. Drawn here, the shadow would leave out every part on
    // the view's other layer (the boards, the memory, the cards, the cables) until
    // the next redraw, on a load whose stream's first events come just after the
    // view's first frame. The wait is kept for the view's own picture.
    draw(renderer, scene) {
      const waiting = renderer.shadowMap.needsUpdate;
      renderer.shadowMap.needsUpdate = false;
      try {
        renderer.setRenderTarget(target); renderer.render(scene, camera);
        renderer.setRenderTarget(reach); renderer.render(stage, flat);
      } finally {renderer.shadowMap.needsUpdate = waiting || renderer.shadowMap.needsUpdate;}
    },
  };
}
// How much of its mirror the floor shows, seen from straight above and at a
// grazing view (the lights are drawn far dimmer than they are, so a floor's
// true few per cent would not show; a satin floor never mirrors fully); the
// height above the floor, in mm, at which a part's reflection has faded to
// 37 %, so the sheen stays under the case and the light in the fans; and how
// fast it softens: the blur's radius over the distance the reflected light
// travelled from the part to the floor.
export const MIRROR_SHEEN = Object.freeze([.25, .6]), MIRROR_REACH = 120;
const MIRROR_SOFT = .09;
export function mirrorFloor(material, mirror) {
  patch(material, 'mirror', shader => {
    Object.assign(shader.uniforms, mirror.uniforms);
    shader.vertexShader = shader.vertexShader.replace('#include <common>', '#include <common>\nuniform mat4 uMirrorMatrix; varying vec4 vMirror;')
      .replace('#include <project_vertex>', '#include <project_vertex>\nvMirror = uMirrorMatrix * modelMatrix * vec4( transformed, 1. );');
    shader.fragmentShader = shader.fragmentShader.replace('#include <common>',
      '#include <common>\nuniform sampler2D uMirror, uMirrorReach; uniform vec4 uMirrorLens, uMirrorSheen; varying vec4 vMirror;')
      .replace('#include <opaque_fragment>', `if ( uMirrorSheen.y > 0. ) {
	vec2 mirrorUV = vMirror.xy / vMirror.w;
	// How far past the floor the reflected part is, as a share of the way to
	// it, and so how high over the floor it stands.
	float mirrorHit = max( texture2D( uMirrorReach, mirrorUV ).r, vMirror.w );
	float mirrorPast = ( mirrorHit - vMirror.w ) / mirrorHit;
	float mirrorHeight = uMirrorSheen.w * mirrorPast / max( 1. - mirrorPast, 1e-3 );
	float mirrorLod = clamp( log2( max( 1., ${MIRROR_SOFT.toFixed(3)} * mirrorPast * uMirrorLens.z ) ) + 1.5, 0., uMirrorLens.w - 2. );
	vec2 mirrorStep = exp2( mirrorLod ) * .7 / vec2( textureSize( uMirror, 0 ) );
	vec3 mirrorLight = textureLod( uMirror, mirrorUV, mirrorLod ).rgb * .4
		+ ( textureLod( uMirror, mirrorUV + mirrorStep, mirrorLod ).rgb + textureLod( uMirror, mirrorUV - mirrorStep, mirrorLod ).rgb
		+ textureLod( uMirror, mirrorUV + vec2( mirrorStep.x, - mirrorStep.y ), mirrorLod ).rgb + textureLod( uMirror, mirrorUV - vec2( mirrorStep.x, - mirrorStep.y ), mirrorLod ).rgb ) * .15;
	float mirrorGraze = 1. - saturate( dot( normal, geometryViewDir ) );
	outgoingLight += max( mirrorLight, 0. ) * mix( uMirrorSheen.x, uMirrorSheen.y, mirrorGraze * mirrorGraze * mirrorGraze ) * exp( - mirrorHeight / uMirrorSheen.z );
}
#include <opaque_fragment>`);
  });
}
