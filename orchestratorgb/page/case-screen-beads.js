/**
 * beads at its lowest settings: the drawn monitor's copy of the screen saver's room of rain
 * (orchestratorgb/themes/beads/screensaver), one stateless picture for case-screen.js.
 *
 * Ported, with the real numbers (layout.py, __init__.py, pose.comp, shade.frag, rings.frag, glow.vert):
 * the room (ceiling 0.52, pool -0.62, the lens, the eye's 5 degree tilt and slow drift); drips standing
 * 1.5 to 6 deep across the width, thinner far away, each with its own size, round and colour; a round:
 * the old thread springs back, a round-tipped finger comes out of the dark and fattens, sags into a pear
 * whose neck thins and lets the bead go; the bead falls (gravity 0.085) and sinks; the pool answers with
 * a column; the rows of small pearls coming down in pairs, the bigger catching the smaller and the two
 * closing into one that gathers speed; the fade (green and cyan overhead, blue, violet, pink at the pool)
 * hung from each body's height; the dark under the ceiling; the pool's mirror, its slow swell, its rings,
 * crowns and the pink a landing leaves; the far end dimmer. Every drip's life is a closed function of
 * the clock and its own number.
 *
 * Dropped (at this setting): the ray tracing. A body's light is drawn from where on it a pixel falls
 * (its own light at the rim, the lamps' boxes mirrored on its front, the light from behind gathered low
 * and high in it); no bead is seen through or in another; a pixel takes the nearest body of each drip,
 * and the glow on top is a thin halo round each; what the pool mirrors is lit without the lamps' glints.
 * A bead keeps its drip's size every round and does not wobble or flatten; a row of pearls repeats its
 * pairs; the pearls a snapped thread leaves, the pearl a great bead's column throws, the lens spot, the
 * ceiling's ghost mirror and the lamps' sway are gone, and about a quarter of the drips (here ~90, one
 * per cell of a grid in each of five slabs of depth). The curves of a round are cheap stand-ins within a
 * few hundredths of the real ones. Ripples finer than this picture can hold are drawn coarser: a ring
 * keeps its size and pace with crests WAVE times longer, and the many old rings are one soft ripple that
 * tears the mirror into streaks.
 *
 * Cost: software drawing (the preview's guard) runs both sides of most branches, so the work is shaped
 * as loops the pixels' own data end: a walk over only the cells whose drip can reach the pixel, a cheap
 * height test before a drip is drawn, and the lighting done once per ray at the end.
 */

// The theme's fade (themes/beads/screensaver/__init__.py FADE), read as Display-P3, joined in Oklab: linear P3.
const FADE = [[0.00, [30, 255, 130]], [0.10, [0, 224, 255]], [0.45, [34, 51, 230]], [0.75, [138, 34, 224]], [1.00, [255, 20, 147]]];
const decode = v => (v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
const oklab = ([r, g, b]) => {
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b), m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b),
    s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  return [0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s, 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s, 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s];
};
const fromOklab = ([L, a, b]) => {
  const l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3, m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3, s = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3;
  return [4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s, -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s];
};
function fadeTable(n) {
  const stops = FADE.map(([t, rgb]) => [t, oklab(rgb.map(decode))]), rows = [];
  for (let i = 0; i < n; i++) {
    const t = i / (n - 1), j = Math.max(1, stops.findIndex(([t1]) => t <= t1)), [t0, c0] = stops[j - 1], [t1, c1] = stops[j];
    rows.push(`vec3(${fromOklab(c0.map((v, k) => v + (c1[k] - v) * (t - t0) / (t1 - t0))).map(v => Math.max(v, 0).toFixed(5)).join(', ')})`);
  }
  return rows.join(',\n  ');
}

