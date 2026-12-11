/**
 * The ember screen saver at its lowest settings: the same picture in one stateless pass, for the
 * drawn monitor's glass (case-screen.js: 384 × 162, smoothly enlarged).
 * Ported from orchestratorgb/themes/ember/screensaver: its camera and lens blur (1 lump up, 2.5° down, focal
 * length 1.55, focused at 3.6); its layout (build_bed: the long log away to the left, the lead log's
 * broken end to the lens, the hollow, the bed banked up behind, dark lumps out of focus along the
 * foot); its palette (glow.glsl, in Oklab); its heat (heat.frag, Ember.weather: rest, slow regions,
 * creeping veins, a breath every few seconds, a roar every minute or two, pockets that flare); its
 * charcoal (bake_shade.frag: hot cracks, their light spilled on the faces, ash, the bed's glow, a
 * dull sheen; scene.glsl's alligatoring on the long log, cells round the lead log's heart); its
 * flames (Ember.fire on the six flame sites, flame.glsl's colours and light); the smoke of the
 * smouldering points, lit by the bed; the sparks (spark.comp: flecks rising, pops, a roar's storm,
 * now and then a wide disc from under the lens). Dropped, as they need state or many samples: the
 * ray-marched bed and its baked lens blur (here analytic shapes softened by the same blur), the air
 * simulation (smoke and sparks ride drifting noise instead), glints, ash flakes, shimmer, grain, bloom.
 */