const GLSL = `
// Lengths are picture heights (layout.py). The eye looks along +z, a little down; +y is up.
const float Y_CEIL = 0.52, Y_POOL = -0.62, H = 1.14, FOCAL = 1.6, PC = 0.9961947, PS = 0.0871557;
const float Z0 = 1.5, Z1 = 6.0, DZ = 0.9, JZ = 0.24, CW = 0.28;   // drips stand Z0..Z1 deep: NL slabs JZ either side of their middles, one drip in each cell CW wide
const int NL = 5;
const float GRAV = 0.085, T_NECK = 6.5, TAU = 6.2831853;
const float WAVE = 2.2;                 // a ring's crests are this many times further apart than the real ones
const vec3 FADE[33] = vec3[33](
  ${fadeTable(33)});

uint pcg(uint v) { uint s = v * 747796405u + 2891336453u; uint w = ((s >> ((s >> 28u) + 4u)) ^ s) * 277803737u; return (w >> 22u) ^ w; }
vec4 bytes(uint h) { return vec4(uvec4(h, h >> 8u, h >> 16u, h >> 24u) & 255u) * (1.0 / 255.0); }
float sq(float x) { return x * x; }
float ease(float x) { x = clamp(x, 0.0, 1.0); return x * x * x * (x * (6.0 * x - 15.0) + 10.0); }
float ex(float x) { x = max(x, 0.0); return 1.0 / (1.0 + x * (1.0 + x * (0.5 + x * 0.16667))); }   // exp(-x) for x >= 0, near enough
vec3 fade(float h) { h = clamp(h, 0.0, 1.0) * 32.0; int i = min(int(h), 31); return mix(FADE[i], FADE[i + 1], h - float(i)); }
// right under the ceiling it is dark: a drop comes out of the dark; and nothing shows under the pool
float dark(float y) { float a = smoothstep(0.02, 0.15, Y_CEIL - y); return a * a * a * smoothstep(0.0, 0.012, y - Y_POOL); }

// ---- the drips: slab k, cell i. Where it stands, its bead, its round, where in it the clock starts, its colour
struct Drip { float x, z, r, P, t0, own; bool str; uint seed; vec4 v; };
bool drip(int k, int i, out Drip d) {
  uint s = uint(k + 64) * 0x9E3779B9u + uint(i + 4096) * 0x85EBCA6Bu + 0x2545F491u;   // (never a negative number made unsigned)
  s ^= s >> 16u; s *= 0x7FEB352Du; s ^= s >> 15u; s *= 0x846CA68Bu; s ^= s >> 16u;
  vec4 a = bytes(s);
  d.x = CW * (float(i) + fract(float(k) * 0.618034) + 0.2 + 0.6 * a.x);
  d.z = Z0 + DZ * (float(k) + 0.5) + JZ * (2.0 * a.y - 1.0);
  d.r = 0.88 * (0.045 + 0.075 * a.z * sqrt(a.z));       // (its bead: the real one is 0.76 to 1 of the drip's greatest, each round)
  d.str = ((s * 0x2C1B3C6Du) >> 22) < 307u;             // a share of them let go rows of small pearls instead of beads
  d.seed = s;
  float thin = Z0 + 0.42 * (Z1 - Z0);                   // (far away they stand thinner)
  return abs(d.x) <= 0.8 * d.z + 0.25 && a.w >= 0.6 * max(d.z - thin, 0.0) / (Z1 - thin);
}
void more(inout Drip d) {
  vec4 b = bytes(pcg(d.seed ^ 0x5BD1E995u));
  d.P = d.str ? 26.0 + 14.0 * b.y : 17.0 + 19.0 * b.y;
  d.t0 = d.P * b.z;
  d.own = 0.24 * (b.w - 0.5);
  d.v = bytes(pcg(d.seed + 0x68E31DA4u));
}
// the bead's fall (pose.comp): its tip at the snap, its pace then, seconds to the pool
vec3 fallOf(float r) {
  float lmax = 0.9 * r + 0.09, tip = Y_CEIL - 3.15 * r - lmax, v0 = 0.51327 * lmax;
  return vec3(tip, v0, (sqrt(v0 * v0 + 2.0 * GRAV * (tip - Y_POOL)) - v0) / GRAV);
}
// A row of pearls: three pairs a third of a round apart. In each a small pearl, and a bigger one that comes down faster and
// catches it up; the two close into one, which gathers speed and goes into the pool. Nothing joins them. (Here the three pairs of
// a row are alike.) s: the small one's size, the big one's, the one they make, the big one's share of its weight; m: when they
// meet, when it lands, their paces; n: when the big one sets out, their distance as they meet, the one pearl's middle and pace
// then; the pace it gathers
float rowOf(Drip d, out vec4 s, out vec4 m, out vec4 n) {
  float ra = d.r * (0.26 + 0.14 * d.v.x), rb = d.r * (0.40 + 0.20 * d.v.y), rm = rb * (1.0 + sq(ra / rb) * (ra / rb) * 0.29), wb = sq(rb / rm) * (rb / rm);
  float touch = d.P * (0.42 + 0.13 * d.v.z), land = d.P * (0.80 + 0.12 * d.v.w), deep = H * (0.28 + 0.17 * fract(d.v.z + d.v.w)), va = deep / touch;
  float vb = va * (1.7 + 0.5 * fract(3.0 * d.v.x + d.v.y)), D0 = (ra + rb) / 0.8, vg = mix(va, vb, wb), y0 = Y_CEIL - deep + D0 * wb, span = land - touch;
  s = vec4(ra, rb, rm, wb); m = vec4(touch, land, va, vb); n = vec4((touch * (vb - va) + D0) / vb, D0, y0, vg);
  return vg + max(y0 - rm - Y_POOL - vg * span, 0.0) / (span - 0.7);
}
// pair j at age aj: the lower one's middle and size, the upper one's; near: how far they hang their colours from one place
vec4 pairNow(vec4 s, vec4 m, vec4 n, float vm, float aj, out float near) {
  float t = aj - m.x;
  near = 1.0;
  if (t < 0.0) {
    float y1 = Y_CEIL - m.z * aj, y2 = aj > n.x ? Y_CEIL - m.w * (aj - n.x) : 9.0;
    near = smoothstep(2.5 * n.y, 1.25 * n.y, y2 - y1);
    return vec4(y1, s.x, y2, s.y);
  }
  float ym = n.z - n.w * t - (vm - n.w) * (t - 0.7 * (1.0 - ex(t / 0.7))), u = max(aj - m.y, 0.0) * vm / (2.4 * s.z);
  ym = aj > m.y ? Y_POOL + s.z - 2.4 * s.z * u / (1.0 + u) : ym;
  // (the points meet, the waist opens and the small one is drawn up into the big one)
  float o = ease((t - 0.3) / 0.4), D = n.y * (1.0 - ease(t / 0.7));
  return vec4(ym - D * s.w, s.x * (1.0 - o), ym + D * (1.0 - s.w), mix(s.y, s.z, o));
}

// Whether drip d has anything near height y now (cheap: where its bodies are, not their shapes)
bool near(Drip d, float T, float y, float px) {
  float a = mod(T + d.t0, d.P), r = d.r, m = 3.0 * px;
  bool hit = false;
  if (d.str) {
    vec4 s, w, n;
    float vm = rowOf(d, s, w, n), nr;
    for (int j = 0; j < 3; j++) {
      vec4 b = pairNow(s, w, n, vm, mod(a + float(j) * d.P / 3.0, d.P), nr);
      hit = hit || (y > min(b.x - b.y, b.z - b.w) - m && y < max(b.x + b.y, min(b.z + b.w, Y_CEIL)) + m);
    }
  } else {
    vec3 fl = fallOf(r);
    float tau = a - fl.z, yb = tau < 0.0 ? fl.x + r - a * (fl.y + 0.5 * GRAV * a) : Y_POOL;
    // (the hanging drop's tip now: the finger's, or the pear's as its neck draws out)
    float q = (a - (d.P - T_NECK)) / T_NECK, lmax = 0.9 * r + 0.09, w = 1.0 - min(a / 0.9, 1.0), tip = q <= 0.0
      ? Y_CEIL - 0.1 - 1.6 * r - lmax * w * w * w : Y_CEIL - mix(0.1 + 0.6 * r, 0.9 * r, ease(2.0 * q)) - lmax * q * q * (0.4 + 0.6 * q) - 1.25 * r * q * sqrt(2.0 - q * q) - r;
    hit = y > tip - m || abs(y - yb) < 1.7 * r + m || (tau > 0.7 && tau < 2.6 && y < Y_POOL + 2.6 * r + m);
  }
  return hit;
}

// What of drip d is at (dx, y) of its upright plane: the nearest of its bodies. Returns how much of the pixel it covers, and what
// its light needs: A = where on the body (its normal's x, y), the depth of liquid there, its place on the fade; B = a pixel in its
// radii, how much of its own light it has
#define TAKE(s, f, h) if ((s) < best) { best = (s); fr = f; hc = h; }
float body(Drip d, float T, float dx, float y, float px, out vec4 A, out vec4 B, out vec2 glow) {
  float best = 1e9, a = mod(T + d.t0, d.P), r = d.r;
  vec4 fr = vec4(0.0, 1.0, 1.0, 0.0);                   // the nearest body: its middle's height, half-width, half-height, a stem's half-width (0: none)
  vec4 hc = vec4(0.0, 1.0, 0.0, 1.0);                   // its colour's middle and stretch, how much of it shows, how much of its own light
  // ---- a drip
  if (!d.str) {
    // the bead that let go falls and goes into the pool
    vec3 fl = fallOf(r);
    float tau = a - fl.z, x = max(tau, 0.0) * (fl.y + GRAV * fl.z) / (2.4 * r), re = max(r, 0.8 * px);
    float yb = tau < 0.0 ? fl.x + r - a * (fl.y + 0.5 * GRAV * a) : Y_POOL + r - 2.4 * r * x / (1.0 + x);
    TAKE(length(vec2(dx, y - yb)) - re, vec4(yb, re, re, 0.0), vec4(yb, r, sq(r / re), 1.0))
    // ... the pool answers with a column
    // (a round head on a neck that flares into the pool), and under a great bead it stands taller
    float ph = (tau - 0.7) / 1.9, Rb = max(0.3 * r, 0.8 * px), yh = Y_POOL + (r >= 0.06 ? 2.1 : 1.2) * r * 4.0 * ph * (1.0 - ph) - Rb;
    float foot = sq(max(1.0 - (y - Y_POOL) / (0.5 * r), 0.0)), wf = Rb + 0.43 * r * foot;
    if (ph > 0.0 && ph < 1.0 && yh > Y_POOL - Rb) TAKE(y > yh ? length(vec2(dx, y - yh)) - Rb : abs(dx) - wf, vec4(yh, Rb, y > yh ? Rb : 0.6 * sqrt(foot), y > yh ? 0.0 : wf), vec4(yh, Rb, 1.0, 1.0))
    // ... and overhead the next one gathers: the stub of the old thread springs back, a round-tipped finger comes down out of the
    // dark and fattens; in the last seconds its tip sags into a pear, and its neck thins to a thread and snaps
    float q = (a - (d.P - T_NECK)) / T_NECK, lmax = 0.9 * r + 0.09, w = 1.0 - min(a / 0.9, 1.0), R, ws, yc, yf, fk;
    if (q <= 0.0) {
      w = 1.0 - w * w * w;
      float e = ease(a / 2.5);
      R = r * (0.42 + 0.58 * sqrt(a / (d.P - T_NECK))) * max(w, 0.02); fk = mix(1.6, 0.35, e);
      yc = Y_CEIL - mix(0.9 * r, 0.1 + 0.6 * R, e) - lmax * (1.0 - w); ws = R; yf = yc;
    } else {
      float fh = mix(0.1 + 0.6 * r, 0.9 * r, ease(2.0 * q));
      R = r; ws = (1.0 - q * q) * r; fk = mix(0.35, 1.6, ease(2.0 * q)); yf = Y_CEIL - fh;
      yc = yf - lmax * q * q * (0.4 + 0.6 * q) - 1.25 * r * q * sqrt(2.0 - q * q);
    }
    ws = min(sqrt(ws * ws + fk * sq(max(y - yf, 0.0))), 1.25 * R);   // (the flare into the dark over it)
    float cap = length(vec2(dx, y - yc)) - R, stem = y > yc ? abs(dx) - ws : 1e9;
    ws = max(ws, 1e-5);
    TAKE(min(cap, stem), vec4(yc, R, stem < cap ? -min(fk * max(y - yf, 0.0) / ws, 0.9) : R, stem < cap ? ws : 0.0), vec4(yc, r, stem < cap ? smoothstep(0.45, 1.25, ws / px) : 1.0,
         1.0 - 0.9 * max(smoothstep(0.8, 2.2, (y - yc) / R), smoothstep(0.06, 0.018, Y_CEIL - y))))   // (its root is deep, not a lamp)
  }
  // ---- a row of pearls: three pairs a third of a round apart; in each a small pearl, and a bigger one that comes down faster and
  // catches it up; the two close into one, which gathers speed and goes into the pool. Nothing joins them.
  vec4 s, w, n;
  float vm = 0.0;
  if (d.str) vm = rowOf(d, s, w, n);
  for (int j = 0; j < (d.str ? 3 : 0); j++) {
    float nr;
    vec4 b = pairNow(s, w, n, vm, mod(a + float(j) * d.P / 3.0, d.P), nr);
    float c1 = mix(s.x, 1.6 * s.z, nr), c2 = mix(s.y, 1.6 * s.z, nr), e1 = max(b.y, 0.8 * px), e2 = max(b.w, 0.8 * px);
    TAKE(length(vec2(dx, y - b.x)) - e1, vec4(b.x, e1, e1, 0.0), vec4(b.x + nr * (b.z - b.x) * s.w, c1, sq(b.y / e1), 1.0))
    TAKE(length(vec2(dx, y - b.z)) - e2, vec4(b.z, e2, e2, 0.0), vec4(b.z - nr * (b.z - b.x) * (1.0 - s.w), c2, sq(b.w / e2), 1.0))
  }
  // ---- what its light needs
  vec2 u = fr.w > 0.0 ? vec2(dx / fr.w, fr.z) : vec2(dx / fr.y, (y - fr.x) / fr.z);   // (a stem or neck: its normal tilts as it flares)
  u /= max(length(u), 1.0);
  float c = sqrt(max(1.0 - dot(u, u), 0.0));
  float h0 = d.own + mix(0.16, 0.90, clamp((Y_CEIL - hc.x) / H, 0.0, 1.0));
  A = vec4(u, 2.0 * c * (fr.w > 0.0 ? fr.w / fr.y : 1.0), h0 - 0.32 * clamp((y - hc.x) / hc.y, -1.5, 2.4));
  B = vec4(px / (fr.w > 0.0 ? fr.y : min(fr.y, fr.z)), hc.w, 0.0, 0.0);
  float cover = clamp(0.5 - best / (1.25 * px), 0.0, 1.0) * hc.z * dark(y);
  glow = vec2((hc.z * dark(y) - cover) * smoothstep(2.5 * px, 0.0, best), h0);   // (the soft glow round lit liquid, in its own colour)
  return cover;
}

// ---- the pool (rings.frag, glow.frag): a landing's rings and crown as the slope they give it, and the pink it leaves ----------
// one landing, since seconds ago, of a body r big and v fast, rho away: the slope (outward) and the pink. Behind a front that runs
// out at 0.15 come crests, each lower than the one before; they grow longer and lower as they run. A ripple too fine for this
// picture's rows is not drawn, only (as in the real one) faded: here crests are drawn WAVE times longer so the near ones show.
vec2 landing(float rho, float since, float r, float v, float row) {
  float life = 12.0 * clamp(r / 0.05, 0.55, 1.0), s = 0.0, pink = 0.0;
  if (since > 0.0 && since < life) {
    float wave = WAVE * 0.04 * (0.5 + 0.5 * r / 0.06) * (1.0 + 0.22 * since), front = 0.15 * since + r, x = (front - rho) / wave;
    if (x > 0.0 && wave > 2.5 * row) {                  // (crests only where this picture has rows enough for them)
      float e3 = ex(3.0 * x), e5 = ex(0.45 * x), sn = sin(TAU * x), cs = cos(TAU * x);
      s = -0.55 * min(r / 0.05, 1.3) * ex(since / 4.5) * smoothstep(life, life - 3.0, since) * min(since / 0.12, 1.0) / sqrt(1.0 + front / 0.10)
          * smoothstep(2.5, 5.0, wave / row) * (cs * (1.0 - e3) * e5 + sn * (3.0 * e3 * e5 - 0.45 * (1.0 - e3) * e5) / TAU);
    }
    if (since < 2.5) {
      // the crown: where the body went in, the pool's rim stands up for a moment and runs out fast, one steep crest
      float wide = max(0.3 * r, 1.5 * row), cy = (rho - r - 0.3 * since) / wide;
      s -= 1.4 * min(since / 0.08, 1.0) * ex(since / 0.55) * min(v / 0.3, 1.2) * ex(cy * cy) * cy;
    }
    float radius = r * (1.2 + 1.5 * sqrt(since)), k = sq(rho / radius);
    pink = 0.9 * min(since / 0.4, 1.0) * ex(since / 2.6) * smoothstep(10.0, 8.0, since) * sq(r / radius) * min(r / 0.05, 1.5) / (1.0 + k * (2.2 + 2.42 * k));
  }
  return vec2(s, pink);
}
// the pool at P: the slope the landings near it give it (xy), and the pink they leave (returned)
vec3 poolAt(vec2 P, float T, float row, out vec2 slope) {
  vec3 light = vec3(0.0);
  slope = vec2(0.0);
  float rmax = mix(0.5, 0.3, smoothstep(2.2, 3.2, P.y));   // (the near pool shows its rings out to where they fade; further off only the pink counts)
  int k = int(floor((P.y - rmax - JZ - Z0) / DZ - 0.5)), kEnd = int(ceil((P.y + rmax + JZ - Z0) / DZ - 0.5)), c = 1, chi = 0;
  // (Loops have constant bounds. Here: the slabs within rmax + JZ of the point are fewer than 2 (rmax + JZ) / DZ + 1 = 2.64, so
  // two; in each the cells within rmax number at most floor(2 rmax / CW + 1.6) = 5; and one step goes past the last: 11.)
  for (int pw = 0; pw < 11; pw++) {
    if (k >= kEnd) break;
    // walk on to the next drip whose landings reach this point of the pool: in the slabs about it, every cell within reach
    Drip d;
    bool on = false;
    float rho = 0.0;
    for (int pc = 0; pc < 11; pc++) {
      if (on || k >= kEnd) break;
      if (c > chi) {
        k++;
        float off = fract(float(k) * 0.618034);
        c = int(ceil((P.x - rmax) / CW - off - 0.8)); chi = int(floor((P.x + rmax) / CW - off - 0.2));
      }
      on = drip(k, c, d) && c <= chi && k >= 0 && k < min(kEnd, NL);
      c++;
      rho = length(P - vec2(d.x, d.z)); on = on && rho < rmax;
    }
    if (!on) break;
    more(d);
    float a = mod(T + d.t0, d.P), l = 0.0, pink = 0.0;
    // its landings: a bead's once a round, a row's pairs' three times
    vec4 s = vec4(0.0, 0.0, d.r, 0.0), m = vec4(0.0), n;
    float vm = 0.0;
    if (d.str) vm = rowOf(d, s, m, n);
    else { vec3 fl = fallOf(d.r); m.y = fl.z; vm = fl.y + GRAV * fl.z; }
    for (int j = 0; j < (d.str ? 3 : 1); j++) {
      float aj = mod(a + float(j) * d.P / 3.0, d.P);
      vec2 lj = landing(rho, aj > m.y ? aj - m.y : aj + d.P - m.y, s.z, vm, row);
      l += lj.x;
      pink += j == 0 ? lj.y : 0.0;                      // (a row of pearls leaves its pink from one pair)
    }
    float edge = smoothstep(rmax, 0.6 * rmax, rho);
    slope += l * edge * (P - vec2(d.x, d.z)) / max(rho, 1e-4);
    light += mix(FADE[27], FADE[32], clamp((d.own + 0.12) / 0.14, 0.0, 1.0)) * (pink * edge);
  }
  return light;
}
// The lamps a ray off the pool can find (__init__.py studio(), held still): the long box up behind, the one straight above, the
// kicker behind on the left, and the bare lamp up behind taken wider on the ripples (and so much dimmer). A still pool finds none.
float softBox(vec3 r, vec3 c, vec3 u, vec3 w, vec2 size, float soft, float fall) {
  vec2 q = vec2(dot(r, u), dot(r, w)) / (max(dot(r, c), 0.03) * size);
  float e = dot(q, q);
  return step(0.03, dot(r, c)) * smoothstep(1.0 + soft, 1.0 - soft, sqrt(e)) * (1.0 - fall * min(e, 1.0));
}
float studio(vec3 r) {
  return 4.5 * softBox(r, vec3(0.0, 0.6816, 0.7317), vec3(1.0, 0.0, 0.0), vec3(0.0, 0.7317, -0.6816), vec2(1.3, 0.20), 0.5, 0.5)
       + 2.5 * softBox(r, vec3(0.0, 0.9929, 0.1191), vec3(1.0, 0.0, 0.0), vec3(0.0, 0.1191, -0.9929), vec2(0.5), 0.8, 0.6)
       + 3.2 * softBox(r, vec3(-0.8815, 0.1402, 0.4508), vec3(0.4553, 0.0, 0.8903), vec3(0.1249, 0.9901, -0.0639), vec2(0.08, 0.80), 0.5, 0.3)
       + 2.4 * smoothstep(0.9722, 0.9848, dot(r, vec3(-0.3498, 0.5197, 0.7795)));
}

// ---- how a glassy body takes the light (shade.frag, at the lowest setting): v the ray that sees it ---------------------------
float lobe(vec2 q, vec2 size) { q /= size; float k = max(1.0 - 0.25 * dot(q, q), 0.0); k *= k; return k * k; }
vec3 glass(vec4 A, vec4 B, vec3 v, float lamps) {
  float c = sqrt(max(1.0 - dot(A.xy, A.xy), 0.0)), L = A.z, pr = B.x, m = 1.0 - max(c, sqrt(min(5.0 * pr, 1.0))), f = 0.035 + 0.965 * m * m * m * m * m;
  vec3 n = vec3(A.xy, -c), P = fade(A.w), pure = P / max(max(P.r, P.g), max(P.b, 1e-4));
  vec3 tint = mix(vec3(1.0), pure, 0.85 * (1.0 - exp(-L / 0.7))) * exp(-L / 9.0) * sq(1.0 - f);
  // (a bead bends the light from behind by up to about 90 degrees: the more, the nearer its rim; so where in it the long box up
  // behind, and the bar under the pool, are seen depends on how steeply it is looked at)
  float e = v.y * (1.0 + 0.1667 * v.y * v.y), low = clamp(1.0 - 0.5 * ex((0.401 - e) / 0.394), 0.3, 0.97), high = clamp(1.0 - 0.5 * ex((0.175 + e) / 0.394), 0.3, 0.97);
  float w = max(0.1, 1.5 * pr), g = max(0.03, pr), sw = max(0.04, pr);   // (taken wider than a pixel, a light keeps its sum: it dims)
  vec2 q = n.xy + 0.5 * v.xy;                           // (the lamps' mirror images move as the ray tilts)
  float k = max(dot(n, vec3(0.4887, -0.5864, -0.4531)), 0.0), k2 = k * k, k4 = k2 * k2, k16 = sq(k4 * k4);
  return P * ((0.07 + 0.5 * exp(-L / 0.6)) * B.y * (1.0 - f))                                         // its own light: luminous where thin
    + tint * (0.1 / w) * (3.0 * exp(-sq((n.y + low) / w)) * (1.0 - 0.6 * n.x * n.x) + 0.8 * exp(-sq((n.y - high) / (3.0 * w))))   // the room upside down in it
    + mix(pure, vec3(1.0), 0.3) * (1.6 * k16 * k4 * k2 * smoothstep(0.0, 0.35, c))
    + mix(pure, vec3(1.0), 0.1) * (0.5 * sq(1.0 - c) * (1.0 - c))                                       // its rim, lit by the room round it
    + lamps * f * (34.0 * lobe(q - vec2(-0.23, 0.33), vec2(0.24, 0.14)) + 14.0 * (0.04 / sw) * lobe(q - vec2(0.50, 0.07), vec2(sw, 0.42))
         + 150.0 * sq(0.03 / g) * lobe(q - vec2(0.16, 0.29), vec2(g)));
}

vec3 fromP3(vec3 c) { return mat3(1.2249, -0.0420, -0.0197, -0.2247, 1.0419, -0.0786, 0.0, 0.0, 1.0979) * c; }

vec3 scene(vec2 uv) {
  float T = uTime;
  vec2 p = (uv - 0.5) * vec2(uAspect, 1.0);
  // the eye drifts, slowly and never the same way twice
  vec3 cam = vec3(0.30 * sin(0.031 * T) + 0.12 * sin(0.0173 * T + 1.3), 0.03 * sin(0.023 * T + 0.7), 0.10 * sin(0.019 * T + 2.1));
  vec3 d = vec3(p.x, p.y * PC - FOCAL * PS, p.y * PS + FOCAL * PC), v = normalize(d);
  float pix = 1.0 / (FOCAL * uRes.y);
  // ---- the pool: where the eye meets it, its slope there, and the ray it mirrors
  bool pool = false;
  vec2 P = vec2(0.0);
  vec3 rr = vec3(0.0, 0.6, 0.8), glow = vec3(0.0);
  float f = 0.0;
  if (d.y < 0.0) {
    P = cam.xz + d.xz * ((Y_POOL - cam.y) / d.y);
    if (P.y < 8.0) {
      pool = true;
      float depth = P.y - cam.z, row = depth * depth / (FOCAL * (cam.y - Y_POOL) * uRes.y);   // the pool a row of this picture spans
      vec2 slope, a = P * 3.1;
      glow = poolAt(P, T, row, slope);
      // the whole pool breathes a little; and the many older rings, too fine for this picture, are one soft ripple a few rows
      // long, its crests bent, tearing the mirror into streaks
      float vr = uRes.y * FOCAL * (cam.y - Y_POOL) / P.y, ux = P.x / P.y;
      float ph = TAU * vr / 4.0 + 1.6 * sin(31.0 * ux + 0.25 * T + 0.15 * vr) + 1.1 * sin(13.0 * ux - 0.15 * T) - 0.5 * T;
      slope += 0.012 * vec2(sin(a.x + 0.19 * T + 1.3 * sin(a.y * 0.8 - 0.12 * T)), cos(a.y * 1.4 + 0.14 * T))
             + 0.022 * smoothstep(7.5, 3.0, P.y) * vec2(0.3 * cos(ph), sin(ph));
      vec3 n = normalize(vec3(-slope.x, 1.0, -slope.y));
      rr = reflect(v, n); rr.y = max(rr.y, 0.01); rr = normalize(rr);
      // (a mirrored ray slants sideways at most 3.5 to 1, more than any ripple here gives: so it meets a bounded number of cells)
      if (rr.z < max(abs(rr.x) / 3.5, 0.05)) { rr.z = max(abs(rr.x) / 3.5, 0.05); rr = normalize(rr); }
      float c = 1.0 - abs(dot(n, v));
      f = 0.035 + 0.965 * c * c * c * c;
    }
  }
  // ---- the drips, slab by slab from the eye: seen straight, or (beyond the pool's point) in its mirror
  vec4 sA = vec4(0.0), sB = vec4(0.0), mA = vec4(0.0), mB = vec4(0.0);
  float aS = 0.0, aM = 0.0;
  vec2 halo = vec2(0.0);
  // both rays as lines over depth: x = L.x + L.y z, y = L.z + L.w z
  vec4 eyeL = vec4(cam.x - d.x / d.z * cam.z, d.x / d.z, cam.y - d.y / d.z * cam.z, d.y / d.z);
  vec4 mirL = vec4(P.x - rr.x / rr.z * P.y, rr.x / rr.z, Y_POOL - rr.y / rr.z * P.y, rr.y / rr.z);
  // (past the depth where its ray climbs into the dark under the ceiling, nothing more is seen: the walk ends there)
  vec4 Lend = pool ? mirL : eyeL;
  int k = -1, c = 1, chi = 0, kEnd = min(NL, int(ceil(((Lend.w > 1e-4 ? (Y_CEIL - 0.02 - Lend.z) / Lend.w : 99.0) + JZ - Z0) / DZ + 0.5)));
  // (Loops have constant bounds. Here: NL = 5 slabs; in each, the cells whose drip can reach the ray number at most
  // floor((2 JZ |slant| + 2 reach) / CW + 1.6): 4 for the eye's ray (|slant| <= 1.185 / 1.55, reach <= 0.192) and 9 for a mirrored
  // one (|slant| <= 3.5, reach <= 0.209); and one step goes past the last slab: 5 * 9 + 1 = 46. Each drip found takes a step.)
  for (int dw = 0; dw < 46; dw++) {
    if (k >= kEnd || aS >= 0.985) break;
    // walk on to the next drip that reaches this pixel (a loop the picture's own data ends, so the work is only done where it is
    // needed): slab by slab, the cells whose drip could reach the ray anywhere in the slab's depth
    Drip dr;
    bool on = false, mm = false;
    float dx = 0.0, y = 0.0, px = 0.0;
    for (int dc = 0; dc < 46; dc++) {
      if (on || k >= kEnd) break;
      if (c > chi) {
        k++;
        float zk = Z0 + DZ * (float(k) + 0.5), off = fract(float(k) * 0.618034);
        vec4 L = pool && zk + JZ > P.y ? mirL : eyeL;
        float x0 = L.x + L.y * (zk - JZ), x1 = L.x + L.y * (zk + JZ), reach = 0.135 + (pool && zk + JZ > P.y ? 3.25 : 2.5) * (zk + JZ - cam.z) * pix;
        c = int(ceil((min(x0, x1) - reach) / CW - off - 0.8)); chi = int(floor((max(x0, x1) + reach) / CW - off - 0.2));
      }
      on = drip(k, c, dr) && c <= chi && k < kEnd;
      c++;
      mm = pool && dr.z > P.y;
      vec4 L = mm ? mirL : eyeL;
      dx = L.x + L.y * dr.z - dr.x; y = L.z + L.w * dr.z; px = (dr.z - cam.z) * pix * (mm ? 1.3 : 1.0);
      on = on && abs(dx) < (dr.str ? 0.65 : 1.25) * dr.r + 2.5 * px && y < Y_CEIL && y > Y_POOL;
    }
    if (!on) break;
    more(dr);
    vec4 A = vec4(0.0), B = vec4(0.0);
    vec2 g = vec2(0.0);
    float w = 0.0;
    if (near(dr, T, y, px)) w = body(dr, T, dx, y, px, A, B, g);
    B.z = mm ? 1.0 : mix(1.0, 0.38, smoothstep(2.0, 6.5, dr.z - cam.z));     // (the far end of the room is dimmer)
    float ws = mm ? 0.0 : w * (1.0 - aS), wm = mm ? w * (1.0 - aM) : 0.0;
    float wh = mm ? 0.0 : (1.0 - aS) * g.x * B.z;
    sA += ws * A; sB += ws * B; aS += ws; mA += wm * A; mB += wm * B; aM += wm; halo += vec2(wh, wh * g.y);
  }
  // ---- light them: once for what is seen straight, once for what is seen in the pool
  vec3 col = vec3(0.0), mir = vec3(0.0);
  for (int i = 0; i < (aS > 0.0 ? 1 : 0); i++) col = glass(sA / aS, sB / aS, v, 1.0) * sB.z;
  for (int i = 0; i < (aM > 0.0 ? 1 : 0); i++) mir = glass(mA / aM, mB / aM, rr, 0.0) * aM;
  if (pool) {
    col += (1.0 - aS) * ((1.0 - f) * glow + f * (mir + (1.0 - aM) * studio(rr))) * (mix(1.0, 0.38, smoothstep(2.0, 6.5, P.y)) * smoothstep(8.0, 6.8, P.y));
  }
  col += fade(halo.y / max(halo.x, 1e-6)) * (0.05 * min(halo.x, 1.0));
  col *= min(1.0, 6.0 / max(max(col.r, col.g), max(col.b, 1e-6)));   // (one pixel worth a hundred would be a flash)
  return fromP3(col);
}
`;

export const SCENE = Object.freeze({name: 'beads', glsl: GLSL});