export const SCENE = Object.freeze({
  name: 'ember',
  // 256 × 256 dice, read smoothly between them: the value noise is one lookup, not four hashes
  uniforms(T) {
    const n = 256, data = new Uint8Array(n * n); let x = 0x9e3779b9;
    for (let i = 0; i < 4 * n * n; i++) { x ^= x << 13; x ^= x >>> 17; x ^= x << 5; if (!(i & 3)) data[i >> 2] = x & 255; }
    const dice = new T.DataTexture(data, n, n, T.RedFormat, T.UnsignedByteType);
    dice.wrapS = dice.wrapT = T.RepeatWrapping; dice.magFilter = dice.minFilter = T.LinearFilter; dice.generateMipmaps = false; dice.needsUpdate = true;
    return {uDice: {value: dice}};
  },
  glsl: `
const float TAU = 6.2831853, FOCAL = 1.55, FOCUS = 3.6, SP = .0436194, CP = .9990482;
const vec3 CAM = vec3(0., 1., 0.), LUMA = vec3(.2126, .7152, .0722);
const vec2 HEART = vec2(.62, 3.62);
// ---- dice and noise
uniform sampler2D uDice;
uint ih(uint x) { x ^= x >> 16; x *= 0x7feb352du; x ^= x >> 15; x *= 0x846ca68bu; x ^= x >> 16; return x; }
float h1(float n) { return float(ih(floatBitsToUint(n))) * 2.3283064e-10; }
vec4 h4(float n) { uint a = ih(floatBitsToUint(n) + 0x9e3779b9u); return vec4(a & 255u, (a >> 8) & 255u, (a >> 16) & 255u, a >> 24) / 255.; }
float h2(vec2 c) { uvec2 u = floatBitsToUint(c); return float(ih((u.x + 0x9e3779b9u) * 0x8da6b343u ^ u.y * 0xd8163841u)) * 2.3283064e-10; }
float vn(vec2 p) { vec2 i = floor(p), f = fract(p); return textureLod(uDice, (mod(i, 256.) + f * f * (3. - 2. * f) + .5) / 256., 0.).r; }
float vt(vec2 p, float z) {     // noise that also churns in time z, periodic (64): a wrapped clock never jumps
  float i = floor(z), f = fract(z); return mix(vn(p + 37.1 * mod(i, 64.)), vn(p + 37.1 * mod(i + 1., 64.)), f * f * (3. - 2. * f));
}
// Voronoi (bake_voro.comp): x nearest, y second nearest (cell units), z the nearest cell's die; period 0: none
vec3 cells(vec2 p, float period) {
  vec2 i = floor(p); vec3 r = vec3(8., 8., 0.);
  for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
    vec2 c = i + vec2(x, y); float k = h2(period > 0. ? vec2(mod(c.x, period), c.y) : c);
    vec2 o = c + .5 + .8 * (vec2(k, fract(k * 37.1)) - .5) - p; float d = dot(o, o);
    if (d < r.x) r = vec3(d, r.x, k); else if (d < r.y) r.y = d;
  }
  return vec3(sqrt(r.xy), r.z);
}
// ---- the colour of glowing charcoal (glow.glsl): its stops in Oklab, mixed there
vec3 glow(float T) {
  if (T <= 0.) { float k = smoothstep(-.34, 0., T); return vec3(.03907, 0., 0.) * k * k * k; }
  vec3 a = vec3(.2057, .08309, .046), b = vec3(.48093, .19011, .1077); float f = T / .28;
  if (T >= 1.) { a = vec3(1.19094, .07106, .26589); b = vec3(1.3711, .00764, .16779); f = min((T - 1.) / .3, 1.); }
  else if (T >= .76) { a = vec3(.91462, .19982, .20896); b = vec3(1.19094, .07106, .26589); f = (T - .76) / .24; }
  else if (T >= .52) { a = vec3(.71283, .26201, .16029); b = vec3(.91462, .19982, .20896); f = (T - .52) / .24; }
  else if (T >= .28) { a = b; b = vec3(.71283, .26201, .16029); f = (T - .28) / .24; }
  vec3 l = mat3(1., 1., 1., .3963378, -.1055614, -.0894842, .2158038, -.0638542, -1.2914855) * mix(a, b, f);
  return mat3(4.0767417, -1.268438, -.0041961, -3.3077116, 2.6097574, -.7034186, .2309699, -.3413194, 1.7076147) * (l * l * l);
}
vec3 glowLite(float T) {        // the same within a fifth, for the many small things (sparks, discs)
  vec3 k = smoothstep(vec3(-.3, .45, .95), vec3(1.1, 1.45, 1.4), vec3(T)); return vec3(3.5, 2.6, .9) * k * k;
}
// ---- the lens
vec3 rayDir(vec2 p) { return normalize(vec3(p.x, p.y * CP - FOCAL * SP, FOCAL * CP + p.y * SP)); }
float depthOf(vec3 w) { vec3 v = w - CAM; return v.z * CP - v.y * SP; }
float lens(float d) { return min(abs(.034 * (1. - FOCUS / d)), .08); }      // blur radius, picture heights
// ---- the air over the bed (Ember.weather, heat.frag's gusts): a breath every few seconds, now and then a
// roar. gAir x: the air at the surface now, y: the heat it leaves there (the coals cool slowly), z: the air
// over the heart; gLean: how hard that pushes across the picture; gBreath: when the two latest breaths came
vec3 gAir; vec2 gBreath; float gRoarT, gLean;
float fall(float x) { return 1. / (1. + x * (1. + .5 * x)); }        // about exp(-x), x >= 0
void gust(float age, float S, float tail, float width, float speed, float slope, float side, vec2 xz, float rag) {
  float live = S * step(0., age) * smoothstep(16., 12., age), tr = speed * max(age, 0.);
  vec2 d = normalize(vec2(slope, 1.)), o = vec2(.3 + side * d.y, 5.5 - side * d.x) - 9. * d, rel = xz - o;
  float s = dot(rel, d) + rag - tr, a = dot(rel, vec2(-d.y, d.x)) / width, lane = live * fall(a * a);
  gAir.xy += vec2(smoothstep(.45, -.15, s) * fall(max(-s, 0.) / tail), smoothstep(.95, -.15, s) * fall(max(-s, 0.) / (tail + 1.9 * speed))) * lane;
  rel = HEART - o; s = dot(rel, d) - tr; a = dot(rel, vec2(-d.y, d.x)) / width;
  float here = smoothstep(.45, -.15, s) * fall(max(-s, 0.) / tail) * live * fall(a * a);
  gAir.z += here; gLean += here * d.x;
}
float roarAt(float j) { return j < .5 ? 48. + 18. * h1(91.7) : 57. + 105. * j + 70. * (h1(j + 91.7) - .5); }
void weather(vec2 xz, float t) {
  gAir = vec3(0.); gLean = 0.;
  float rag = 1.8 * vn(xz * .55) - .9, j = max(floor((t - 22.) / 105.), 0.);
  gRoarT = roarAt(j) > t && j > 0. ? roarAt(j - 1.) : roarAt(j);
  vec4 r = h4(j * 3.7 + 1.);
  gust(t - gRoarT, 4., 12., 11., 3.6, -.21 + .61 * r.x, 2. * (r.y - .5), xz, rag);
  float k0 = floor((t - 2.) / 6.5);
  for (int n = 0; n < 3; n++) {
    float k = k0 - float(n), T0 = 2. + 6.5 * (k + .6 * h1(k + .37));
    vec4 r = h4(k * 7.1 + 3.), q = h4(k * 7.1 + 4.);
    float S = k < 0. || (T0 > gRoarT && T0 < gRoarT + 9.) ? 0. : .16 + .22 * r.y;      // a roar has the air
    if (n < 2) gBreath[n] = S > 0. ? T0 : -99.;
    gust(t - T0, S, 1.4 + 2.2 * r.z, 2.2 + 3.8 * r.w, 2.6 + 1.6 * q.x, -.53 + 1.31 * q.y, 7. * (q.z - .5), xz, rag);
  }
  gAir = .56 * (1. - exp(-gAir / .56));             // gusts on gusts do not add for ever
}
// how lively the fire was at time tb: pops and flecks come far more often in a breath, a storm in a roar
float lively(float tb) {
  vec3 a = max(tb - vec3(gBreath, gRoarT), 0.), e = smoothstep(0., .4, a) * smoothstep(vec3(4.5, 4.5, 5.), vec3(0., 0., 3.5), a);
  return 1. + 2.2 * (e.x * step(-50., gBreath.x) + e.y * step(-50., gBreath.y)) + 12. * e.z;
}
// ---- pockets that pop (Ember.pops): one every 3.4 s or so, in the hollow, on the long log's upper
// side or on the lead log's end. Out: x, y on the picture, when, its distance
vec4 popAt(float k, out vec4 r) {
  r = h4(k * 5.3 + 2.);
  vec2 at = r.x < .5 ? vec2(.17 + .14 * r.y, -.46) : r.x < .78 ? vec2(-.75 + .7 * r.y, -.12 - .1 * r.z) : vec2(.45 + .2 * r.y, -.3 + .12 * r.z);
  return vec4(at, (k + .7 * r.w) * 3.4, r.x < .5 ? 3.9 : r.x < .78 ? 4.3 : 3.65);
}
// the sparks a pocket throws: count of 12 fanned round side, slowed by the air, carried up and pulled
// down; each keeps to its twelfth of the fan, so only the two whose ways pass nearest can be near
void pop(vec2 P, vec3 at, float age, float seed, float count, float most, float side, float speed, float zSurf, inout vec4 best) {
  vec4 r = h4(seed);
  float w = .25 + 1.1 * r.z * r.z, x = age * 2.2 / (.35 + r.z), spread = .35 + .25 * r.y;
  vec2 d = P - at.xy - vec2(0., .05 * age - .045 * w * age * age);
  float bin = (d.x / (abs(d.x) + max(d.y, 0.) + 1e-5) - side + spread) / (2. * spread) * 12. - .5;
  for (int k = 0; k < 2; k++) {
    float b = clamp(floor(bin) + float(k), 0., 11.);
    vec4 sk = h4(seed + b * 1.7);
    float u = side + spread * ((b + .5 + .6 * (sk.x - .5)) / 6. - 1.), life = min(.5 + 3.4 * sk.w * sk.w, most);
    float R = speed * (.06 + .5 * sk.y * sk.y) * x / (1. + x) / 2.2 * (.35 + r.z);
    float dist = length(d - R * normalize(vec2(u, 1. - abs(u)))) * uRes.y / 1.1, on = step(0., age) * smoothstep(life, life - .2, age) * step(fract(sk.z * 7.9) * 12., count);
    if (dist < best.x && on > 0.) best = vec4(dist, 1.05 + .25 * sk.x - 1.25 * age / (life * .8), (.7 + .9 * sk.y) * on, step(zSurf + .1, at.z));
  }
}
// ---- how hot the bed is at a point of it now (heat.frag)
float heatAt(vec2 xz, float t, vec2 pic) {
  vec2 drift = vec2(.004, .0027) * t;
  float region = vn(xz * .23 + vec2(476.28, 253.24) + drift + vec2(.007, -.005) * t) - .5;
  float vein = clamp(1. - abs(vt(xz * .8 - 3. * drift + 9., mod(t * .085, 64.)) * 2. - 1.) * 5., 0., 1.);
  vein *= vein * vein * smoothstep(.45, .62, vn(xz * .31 + 40. + .03 * t));
  vec4 r, p = popAt(floor(t / 3.4), r);         // a pocket that has just popped flares, and the coals keep it a while
  float age = t - p.z, fl = smoothstep(0., .25, age) * smoothstep(6., 0., age) * .35 * max(1. - dot(pic - p.xy, pic - p.xy) / .008, 0.);
  return .42 * smoothstep(-.6, 3.2, t) + .25 * region + .26 * vein + gAir.y + fl;
}
// ---- charcoal at heat H (bake_shade.frag, cut down): its own glow (never the gold of a crack), the
// light of the nearest crack spilled on it, the bed's glow on it (gFar) and its dull silvery sheen;
// the crack's dark lip; then the crack itself
vec3 gFar;
vec3 charcoal(float H, float face, float hot, float crack, float cut, float spill, float ash, float amb, float sheen, float cFar, float groove) {
  float thin = ash * (1. - .6 * smoothstep(-.1, .4, H - face));
  vec3 gap = glow(H - crack), far = glow(H - cFar + .08), c = glow(min(H - face, hot)) * (1. - .8 * thin);
  vec3 light = gap * (.3 + .5 * thin) * spill + far * amb;
  gFar = far;
  light = mix(light, vec3(dot(light, LUMA)) * vec3(1., .84, .7) * 1.5, .6 * thin);
  c += mix(.034, .36, thin) * light / (1. + .9 * dot(light, LUMA));
  c += mix(far, vec3(dot(far, LUMA)) * vec3(1., .9, .8), .5) * .25 * sheen;
  return mix(c * (1. - .75 * groove), gap, cut);
}
float bump(float x) { x = max(1. - x * x * .5, 0.); return x * x; }       // a soft bell, 1 at 0, gone at 1.4
float edgeLine(float d, float w, float px) { float W = max(w, px); return w / W * bump(d / W); }     // a crack as light, never thinner than a texel
float deepOf(float k) { return .8 * pow(1. - pow(k, .6), 1.5); }     // a narrow crack shows its cooler walls, not its bottom
float spillOf(float edge, float gape) { return (.7 / (1. + edge / .03) + .3 / (1. + edge / .1)) / (1. + edge / .1) * (.25 + .75 * smoothstep(.15, .7, gape)); }
float away(vec2 xz) { return max(smoothstep(.9, 5., length(xz - HEART)), .75 * smoothstep(-1.2, -3.4, xz.x)); }    // the fire dies toward its edges
// ---- the two logs (Ember.build_bed): the long one going away to the left; the short thick lead, its broken end to the lens
const vec3 LN = vec3(.2, .2, 4.08), LAX = vec3(-.985175, .017592, .170646);
const vec3 EC = vec3(1.3, .32, 3.63), EN = vec3(-.167465, .039404, -.98509), EU = vec3(.985856, 0., -.167595), EV = vec3(.006604, .999223, .038846);
// a cylinder seen along rd: how much of the pixel it covers (its outline a pixel soft), where it is hit
float cylinder(vec3 rd, vec3 base, vec3 ax, float R, float len, out vec3 q, out vec3 n, out float along) {
  vec3 o = CAM - base, dd = rd - dot(rd, ax) * ax, ww = o - dot(o, ax) * ax;
  float A = max(dot(dd, dd), 1e-5), B = dot(dd, ww), C = dot(ww, ww) - R * R, disc = B * B - A * C, tt = disc > 0. ? (-B - sqrt(disc)) / A : -B / A;
  q = CAM + rd * max(tt, .1); along = dot(q - base, ax);
  vec3 out_ = q - base - along * ax; n = out_ / max(length(out_), 1e-4);
  float px = max(depthOf(q), .5) / FOCAL / uRes.y;
  return step(.5, tt) * clamp(.5 - (sqrt(max(dot(ww, ww) - B * B / A, 0.)) - R) / px, 0., 1.) * clamp((along - .03) / px + .5, 0., 1.) * clamp((len - along) / px, 0., 1.);
}
// the alligatoring of a log's round (scene.glsl alligator): rows along the grain, cross cracks that stop at
// them. Out: the crack's cut (as light), its gape, the spill on the face; the block, the crack's dark lip
vec3 alligator(float a, float s, float px, out float blk, out float groove) {
  const float PITCH = .20944, GAP = .017;
  float j0 = floor(s / PITCH), lo = -9., hi = 9., kLo = 0., kHi = 0., row = 0.;
  for (int i = -1; i <= 2; i++) {
    float j = j0 + float(i); vec4 r = h4(j * 1.31 + 7.);
    float b = (j + .34 * (r.x - .5) + .2 * sin(a * 1.1 + TAU * r.y) + .07 * sin(a * 3.7 + TAU * r.z)) * PITCH;
    float k = mix(.13, 1., smoothstep(-.45, .2, sin(a * .9 + TAU * r.w))) * (.5 + .5 * fract(r.x * 7.3));
    if (b <= s && b > lo) { lo = b; kLo = k; row = j; }
    if (b > s && b < hi) { hi = b; kHi = k; }
  }
  vec4 rr = h4(row * 3.3 + 1.);
  float span = PITCH * (1.15 + 2.5 * pow(rr.x, 1.5)), phase = rr.y * span, mid = .5 * (lo + hi), m0 = floor((a + phase) / span), dl = 9., dr = 9., kl = 0., kr = 0.;
  blk = 0.;
  for (int i = -1; i <= 1; i++) {
    float m = m0 + float(i); vec4 r = h4(m * 5.7 + row * 31.3);
    float d = a - ((m + .5 + .7 * (r.x - .5)) * span - phase + (s - mid) * .9 * (r.y - .5));
    float k = r.z < .24 ? .13 : r.z < .6 ? .45 : 1.;
    if (d >= 0. && d < dl) { dl = d; kl = k; blk = m + row * 57.; }
    if (d < 0. && -d < dr) { dr = -d; kr = k; }
  }
  // (a cross crack is seen from aside, along the log: its hot bottom mostly hidden by its wall)
  vec4 d = vec4(s - lo, hi - s, dl, dr), k = vec4(kLo, kHi, kl, kr), w = GAP * k;
  vec4 cut = vec4(edgeLine(d.x, w.x, px), edgeLine(d.y, w.y, px), .5 * edgeLine(d.z, w.z, px), .5 * edgeLine(d.w, w.w, px));
  vec4 W = max(w, vec4(.7 * px)), g = max(1. - d * d / (W * W) * .5, 0.), lip = max(d - w, 0.);
  g *= g; groove = max(max(g.x, g.y), max(g.z, g.w));
  return vec3(max(max(cut.x, cut.y), max(cut.z, cut.w)), dot(cut, k) / max(dot(cut, vec4(1.)), 1e-4),
              max(max(spillOf(lip.x, kLo), spillOf(lip.y, kHi)), max(spillOf(lip.z, kl), spillOf(lip.w, kr))));
}
// ---- the bed: its depth at a height of the picture (the lumps' tops on the banked pile)
float bedZ(float y) { y = min(y, .075); return 7.17 + 12.67 * y + 5.78 * y * y; }
// further back the lens has it: the lumps a dim red blur, the hottest spots of them spread into discs
vec3 bedFar(vec2 P, float H, float aw) {
  vec2 Q = mat2(.87, .5, -.5, .87) * P;
  float lumps = .6 * vn(Q * vec2(9., 13.)) + .4 * vn(Q.yx * vec2(25., 17.) + 5.);
  vec3 c = glowLite(min(H, .62) + .15 - .2 * aw) * (.06 + .1 * (1. - aw) * (1. - aw)) * lumps * lumps * smoothstep(.15, .0, P.y);
  vec2 gi = floor(vec2(P.x / .07, (P.y + .3) / .042)), nb = vec2(fract(P.x / .07) > .5 ? 1. : -1., fract((P.y + .3) / .042) > .5 ? 1. : -1.);
  for (int y = 0; y <= 1; y++) for (int x = 0; x <= 1; x++) {
    vec2 cid = gi + vec2(x, y) * nb; vec4 r = h4(h2(cid) * 911.);
    vec2 at = (cid + .5 + .9 * (r.xy - .5)) * vec2(.07, .042) - vec2(0., .3);
    float rad = min(max(lens(bedZ(at.y)) * (.8 + 1.2 * r.z * r.z), 1.5 / uRes.y), .025), d = length(P - at);
    c += glowLite(H + .6 - .9 * sqrt(fract(r.w * 13.)) - .4 * aw) * (.06 + .16 * (1. - r.z) * (1. - r.z)) * step(r.w, .6)
       * smoothstep(rad, .45 * rad, d) * smoothstep(.12, .05, at.y);
  }
  return c;
}
// ---- out of focus along the foot: a dark lump between the lens and the plane of focus (centre, size)
float lump(vec2 P, vec4 A, float blur) {
  vec2 rel = (P - A.xy) / A.zw;
  return smoothstep(blur, -blur, (length(rel) - 1. - .09 * rel.x * rel.y - .06 * (rel.x * rel.x - rel.y) * fract(A.x * 7.31)) * min(A.z, A.w));
}
// ---- the flames (flame.glsl) on Ember.flame_sites: x, y on the picture, distance, height of the gas (lumps)
const vec4 SITES[6] = vec4[6](vec4(-.034, -.055, 4.35, .34), vec4(-.467, -.042, 4.57, .38), vec4(-.916, -.027, 4.83, .4),
  vec4(.647, -.006, 4.13, .3), vec4(-.129, .02, 7.2, .5), vec4(.909, -.006, 6.31, .46));
// ... and where the three that light the bed stand as lamps (world, Ember.flame_sites + .12 up: bake_shade's uFlame)
const vec3 LAMP[4] = vec3[4](vec3(-.0956, .7753, 4.3412), vec3(-1.3763, .7981, 4.563), vec3(0.), vec3(1.7237, .9243, 4.1225));
// a lamp's light at a point (bake_shade.frag's uFlameLit): on the faces turned to it, falling off fast
float lamp(float k, vec3 q, vec3 n) {
  if (k > 3.5 || k == 2.) return 0.;
  vec3 to = LAMP[int(k)] - q; float d2 = dot(to, to);
  return max(dot(n, to), 0.) * inversesqrt(d2) / (.15 + d2);
}
// a tongue of burning gas over its seam (one or two pockets that wander along it), yellow where thick, orange
// to red where nearly spent; it streams up, sways and tears. Measured in seam heights (a texel: about 1/20)
vec3 flame(vec2 P, vec4 site, float level, float t, float k) {
  float soft = 1.6 * site.z / FOCAL / site.w / uRes.y;
  vec2 q = (P - site.xy) * site.z / FOCAL / site.w;
  float y = q.y, n = vn(vec2(k * 7.3 + t * 2., y * 2.5 - t * 7.)), x = q.x - (n - .5) * .5 * y - .2 * y * y;
  float split = .07 * smoothstep(.45, .7, vn(vec2(k * 3.1, t * .9))) * (1. - y), a = abs(abs(x) - split);
  float wide = .17 * (1. - y) * (.6 + .8 * n) / (site.w / SITES[int(k)].w);
  float fuel = .8 * level * smoothstep(.95, .25, y + .3 * vn(vec2(x * 6. + k + t, y * 3. - t * 8.))) * smoothstep(-.02, .05, y) * smoothstep(wide + soft, max(wide - soft, 0.), a);
  vec3 warm = fuel > .22 ? mix(vec3(1.18, .155, .003) * 2.1, vec3(1.108, .5, .07) * 2.4, smoothstep(.22, .6, fuel)) : mix(vec3(1.218, -.01, 0.) * .9, vec3(1.18, .155, .003) * 2.1, smoothstep(.03, .22, fuel));
  return warm * 1.3 * (1. - exp(-2.4 * fuel * fuel)) / (1. + 4. * lens(site.z) * uRes.y * .05);
}
// ---- smoke: a thread from a smouldering point (Ember.Smoker, air_gas.frag): it leaves in puffs, rises straight a
// little way, then the air bends it and rolls it up (warp: the air's eddies, rising with it); it widens and thins
float smoke(vec2 P, vec2 at, float seed, float t, float wind, vec2 warp) {
  float h0 = P.y - at.y;
  vec2 Q = P + warp * (.1 * smoothstep(.02, .3, h0) + .1 * smoothstep(.2, .55, h0));
  float h = Q.y - at.y, tLeft = t - h / .16;                 // when the smoke here left the wood
  float on = smoothstep(.3, .5, vn(vec2(seed * 7.1, tLeft / 22.))) * smoothstep(1., 6., tLeft);
  float sway = (vn(vec2(seed + .05 * t, h * 4. - t * .64)) - .5) * .14 * smoothstep(0., .35, h) + (.08 + .3 * wind) * h * h * (seed > 3. ? -1. : 1.);
  // two thin strands that part as they climb, each in its own puffs: patches that rise with it, uneven, with gaps
  float x = Q.x - at.x - sway, w = (.003 + .004 * h) / .75, split = (.003 + .045 * h) * sin(tLeft * 2.3 + seed * 4.);
  vec2 puff = smoothstep(.42, .85, vec2(vn(vec2(tLeft * 2.4, seed * 5.3)), vn(vec2(tLeft * 2.6 + 7.7, seed * 1.9))));
  return on * (1. - .75 * min(1., 2. * wind)) * (puff.x * bump((x - split) / w) + .8 * puff.y * bump((x + split) / w)) * smoothstep(0., .02, h) * fall(h / .5);
}
// the curls of the air the sparks rise through: how far across it has carried them at a point
float airBend(vec2 P, float t) { return (vn(vec2(P.x * 2. + 7.3, P.y * 4. - .2 * t)) - .5) * .2 * smoothstep(-.35, .2, P.y); }
vec3 scene(vec2 uv) {
  float t = uTime;
  vec2 P = (uv - .5) * vec2(uAspect, 1.) + vec2(.019 * sin(TAU * mod(t, 540.) / 540.), .012 * sin(TAU * mod(t, 410.) / 410. + 1.));
  vec3 c = vec3(0.);
  float zSurf = 99., fg = 0., albedo = 0.;
  vec3 q3 = vec3(0., 99., 0.), nq = vec3(0.);       // the point seen and its normal, for the flames' light
  if (P.y > .16) weather(vec2(P.x * 5.3, 8.2), t);         // over the bed's top there is only air
  else {
  // what the pixel looks at: the lead log's end face, its round past it, the long log; else the bed
  vec3 rd = rayDir(P), ql, nl, qe = CAM + rd * (dot(EC - CAM, EN) / dot(rd, EN)); float al;
  vec2 lp = vec2(dot(qe - EC, EU), dot(qe - EC, EV)), ea = P - vec2(.551, -.221), eb = vec2(-.11, .087);
  float eye = clamp(.5 - (length(lp) - .56) * FOCAL * uRes.y / depthOf(qe), 0., 1.) * smoothstep(-.455, -.435, P.y + .012 * sin(23. * P.x));      // (its foot is in the bed)
  float along = clamp(dot(ea, eb) / dot(eb, eb), 0., 1.), hull = length(ea - eb * along) - mix(.24, .147, along);
  float round_ = (1. - eye) * clamp(.5 - hull * uRes.y, 0., 1.);
  float logC = (1. - eye - round_) * cylinder(rd, LN, LAX, .5, 5.684, ql, nl, al) * smoothstep(-.36, -.26, ql.y + .05 * vn(ql.xz * 3.));
  float cover = eye + round_ + logC, z = bedZ(P.y), kind = eye > .5 ? 1. : logC > .5 ? 3. : round_ > .5 ? 2. : 0.;
  vec3 q = kind == 1. ? qe : kind == 3. ? ql : kind == 2. ? EC + vec3(.2, .3, 1.) : vec3(P.x * z / FOCAL, 0., z);
  weather(q.xz, t);
  float H = heatAt(q.xz, t, P), aw = away(q.xz);
  zSurf = cover > .5 ? depthOf(q) : P.y < .1 ? z : 99.;
  // ... and its look: the parameters of its charcoal (bake_shade.frag), shaded once for all of them
  vec3 e1 = normalize(vec3(0., 1., 0.) - LAX.y * LAX), e2 = cross(LAX, e1);
  float s = atan(dot(nl, e2), dot(nl, e1)) * .5, r = length(lp), th = atan(lp.y, lp.x) + .7, px = zSurf / FOCAL / uRes.y;
  float row = step(-.36 + .025 * sin(7. * P.x + 1.), P.y), sc = mix(.08, .055, row);
  float n1 = vn(kind == 1. ? lp * 2.6 + 5. : kind == 3. ? vec2(al * 3., s * 6.) + 5. : P * 7. / (sc / .07) + row * 5.);
  float n2 = vn(kind == 1. ? lp * 2.6 + 31. : kind == 3. ? vec2(al, s) * 2.1 + 17. : q.xz * vec2(4., 2.2));
  float n3 = vn(kind == 1. ? lp * 2.2 + 7. : kind == 3. ? vec2(al * 5., s * 9.) : q.xz * vec2(9., 4.5) + 3.);
  float zone = kind == 1. ? .6 + .3 * (vn(lp * .9 + 3.) - .5) : smoothstep(.1, .9, vn(q.xz * .42 + vec2(177., 93.17))), blk = 0., groove = 0.;
  vec3 C = cells(kind == 1. ? vec2(th * 2.069, r * 3.8 + .37) + vec2(1.4, .6) * (vec2(n1, n2) - .5) : P / sc + row * 17., kind == 1. ? 13. : 0.);
  float face = 9., hot = .7, crack = 9., cut = 0., spill = 0., ash = .5, amb = .05, sheen = 0., cFar = .28 + .9 * (zone - .5) + .5 * aw;
  if (kind == 1.) {
    // the lead log's broken end: cells round its burnt-out heart, rows outward; hotter inward and low down, cool at its top
    float wide = smoothstep(.35, .75, n3), wid = .003 + .008 * C.z * C.z + .016 * wide * wide, gape = smoothstep(.004, .022, wid);
    float dl = .5 * (C.y - C.x) * mix(.3, r * .57, .5), heart = 1. - smoothstep(.077, .19, r), bury = smoothstep(.4, -.35, q.y - .1);
    float body = 1.12 + .3 * (zone - .5) - .45 * bury - .5 * smoothstep(-.3, -.52, lp.y) - .15 * (1. - smoothstep(.1, .45, r)) + .35 * smoothstep(.1, .5, lp.y), mottle = fract(C.z * 31.) - .5;
    face = body + .3 * mottle - .45 * heart;
    crack = body - .72 - .6 * (smoothstep(.3, .7, n2) - .5) - .3 * gape + .15 * (1. - gape) - .3 * heart;
    ash = clamp(.35 + .5 * (fract(C.z * 53.) - .5) + .3 * (face - 1.1), 0., 1.) * (1. - heart);
    cut = edgeLine(dl, wid, px); spill = spillOf(max(dl - wid, 0.), gape) * (1. - cut); hot = .45 + .12 * mottle;
    amb = .03 + .25 * bury; sheen = .25 * smoothstep(.49, .56, r); cFar = .28 + .9 * (zone - .5);
    groove = bump(dl / max(wid, px * .7));
  } else if (kind == 3.) {
    // the long log: hot where it sees hot coal (low down, in the nooks), cool on top and away from the heart
    vec3 A = alligator(al, s, px, blk, groove), v = normalize(CAM - ql), m = reflect(-v, nl);
    float facing = clamp(dot(nl, v), 0., 1.), up = nl.y, bury = smoothstep(.4, -.35, ql.y - .1), close = smoothstep(.35, -.05, ql.y), mottle = n1 - .5;
    float body = 1.14 + .55 * (zone - .5) + .62 * aw + .26 * smoothstep(-.3, .9, up) - .42 * bury - .45 * smoothstep(.45, -.3, up) * (1. - aw) - .3 * close;
    face = body + .4 * mottle + .08 * (h1(blk) - .5) + .3 * smoothstep(.45, -.3, up);     // (the faces down there warm less than the cracks)
    crack = body - .18 * smoothstep(-.3, .9, up) - .66 - .5 * (smoothstep(.3, .7, n2) - .5) - .3 * A.y + deepOf(A.y) + .15;
    ash = clamp(.3 + .35 * smoothstep(-.2, .9, up) + .9 * (n3 - .5) + .3 * (face - 1.1) + .3 * (h1(blk + .5) - .5), 0., 1.);
    sheen = (.03 + .55 * pow(1. - facing, 4.)) * smoothstep(-.1, .5, m.z) * smoothstep(-.5, .1, m.y) * (1. - .75 * ash) * .3 * (1. - .8 * aw) * (.3 + .7 * h1(blk + .3));
    cut = A.x * smoothstep(.15, .75, facing); spill = A.z * (1. - A.x); hot = .5 + .12 * mottle;
    amb = (.06 + .5 * (.5 - .5 * up) * bury * (1. - .6 * aw)) * (.4 + 1.2 * h1(blk + .7) * n3); groove *= smoothstep(.0, .3, facing);
  } else if (kind == 2.) {
    sheen = .12 + .3 * smoothstep(-.03, 0., hull); groove = 0.;    // the lead log's round past its end: a dull sheen where it turns away
  } else {
    // the bed in focus: lumps on the deep bed (the front row, then the next), blocks between cracks; between them the deep bed
    float isLump = smoothstep(.62, 1.4, length(q.xz - HEART)) * smoothstep(.06, .16, n1);
    vec4 rr = h4(C.z * 977.);
    float cellLumps = sc * z / FOCAL, wid = (.006 + .02 * rr.y * rr.y) / cellLumps, dl = .5 * (C.y - C.x), pxc = max(lens(z) * z / FOCAL, px) / cellLumps;
    float body = .76 + .46 * (rr.x - .5) + .62 * aw + .5 * (n1 - .5) + .55 * smoothstep(3.2, 2.5, z);    // (the lumps in front of the plane of focus are dark)
    face = mix(.36 + .4 * (n2 - .5) + .45 * (vn(P * 52.) - .5) - .25 * (1. - smoothstep(0., .2, dl)) + .5 * (fract(C.z * 7.7) - .5) + .5 * step(.82, fract(C.z * 3.3)) + .95 * aw,
               body + .2 + .25 * (rr.z - .5), isLump);
    crack = body - .72 - .3 * rr.y + .25 * (1. - rr.y) - .5 * (rr.w - .5) + .6 * (smoothstep(.3, .7, vn(P * 31. + C.z * 7.)) - .5);
    cut = edgeLine(dl, wid, pxc * 1.5) * isLump; spill = .6 * spillOf(max(dl - wid, 0.) * cellLumps, rr.y) * (1. - cut) * isLump;
    ash = (.5 + .5 * (rr.z - .5)) * isLump; amb = .35; hot = mix(.95, .7, isLump);
    groove = bump(dl / max(wid, .7 * pxc)) * isLump;
  }
  c = charcoal(H, face, hot, crack, cut, spill, ash, amb, sheen, cFar, groove);
  // (how much of a flame's light it sends back: pale ash, black char; turned to the flames above and behind or not)
  // the cracks and the edges beside them catch it, the flat faces hardly (and the lead log's end faces away)
  albedo = mix(.034, .3, ash) * (.12 + .88 * clamp(1.5 * spill + cut, 0., 1.)) * step(kind, .5 + 2. * step(2.5, kind));
  q3 = kind == 3. ? ql : CAM + rd * (z / dot(rd, vec3(0., -SP, CP))); nq = kind == 3. ? nl : vec3(0., .93, -.37);
  float hole = .036 * (1. + .3 * sin(3. * th + 1.3) + .18 * sin(7. * th));
  c = mix(c, glowLite(H), smoothstep(hole + px, hole - px, r) * step(.5, kind) * step(kind, 1.5));
  // the bed further back, the lens's haze and discs; it shows past the logs' soft edges too
  vec3 far = P.y > -.27 ? bedFar(P, H, aw) : vec3(0.);
  c = kind == 0. ? mix(c, far, smoothstep(-.26, -.18, P.y)) * (1. - .8 * cover) : mix(P.y > -.2 ? far : gFar * .5, c, cover);
  if (P.y < -.3) {            // dark lumps out of focus along the foot (Ember.build_bed's front rows), nearest first
    fg = lump(P, vec4(1.28, -1.11, .66, .5), .071) + lump(P, vec4(-1.28, -1.02, .65, .52), .06);
    fg = max(fg, max(lump(P, vec4(.70, -.82, .42, .4), .029), lump(P, vec4(-.46, -.62, .26, .3), .019)));
    fg = min(1., max(fg, max(lump(P, vec4(-1.06, -.79, .38, .38), .015), max(lump(P, vec4(1.06, -.7, .32, .3), .01), lump(P, vec4(-.62, -.66, .29, .27), .006)))));
    c = mix(c, vec3(.0035, .0012, .0009) + gFar * .03 * smoothstep(-.5, -.3, P.y), fg);
    zSurf = mix(zSurf, 2., step(.5, fg));
  }
  }
  // the flames (Ember.fire): the two latest of the seams lit one after another (A, B), a few seconds
  // each, and in a roar the four near ones. The same for every pixel; the nearest lit one is drawn,
  // and sites 0, 1, 3 light the coals round them (final.frag's uFlameLit: orange, falling off fast)
  float n0 = floor((t - 3.5) / 5.5), ft = mod(t, 512.), roar = t - gRoarT;
  float blown = 1. + .35 * min(gAir.z / .5, 1.) + .25 * smoothstep(0., 1., roar) * smoothstep(9., 5., roar);
  float flicker = (.85 + .15 * sin(31. * mod(t, TAU)) * sin(17.3 * mod(t, TAU) + 1.)) * smoothstep(511.5, 509., ft) * smoothstep(0., .3, ft);
  vec4 rA = h4(n0 * 2.9 + 11.), rB = h4((n0 - 1.) * 2.9 + 11.);
  vec4 T0 = vec4(3.5 + 5.5 * n0 + 2. * rA.x, 2.5 + 3.5 * rA.y, 3.5 + 5.5 * (n0 - 1.) + 2. * rB.x, 2.5 + 3.5 * rB.y);
  vec2 lAB = vec2(step(0., n0), step(1., n0)) * smoothstep(T0.xz, T0.xz + .15, vec2(t)) * smoothstep(T0.xz + T0.yw + .4, T0.xz + T0.yw, vec2(t)) * flicker;
  vec2 kAB = floor(vec2(rA.z, rB.z) * 5.95);
  vec4 sA = SITES[int(kAB.x)], sB = SITES[int(kAB.y)], site = sA;
  float level = lAB.x, fi = kAB.x;
  if (lAB.y > 0. && (level <= 0. || abs(P.x - sB.x) < abs(P.x - sA.x))) { site = sB; level = lAB.y; fi = kAB.y; }
  float light = lAB.x * sA.w * lamp(kAB.x, q3, nq) + lAB.y * sB.w * lamp(kAB.y, q3, nq);
  if (roar > 0. && roar < 12.) for (int k = 0; k < 4; k++) {
    float fk = float(k), T1 = gRoarT + .3 + 1.6 * h1(fk + gRoarT), life = 3. + 3. * h1(fk * 3.1 + gRoarT);
    float l = smoothstep(T1, T1 + .15, t) * smoothstep(T1 + life + .4, T1 + life, t) * flicker;
    vec4 si = SITES[k];
    light += l * si.w * lamp(fk, q3, nq);
    if (l > 0. && (level <= 0. || abs(P.x - si.x) < abs(P.x - site.x))) { site = si; level = l; fi = fk; }
  }
  c += vec3(1.08, .5, .1) * .5 * blown * albedo * light * (1. - fg);      // (.15 FLAME_LIGHT x height / .3)
  site.w *= blown;
  if (level > 0. && abs(P.x - site.x) < .1 && P.y > site.y - .02 && P.y < site.y + .2) c += flame(P, site, level, ft, fi) * step(site.z - .2, zSurf);
  // the smoke of the two nearest smouldering points, lit by the bed below: seen against the dark, hardly against the glowing bed
  bool left = P.x < .1;
  vec2 air = vec2(P.x, P.y - .16 * t) * 13., warp = vec2(vn(air + vec2(0., .4 * t)), vn(air + vec2(17.3 - .4 * t, 5.1))) - .5;
  if (P.y > -.06) {
    float wind = gAir.z, sm = smoke(P, left ? vec2(-.698, -.034) : vec2(.455, .005), left ? 1.3 : 3.7, t, wind, warp)
                         + smoke(P, left ? vec2(-.256, -.048) : vec2(.669, -.007), left ? 2.1 : 4.9, t, wind, warp);
    c += vec3(.12, .007, 0.) * 2.5 * sm / (1. + 2.5 * sm) * (1. - .85 * smoothstep(.12, 0., P.y) * (1. - fg));
  }
  // sparks (spark.comp), small and few: only the nearest is lit, its light (spark.vert's share) spread over a few
  // texels. Flecks rise from the hot places with the air as far as they last: each lane of the picture lets one go
  // on its own beat (the dice say which fly: a few with the air still, a storm in a roar), the lanes bent by the
  // air; only the fleck born nearest the moment that puts it at this height can be near, and it keeps to its lane
  vec4 best = vec4(9., 0., 0., 0.);                 // how far (in its radius), heat, light, hidden
  float slant = .7 * (vn(vec2(P.x * 1.3 + 3.1, .07 * t)) - .5) + .7 * gLean;
  float lane = (P.x - airBend(P, t) - slant * max(P.y + .3, 0.)) / .05, col = floor(lane);
  vec4 cr = h4(col + .5);
  float v = .09 + .2 * cr.x, y0 = -.33 + .2 * cr.y, D = .25 + .25 * cr.z, slow = .006 * cr.w, rise = max(P.y - y0, 0.);
  float n = floor((t - 2. * rise / (v + sqrt(max(v * v - 4. * slow * rise, 1e-6)))) / D), tb = (n + .5) * D, age = t - tb;
  vec4 rk = h4(n * 13.1 + col * 7.7);
  float life = 2.2 + 7.5 * rk.x * rk.x, yf = y0 + v * age - slow * age * age;      // (the air bends it where it is, so it stays round)
  vec2 at = vec2((col + .5 + .2 * (rk.y - .5) + .1 * sin(age * (1.3 + rk.w) + TAU * rk.y) * min(age, 1.)) * .05 + airBend(vec2(P.x, yf), t)
                 + slant * max(yf + .3, 0.) - P.x, yf - P.y);
  float on = step(0., age) * smoothstep(life, life - .3, age) * smoothstep(0., .2, age) * step(fract(rk.z * 13.7), smoothstep(0., 3.2, tb))
           * smoothstep(0., .02, v - 2. * slow * age) * step(fract(rk.w * 17.3) * 3.5, lively(tb) * mix(.25, 1., smoothstep(-.6, .5, -abs(P.x - .1))) * .75);
  if (on > 0.) best = vec4(length(at) * uRes.y / 1.1, 1.05 + .25 * rk.z - age * .9 / (life * (.75 + .5 * rk.w)), (.45 + .75 * rk.w * rk.w) * on, step(zSurf + .1, bedZ(y0) - .15));
  // ... the pocket that popped last, and in a roar the pockets of the hollow again and again: a fountain
  float pk = floor(t / 3.4);
  vec4 p = popAt(pk, rk);
  pop(P, vec3(p.xy, p.w), t - p.z, pk * 9.1, (6. + 6. * fract(rk.w * 7.1)) * min(lively(p.z), 2.) * step(0., p.z), (pk + 1.) * 3.4 - p.z - .1,
      rk.x < .5 ? 0. : rk.x < .78 ? .2 : -.22, rk.x < .78 ? 1. : 1.3, zSurf, best);
  for (int j = 0; j < 4 && roar > 0. && roar < 8.; j++) {
    float rj = floor(roar / .3) - float(j), at = rj * .3 + .2 * h1(rj + gRoarT);
    vec4 rk = h4(rj * 3.1 + gRoarT);
    pop(P, vec3(.12 + .3 * rk.x, -.44 + .06 * rk.y, 3.9), roar - at, rj * 7.7 + gRoarT, 12. * smoothstep(5., 3.5, at) * step(0., rj), 9., .14 * (rk.z - .5), 1.4, zSurf, best);
  }
  float bell = max(1. - best.x * best.x * .4, 0.);
  c += glowLite(best.y) * best.z * (1. - best.w) * bell * bell * .1 * smoothstep(-.3, .1, best.y);
  // now and then one comes up off the dark coals right under the lens: far out of focus, a wide soft disc
  for (int k = 0; k < 2; k++) {
    float tk = t + float(k) * 2.9, dk = floor(tk / 5.8) + float(k) * 71., da = tk - floor(tk / 5.8) * 5.8 - 1.2 * h1(dk), drad = .025 + .045 * h1(dk + .7);
    c += glowLite(1. - .08 * da) * .0007 / drad * smoothstep(drad, .45 * drad, length(P - vec2(2.2 * (h1(dk + .3) - .5), -.6 + .35 * da)))
       * smoothstep(0., 1., da) * smoothstep(4.4, 3., da) * step(da, t);
  }
  return c;
}
`,
});
