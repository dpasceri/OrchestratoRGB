/**
 * The firefly screen saver at its lowest settings, for the drawn monitor's glass (case-screen.js: 384 × 162, 30 a second).
 * Ported from orchestratorgb/themes/firefly/screensaver, at its NIGHT 1.0: its camera, land (ground()) and night colours;
 * scene.frag's sky, twilight and crescent moon in earthshine, turning about the pole; milky.frag's Milky Way and
 * atmos.frag's high cloud (from smoother noise); the brightest of star.vert's stars; trees.frag's own trees, from their
 * numbers, as skylines fraying into leaves; atmos.frag's mist (body baked, wisps drifting); the meadow as moonlit blades
 * with the gusts' sheen and lean; blade.vert's own 33 stems at the lens, swaying. The swarm as _swarm() sows it: the
 * near meadow, the grass, the stand's face and the lens in a list (160 in the picture); the far meadow and the far wood's
 * edge two to a 5 × 5 pixel cell (about 580). Each is a clock with sim.comp's periods, flash and J; every 80 s __init__.py's round
 * pulls them into the step of a wave from the round's leader, running out at 21 m/s every 3.5 s (measured on a CPU run of
 * sim.comp), the grass's answering a beat later, flashes becoming quick pulses at the peak, then lets them drift apart.
 * Each lights the grass and mist beside it; a wave's crest glows in them. Dropped: plants one by one, flowers, reeds,
 * dew, motes, shooting stars, single leaves, the clouds' changes of shape, the swoops (the far flies barely stray).
 */
const F = 1.7, HZ = -0.2, CAMH = 1.35, ASPECT = 5120 / 2160, U32 = 2 ** -32;
const mix = (a, b, k) => a + (b - a) * k, S = x => (x = Math.min(1, Math.max(0, x)), x * x * (3 - 2 * x)), smooth = (a, b, x) => S((x - a) / (b - a));

// --- lib/hash.glsl and lib/noise.glsl, for what is worked out once here -------------------
const pcg = v => { const s = (Math.imul(v, 747796405) + 2891336453) >>> 0, w = Math.imul((s >>> ((s >>> 28) + 4)) ^ s, 277803737) >>> 0; return ((w >>> 22) ^ w) >>> 0; };
const hash1u = n => pcg(n) * U32;
const hash3u = (n, o = []) => { const a = pcg(n), b = pcg(a ^ 0x9e3779b9); o[0] = a * U32; o[1] = b * U32; o[2] = pcg(b ^ 0x85ebca6b) * U32; return o; };
function hash12(px, py) {
  let x = (Math.imul(Math.floor(px) | 0, 1664525) + 1013904223) | 0, y = (Math.imul(Math.floor(py) | 0, 1664525) + 1013904223) | 0;
  for (let r = 0; r < 2; r++) { x = (x + Math.imul(y, 1664525)) | 0; y = (y + Math.imul(x, 1664525)) | 0; x ^= x >>> 16; y ^= y >>> 16; }
  return ((x ^ y) >>> 0) * U32;
}
const fade = u => u * u * u * (u * (u * 6 - 15) + 10), bytes = n => { const data = new Uint8Array(n); return [data, new Uint8ClampedArray(data.buffer)]; };
const vnoise = (x, y) => { const i = Math.floor(x), j = Math.floor(y), u = fade(x - i), v = fade(y - j); return mix(mix(hash12(i, j), hash12(i + 1, j), u), mix(hash12(i, j + 1), hash12(i + 1, j + 1), u), v); };
// Two fields of smooth noise (two octaves), tiling over 32 × 32, 4 cells across at the first, spread as lib/noise.glsl's
// fbm is (0.5 ± 0.11): what the cloud, the mist's wisps, the breeze and the boughs are drawn from
function billows() {
  const N = 32, R = new Float32Array(N * N), G = new Float32Array(N * N);
  for (let o = 0; o < 2; o++) {
    const P = 4 << o, c = N / P, q = P * P, amp = o ? 0.23 : 0.46, L = new Float32Array(2 * q);
    for (let k = 0; k < 2 * q; k++) L[k] = hash1u(k * 7919 + o * 131) - 0.5;
    for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
      const v = (j % c) / c, uy = v * v * (3 - 2 * v), r0 = ((j / c) | 0) * P, r1 = ((((j / c) | 0) + 1) % P) * P, u = (i % c) / c, ux = u * u * (3 - 2 * u), c0 = (i / c) | 0, c1 = (c0 + 1) % P;
      const lo = L[r0 + c0] + (L[r0 + c1] - L[r0 + c0]) * ux, hi = L[r1 + c0] + (L[r1 + c1] - L[r1 + c0]) * ux;
      const lo2 = L[q + r0 + c0] + (L[q + r0 + c1] - L[q + r0 + c0]) * ux, hi2 = L[q + r1 + c0] + (L[q + r1 + c1] - L[q + r1 + c0]) * ux;
      R[j * N + i] += amp * (lo + (hi - lo) * uy); G[j * N + i] += amp * (lo2 + (hi2 - lo2) * uy);
    }
  }
  const [data, out] = bytes(N * N * 4);
  for (let k = 0; k < N * N; k++) { R[k] += 0.5; G[k] += 0.5; out[4 * k] = 255 * R[k]; out[4 * k + 1] = 255 * G[k]; }
  return [R, G, data];
}
// a billows field read as the card reads it (bilinear, wrapping), in its first octave's cells
function look(f, x, y) {
  x = x * 8 - 0.5; y = y * 8 - 0.5;
  const i = Math.floor(x), j = Math.floor(y), fx = x - i, fy = y - j, a = (j & 31) * 32, b = ((j + 1) & 31) * 32, i0 = i & 31, i1 = (i + 1) & 31, lo = f[a + i0] + (f[a + i1] - f[a + i0]) * fx;
  return lo + (f[b + i0] + (f[b + i1] - f[b + i0]) * fx - lo) * fy;
}
// --- the land (world.glsl) ------------------------------------------------------------------
const ground = (x, z) => -0.03 * Math.min(22, Math.max(0, z - 4)) - 0.55 * Math.exp(-(((z - 30) / 9) ** 2)) * (0.8 + 0.2 * Math.sin(x * 0.06 + 1.3)) + 10 * smooth(30, 135, z) ** 1.1
  + 0.22 * Math.sin(x * 0.075 + z * 0.05) * smooth(8, 30, z) + 1.8 * Math.exp(-(((x + 36) / 20) ** 2 + ((z - 58) / 20) ** 2));
const screenY = (y, z) => HZ + F * (y - CAMH) / z;

// --- the trees (trees.frag): 256 × 1, for each column of the picture the top of the stand's canopy (r) and of the far
// wood's (g), from the same trees: their places and heights, crowns of nine lumps or a spruce's tiers (here one cone),
// the dark body under the crowns, and the boughs pushing the edge in and out
function skylines(R) {
  const tops = [new Float32Array(256).fill(-0.6), new Float32Array(256).fill(-0.6)], row = new Float32Array(256), per = 256 / ASPECT, hb = [];
  for (let which = 0; which < 2; which++) for (let r = 0; r < 3 - which; r++) {
    const zr = which ? 58 + 7 * r : 114 + 9.5 * r, cw = which ? 6 + 0.8 * r : 5.2 + 0.6 * r, salt = 11 + 13 * r + 40 * which, m = zr / F, reach = Math.ceil(0.62 * ASPECT * m / cw) + 3; row.fill(-9);
    for (let c = -reach; c <= reach; c++) {
      const id = (Math.imul(c + 4096, 2654435761) + salt) >>> 0, h = hash3u(id), h0 = hash3u((Math.imul(id, 17) + 3) >>> 0);
      const xt = (c + 0.5 + (h[0] - 0.5) * 0.9) * cw, zt = zr + (h[1] - 0.5) * 6, spruce = hash1u((id + 77) >>> 0) < (which ? 0.10 : 0.16), here = smooth(-13, -27, xt); if (which && here < 0.02) continue;
      const Ht = which ? mix(15, 24, h[2]) * (0.45 + 0.55 * here) * (spruce ? 1.1 : 1) : mix(11, 17.5, h[2] * h[2]) * (0.70 + 0.50 * vnoise(xt * 0.019 + 3, 1) - 0.22 * Math.exp(-(((xt - 30) / 24) ** 2))) * (spruce ? 1.25 : 1);
      const k = zt / F, fy = screenY(ground(xt, zt) - 0.4, zt), c0 = (F * xt / zt / ASPECT + 0.5) * 256 - 0.5, Rc = Ht * mix(0.30, 0.42, h0[0]);
      for (let b = 0; b < (spruce ? 2 : 10); b++) {         // b 0: the dark body; then the cone, or each lump of the crown
        let bx = 0, by = (which ? 0.42 : 0.55) * Ht, br = cw * 0.9, sy = 0;
        if (spruce && b > 0) { br = Ht * mix(0.12, 0.17, h0[2]) * 0.8; by = Ht; }
        else if (b > 0) {
          hash3u((Math.imul(id, 31) + (b - 1) * 7 + 1) >>> 0, hb); const ang = 6.2832 * hb[0], rad = Rc * 0.8 * Math.sqrt(hb[1]);
          bx = (h0[1] - 0.5) * 0.15 * Ht + Math.cos(ang) * rad * 1.2; by = Ht - Rc * 0.95 + Math.sin(ang) * rad * 0.8; br = Rc * mix(0.28, 0.6, hb[2]); sy = mix(0.65, 0.95, hb[0]);
        }
        for (let i = Math.max(0, Math.ceil(c0 + (bx - br) / k * per)); i <= Math.min(255, Math.floor(c0 + (bx + br) / k * per)); i++) {
          const dx = (i - c0) / per * k - bx, top = fy + (!b ? by : spruce ? Ht * (1 - (Math.abs(dx) / br) ** 1.1765) : by + sy * Math.sqrt(Math.max(0, br * br - dx * dx))) / k; if (top > row[i]) row[i] = top;
        }
      }
    }
    for (let i = 0; i < 256; i++) if (row[i] > -9)
      tops[which][i] = Math.max(tops[which][i], row[i] - 3.4 * (look(R, (((i + 0.5) / 256 - 0.5) * ASPECT * m + r * 37 + which * 91) * 0.38, row[i] * m * 0.38 + 7 * r) - 0.5) / m - 0.2 / m);
  }
  const [data, out] = bytes(1024);
  for (let i = 0; i < 256; i++) { out[4 * i] = 255 * (tops[1][i] + 0.2); out[4 * i + 1] = 255 * (tops[0][i] + 0.15) / 0.4; }
  return data;
}

// --- the stems and blades at the lens (blade.vert with uCorner: slab 0, its seed 100). 256 × 104: how much of each
// texel they cover in still air, the picture's left corner (uv.x -0.04 to 0.33) in the left half, its right corner (0.67
// to 1.04) in the right; uv.y 0 to 0.64
function stemTexture() {
  const W = 256, H = 104, [data, out] = bytes(W * H * 4);
  for (let id = 0; id < 33; id++) {
    const tuft = (id / 3) | 0, ht = hash3u(tuft * 2 + 791901), hb = hash3u(id * 3 + 10472905), hc = hash3u(id * 5 + 1548586311), hd = hash3u(id * 7 + 3245284317); const z = Math.sqrt(mix(9, 2.89, (tuft + ht[0]) / 11)), corner = hb[2] < 0.5 ? -1 : 1, rx = corner * (1.09 - (ht[1] ** 1.6 * 0.33 + (hd[2] - 0.5) * 0.07)) * 0.5 * ASPECT * z / F, ry = ground(rx, z);
    const az = (corner > 0 ? Math.PI : 0) + (hb[0] - 0.5) * 1.6, ca = Math.cos(az), sa = Math.sin(az), kind = hc[0] < 0.55 ? 2 : 1, pts = []; let w0 = hc[0] < 0.04 ? 0.0026 : hc[0] < 0.34 ? mix(0.0035, 0.007, hc[2]) : mix(0.0035, 0.0075, hc[2]), H0, th0, th1;
    if (kind === 2) { H0 = mix(1.22, 1.62, hc[2]); th0 = mix(0.03, 0.16, hd[0]); th1 = mix(0.12, 0.55, hd[1]); } else { H0 = mix(1.0, 1.4, hc[1]); w0 = mix(0.006, 0.011, hc[2]); th0 = mix(0.04, 0.22, hd[0]); th1 = mix(0.3, 1.1, hd[1]); }
    for (let q = 0, r = 0, y = 0; q <= 20; q++) {                   // up the midrib, as it leans and bends over
      const s = q / 20, wz = z + sa * r * H0, th = th0 + th1 * ((q + 0.5) / 20) ** 1.5;
      if (q === 0 || q === 6 || q === 11 || q === 16 || q === 20) pts.push([F * (rx + ca * r * H0 - corner * 0.1 * H0 * s * s) / wz, screenY(ry + y * H0, wz),
        0.5 * w0 * F / wz * (kind === 2 ? 1 : (0.55 + 0.45 * smooth(0, 0.3, s)) * Math.max(1 - s, 0) ** 0.65 * mix(0.22, 1, Math.abs(sa)))]);
      r += Math.sin(th) / 20; y += Math.cos(th) / 20;
    }
    const head = kind === 2 ? 0.5 * w0 * 5.5 * F / z : 0;          // a stalk's seed head: a spindle over its top fifth
    for (let j = Math.max(0, Math.ceil((pts[0][1] + 0.5) / 0.64 * H - 0.5)); j < Math.min(H, (pts[4][1] + 0.5) / 0.64 * H - 0.5); j++) {
      const y = (j + 0.5) / H * 0.64 - 0.5; let k = 0; while (k < 3 && y > pts[k + 1][1]) k++;
      const a = pts[k], b = pts[k + 1], f = Math.min(1, Math.max(0, (y - a[1]) / Math.max(b[1] - a[1], 1e-6))), slope = (b[0] - a[0]) / Math.max(b[1] - a[1], 1e-6); const u = (a[0] + (b[0] - a[0]) * f) / ASPECT + 0.5, half = (a[2] + (b[2] - a[2]) * f + (k === 3 ? head * 4 * f * (1 - f) : 0)) * Math.sqrt(1 + slope * slope) / ASPECT * 344;
      const c = u < 0.5 ? (u + 0.04) * 344 : 128 + (u - 0.667) * 344, lo = u < 0.5 ? 0 : 128;
      for (let i = Math.max(lo, Math.floor(c - half)); i <= Math.min(lo + 127, Math.floor(c + half)); i++)
        out[4 * (j * W + i)] = Math.max(out[4 * (j * W + i)], 255 * (Math.min(i + 1, c + half) - Math.max(i, c - half)));
    }
  }
  return data;
}

// --- the swarm (_swarm() in __init__.py) ---------------------------------------------------
// The list: the near meadow (9 to 32 m, one in three of it: these stray across much of the picture), the grass, the
// stand's face, the lens. A point looks only at the flies of its own cell of the picture.
const NBX = 32, NBY = 12, WANDER = [0.6, 0, 0.6, 0.5];     // metres each kind strays: meadow, grass, trees, lens
function swarm() {
  let seed = 20261111;
  const rnd = () => { seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) * U32; };
  const uni = (a, b) => mix(a, b, rnd()), half = 0.5 * ASPECT / F * 1.12, bins = Array.from({length: NBX * NBY}, () => []), at = (c, d, n) => Math.min(n - 1, Math.max(0, Math.floor((c + d) * n)));
  const add = (kind, x, h, z) => {
    const u = F * x / z / ASPECT + 0.5, v = screenY(ground(x, z) + h, z) + 0.5, glow = Math.max(1.5 * Math.max((kind === 2 ? 0.5 : 0.3) * F / z, 1.5 / 162), 2.2 / 162);
    const rx = (WANDER[kind] * F / z + glow) / ASPECT, ry = (kind === 1 ? 0.05 : 0.8) * F / z + glow, f = {kind, u, v, z, bright: (kind === 1 ? 0.5 : 1) * uni(0.75, 1), own: rnd(), my: rnd(), ph: rnd()};
    if (u + rx > 0 && u - rx < 1 && v + ry > 0 && v - ry < 1) for (let y = at(v, -ry, NBY); y <= at(v, ry, NBY); y++) for (let x = at(u, -rx, NBX); x <= at(u, rx, NBX); x++) bins[y * NBX + x].push(f);
  };
  for (let i = 0; i < 90; i++) { const z = uni(9 ** 1.15, 32 ** 1.15) ** (1 / 1.15); add(0, uni(-1, 1) * half * z, 0.55 + 2 * rnd() ** 1.6, z); } 
  for (let i = 0; i < 55; i++) { const z = uni(9 ** 1.15, 85 ** 1.15) ** (1 / 1.15); add(1, uni(-1, 1) * half * z, uni(0.25, 0.55), z); }   // in the grass
  for (let i = 0; i < 40; i++) add(2, uni(-64, -15), 1 + 11 * rnd() ** 1.4, uni(44, 56));                    // up the stand's face
  for (const side of [-1, 1]) { const z = uni(1.9, 3.0); add(3, side * uni(0.62, 0.88) * half * z, uni(0.9, 1.25), z); }   // by the lens
  { const z = uni(2.6, 7.5); add(3, uni(-0.9, 0.9) * half * z, uni(0.8, 2.3), z); }
  return bins;
}
const BINS = swarm(), MAXB = Math.max(...BINS.map(b => b.length)), FLY_ROWS = 2 + Math.ceil(BINS.reduce((n, b) => n + 2 * b.length, 0) / 256);
// Packed: rows 0-1 each cell's list (start, count); from row 2 the lists, two texels a fly: where it keeps to
// (11 + 11 bits), its kind (2), its depth; its brightness and its own three numbers.
function flyTexture() {
  const data = new Uint8Array(256 * FLY_ROWS * 4), q = v => Math.max(0, Math.min(2047, Math.round((v + 0.25) / 1.5 * 2047)));
  let at = 0;
  BINS.forEach((list, b) => {
    data.set([at >> 8, at & 255, list.length], 4 * b);
    for (const f of list) data.set(f.bytes = f.bytes || [q(f.u) >> 3, ((q(f.u) & 7) << 5) | (q(f.v) >> 6), ((q(f.v) & 63) << 2) | f.kind, 255 * Math.log(f.z / 1.5) / Math.log(140 / 1.5),
                                                     255 * f.bright, 255 * f.own, 255 * f.my, 255 * f.ph].map(Math.round), 4 * (512 + 2 * at++));
  });
  return data;
}
// The far swarm, 64 × 1 over the far band of the picture (uv.y 0.16 to 0.52), from _swarm()'s own spread of its fliers
// (over the meadow, here from 32 m, z^0.15, at 0.55 + 2 r^1.6 m; along the far wood, 98 to 111 m, at 1 + 8 r^1.5 m): r the
// middle depth of the meadow's at each height of the picture, g how widely they spread, b a the chance a fly is one of them
function bandTexture() {
  const [data, out] = bytes(64 * 4), m = new Float32Array(64), w = new Float32Array(64), zs = Array.from({length: 64}, () => []);
  for (let a = 0; a < 32; a++) {
    const z = ((32 ** 1.15) + ((104 ** 1.15) - (32 ** 1.15)) * (a + 0.5) / 32) ** (1 / 1.15), zw = 98 + 13 * (a + 0.5) / 32, g = ground(0, z), gw = ground(0, zw); for (let b = 0; b < 24; b++) {
      const r = (b + 0.5) / 24, j = Math.floor((screenY(g + 0.55 + 2 * r ** 1.6, z) + 0.34) / 0.36 * 64), jw = Math.floor((screenY(gw + 1 + 8 * r ** 1.5, zw) + 0.34) / 0.36 * 64);
      if (j >= 0 && j < 64) { m[j] += 1000; zs[j].push(z); } if (jw >= 0 && jw < 64) w[jw] += 140;
    }
  }
  for (let j = 0, top = Math.max(...m); j < 64; j++) {
    const z = zs[j].sort((a, b) => a - b), n = z.length;
    out.set([255 * ((n ? z[n >> 1] : 70) - 32) / 72, 255 * (n ? z[Math.floor(n * 0.85)] - z[Math.floor(n * 0.15)] : 0) / 72, 255 * m[j] / top, 255 * w[j] / top], 4 * j);
  }
  return data;
}

// --- the sky, the ground and the grass ------------------------------------------------------
const SKY_LO = [-0.5 * (ASPECT + 0.5), HZ - 0.03], SKY_HI = [0.5 * (ASPECT + 0.5), 0.62];
// 32 × 16: the Milky Way's glow over the stars' box (milky.frag, its noise from the billows)
function milky(R, G) {
  const [data, out] = bytes(32 * 16 * 4);
  for (let j = 0; j < 16; j++) for (let i = 0; i < 32; i++) {
    const sx = mix(SKY_LO[0], SKY_HI[0], (i + 0.5) / 32), sy = mix(SKY_LO[1], SKY_HI[1], (j + 0.5) / 16), dx = sx + 0.06, dy = sy - 0.20;
    const mx = dx * -0.5547 + dy * 0.8321, my = dx * 0.8321 + dy * 0.5547, wx = look(R, sx * 2.3 + 7, sy * 2.3 + 7) - 0.5, wy = look(G, sx * 2.3 + 31, sy * 2.3 + 31) - 0.5;
    const across = my - 0.11 * (look(G, mx * 1.7, 4) - 0.5) - 0.05 * wx, wide = 0.085 + 0.11 * look(R, mx * 2.1 + 3, 8);
    const body = Math.exp(-across * across / (wide * wide)) * 0.75 + Math.exp(-Math.abs(across) / (2.2 * wide)) * 0.25;
    const bright = 0.5 + 0.7 * Math.exp(-(((mx + 0.05) / 0.36) ** 2)), clouds = look(G, sx * 4.6 + wx * 1.3 + 3, sy * 4.6 + wy * 1.3 + 3);
    const lane = across - 0.012 - 0.07 * (look(R, mx * 3.1 + wx, 2 + wy) - 0.5), along = look(G, mx * 2.2 + 5 + wx * 2, lane * 5 + wy * 2);
    const rift = Math.exp(-((lane / (0.014 + 0.075 * along * along)) ** 2)) * smooth(0.36, 0.60, along + 0.15 * bright);
    const knots = smooth(0.56, 0.74, look(R, sx * 8.5 + wx * 3 + 40, sy * 8.5 + wy * 3 + 40)) * Math.exp(-across * across / (1.8 * wide * wide));
    out[4 * (j * 32 + i)] = 255 * body * bright * (0.27 + 1.55 * clouds * clouds) * (1 - 0.8 * Math.min(1, 0.85 * rift + 0.75 * knots));
  }
  return data;
}
// 8 × 40 over the picture's lower part (uv.y < 0.6): r how far off the ground is that each point sees (log metres), g the
// mist and haze in front of it (atmos.frag's body, slab by slab of depth; its wisps are left for the picture)
function land(R) {
  const C = 8, N = 40, [data, out] = bytes(C * N * 4), depth = new Float32Array(N), rowY = j => (j + 0.5) / N * 0.6 - 0.5;
  const deep = [0.45, 0.60, 0.80, 1.00, 1.2, 1.5, 2.0], much = [0.12, 0.55, 1.0, 0.9, 0.5, 0.3, 0.15], Z = [16.5, 23, 31, 43, 56, 78, 110];
  for (let i = 0; i < C; i++) {
    const px = ((i + 0.5) / C - 0.5) * ASPECT, slabs = []; for (let k = 0; k < 7; k++) { const zm = k < 6 ? 0.5 * (Z[k] + Z[k + 1]) : 113, x = px * zm / F; slabs.push(zm, ground(x, zm), deep[k] * (0.35 + 1.5 * look(R, x * 0.018 + k * 7, k + 5))); }
    depth.fill(140);              // the ground's line on the picture, swept from near to far: each row takes the first depth that reaches it
    for (let z = 1.5, j = 0, zp = 1.5, yp = -9; z < 140 && j < N; zp = z, z *= 1.07) {
      const yg = screenY(ground(px * z / F, z), z); for (; j < N && rowY(j) <= yg; j++) depth[j] = yp < -5 ? z : zp + (z - zp) * Math.min(1, Math.max(0, (rowY(j) - yp) / Math.max(yg - yp, 1e-6))); yp = Math.max(yp, yg);
    }
    for (let j = 0; j < N; j++) {
      let od = 0;
      for (let k = 0; k < 7; k++) {
        const top = slabs[3 * k + 2], up = (rowY(j) - HZ) * slabs[3 * k] / F + CAMH - slabs[3 * k + 1], v = Math.min(1, Math.max(0, (top * 3.4 - up) / (top * 2.2))); const cover = k < 6 ? Math.min(1, Math.max(0, (depth[j] - Z[k]) / (Z[k + 1] - Z[k]))) : depth[j] > 112 ? 1 : 0;
        if (cover > 0 && v > 0) od += much[k] * cover * Math.exp(-Math.max(up, 0) / top) * v * v * (3 - 2 * v);
      }
      out[4 * (j * C + i)] = 255 * Math.log(depth[j] / 1.5) / Math.log(140 / 1.5); out[4 * (j * C + i) + 1] = 255 * od / 3;
    }
  }
  return data;
}
// 256 × 64, tiling: blades of grass as blade.frag lights them (dark down in the thatch, most barely catching the moon,
// a few keenly), leaning and bending this way and that: r the moon on them, g how much of a texel they cover
function bladeTexture() {
  const [data, out] = bytes(256 * 64 * 4), put = (o, c) => { if (out[o] < c) out[o] = c; };
  for (let n = 0, seed = 777, rnd = () => ((seed = (Math.imul(seed, 1664525) + 1013904223) | 0) >>> 8) / 16777216; n < 850; n++) {
    const x0 = rnd() * 256, y0 = rnd() * 64, len = 3 + 8 * rnd(), lean = (rnd() - 0.5) * 1.1, keen = rnd() ** 2;
    for (let k = 0; k < len; k++) {
      const s = k / len, x = x0 + lean * len * s * Math.sqrt(s), i = Math.floor(x), f = x - i, o = 4 * ((Math.floor(y0 + k) & 63) * 256), moon = 255 * (0.10 + 0.9 * keen) * Math.min(1, s * 1.6) * (1 - 0.5 * s * s);
      put(o + 4 * (i & 255), moon * (1 - f)); put(o + 4 * ((i + 1) & 255), moon * f); put(o + 4 * (i & 255) + 1, 255 * (1 - f)); put(o + 4 * ((i + 1) & 255) + 1, 255 * f);
    }
  }
  return data;
}
// 128 × 128: grain, four numbers to a texel
function grainTexture() {
  const data = new Uint8Array(128 * 128 * 4), w = new Uint32Array(data.buffer);
  for (let k = 0, x = 2463534242; k < w.length; k++) { x ^= x << 13; x ^= x >>> 17; x ^= x << 5; w[k] = x >>> 0; }
  return data;
}

const vec = a => a.map(v => v.toFixed(5)).join(', ');
const GLSL = `
#define F 1.7
#define HZ -0.2
#define PW 3.5
#define VW 21.0
uniform sampler2D uMilky, uLand, uSky, uNoise, uGrain, uBand, uFly, uStems, uBlades;
const vec3 MOONLIGHT = vec3(0.50, 0.70, 1.0), MOON_DISC = vec3(0.84, 0.91, 1.0), ZENITH = vec3(0.00105, 0.00260, 0.0496);
const vec3 LOWSKY = vec3(0.0020, 0.0100, 0.0230), MISTCOL = vec3(0.0040, 0.0090, 0.0150), TWILIGHT = vec3(0.0016, 0.0130, 0.0170);
const vec3 FLY = vec3(0.3004, 1.0239, -0.0794), HOT = vec3(0.6076, 1.0134, -0.0687), LEAF = vec3(0.1104, 0.9670, -0.0702);    // p3() of world.glsl's
const vec2 SUN = vec2(0.50, -0.866), SKY_LO = vec2(${vec(SKY_LO)}), SKY_HI = vec2(${vec(SKY_HI)});
uint pcg(uint v) { uint s = v * 747796405u + 2891336453u; uint w = ((s >> ((s >> 28u) + 4u)) ^ s) * 277803737u; return (w >> 22u) ^ w; }
vec3 hash3(uint n) { uint a = pcg(n), b = pcg(a ^ 0x9e3779b9u); return vec3(a, b, pcg(b ^ 0x85ebca6bu)) * (1.0 / 4294967296.0); }
vec4 nz(vec2 q) { return texture(uNoise, q); }
// sim.comp's flash: a soft one (up in a fifth, a long tail), or at the peak two or three quick pulses
float glowOf(float a, float n, float len) {
  if (a <= 0.0 || a >= len) return 0.0; if (n < 1.5) { float q = a / len; return q < 0.18 ? smoothstep(0.0, 1.0, q / 0.18) : pow(1.0 - (q - 0.18) / 0.82, 2.2); }
  float e = 0.0; for (int k = 0; k < 3; k++) { float b = a - float(k) * 0.30; if (float(k) < n && b > 0.0 && b < 0.22) e += b < 0.08 ? smoothstep(0.0, 1.0, b / 0.08) : pow(1.0 - (b - 0.08) / 0.14, 2.0); } return e;
}
// where a round's waves start (__init__.py _leader: more often far off, so they come toward the lens), and its moment
vec3 leader(float n) {
  if (n < 0.5) return vec3(26.0, 66.0, 0.43); vec3 h = hash3(uint(n) * 1009u + 7u); return vec3((h.y * 1.5 - 0.75) * 0.5 * uAspect / F, 1.0, 0.0) * (105.0 - 90.0 * pow(h.x, 1.6)) + vec3(0.0, 0.0, h.z);
}
// the thin high cloud (atmos.frag), long streaks drifting over
float cloudAt(vec2 p) {
  vec2 q = vec2(p.x * 0.75 + p.y * 0.35, p.y * 2.3 - p.x * 0.25) + vec2(0.0042, 0.0006) * uTime;
  float c = nz((q * 1.25 + nz(q * 0.15 + 0.31).r * 1.1) * 0.25 + vec2(0.0, 0.0015 * uTime)).g, lot = nz(vec2(q.x * 0.22 + 3.0, uTime * 0.004) * 0.25).r;
  float edge = mix(0.74, 0.40, clamp(0.6 * (0.35 + 1.3 * lot), 0.0, 1.0)), cl = smoothstep(edge, edge + 0.30, c); return cl * cl * smoothstep(-0.02, 0.10, p.y - HZ);
}
// the breeze where the grass stands (breeze.glsl): its sway (m at a blade's tip)
float breeze(float x, float z) {
  float gust = smoothstep(0.30, 0.78, nz(vec2(x * 0.085 - uTime * 0.21, z * 0.06 + uTime * 0.027) * 0.25).r); float paw = smoothstep(0.42, 0.72, nz(vec2(x * 0.30 - uTime * 0.75, z * 0.20 + uTime * 0.05) * 0.25 + 0.5).g);
  return 0.010 + 0.050 * gust + 0.024 * paw * (0.35 + gust) + 0.004 * (0.5 * sin(5.1 * uTime + 2.1 * x + 1.3 * z) + 0.5 * sin(8.3 * uTime + 3.3 * x - 0.7 * z)) * (0.3 + gust);
}
vec3 flyOn(float l, float take) { return mix(LEAF, FLY, clamp(l, 0.0, 1.0)) * (l * take * 0.22); }

// The swarm's round this moment (80 s, as __init__.py: scattered, pulled into step, waves, let go), and what the
// fireflies add up to at this point of the picture; set in scene().
float gC, gCyc, gLock, gRel, gUr, gPx, gZg, gOd, gStand; vec3 gL0, gL1, gDots;
vec4 gPool;                      // their light on what is round them: x the air (mist), y the grass, z leaves, w the stems at the lens
// A firefly's clock (sim.comp's rule, in closed form): its own until the round pulls it into the step of the wave from
// the round's leader, then its own again from there. at: where it keeps to (m across, m away). Gives its light now
// (0..1, before its brightness) and how far through its flash it is.
vec2 flash(vec2 at, int kind, float own, float my, float ph0) {
  float d1 = distance(at, gL1.xy), d0 = distance(at, gL0.xy), ans = kind == 1 ? 0.9 + 0.7 * my : 0.0, ph, rate; float f1 = 1.0 / clamp(3.1 + 0.55 * min(d1 / 120.0, 1.0) + own, 2.9, 3.9), f0 = 1.0 / clamp(3.1 + 0.55 * min(d0 / 120.0, 1.0) + own, 2.9, 3.9);
  float wake = ph0 - 9.0 * pow(fract(my * 7.77 + ph0 * 3.31), 1.5) / 3.4;          // they come out a few at a time
  if (kind == 3) { rate = 1.0 / (4.5 * (3.3 + own)); ph = wake + uTime * rate; }    // by the lens: their own slow time
  else {
    float start = gCyc < 0.5 ? wake - 14.0 * f1 : (80.0 - ans - d0 / VW) / PW + gL0.z + 15.0 * (f0 - 1.0 / PW);
    if (gC < 62.0) {
      float lag = fract((26.0 - ans - d1 / VW) / PW + gL1.z - start - 26.0 * f1 + 0.5) - 0.5;
      ph = start + f1 * gC + gLock * (lag + (1.0 / PW - f1) * max(gC - 26.0, 0.0)); rate = mix(f1, 1.0 / PW, gLock);
    } else { ph = (gC - ans - d1 / VW) / PW + gL1.z + (f1 - 1.0 / PW) * gRel; rate = mix(1.0 / PW, f1, smoothstep(0.0, 1.0, gUr)); }
  }
  if ((gCyc < 0.5 || kind == 3) && ph < 1.0) return vec2(0.0); float tau = fract(ph) / rate, cs0 = gC - tau;
  float n = kind == 1 ? 1.0 : 1.0 + floor(2.0 * (smoothstep(44.0, 50.0, cs0) - smoothstep(52.0, 58.0, cs0)) * smoothstep(0.72, 0.9, smoothstep(26.0, 40.0, cs0)) + 0.5); float len = n > 1.5 ? 0.3 * (n - 1.0) + 0.22 : (kind == 1 ? 0.75 : 0.47) + 0.26 * my;
  return vec2(glowOf(tau, n, len), tau / len);
}
// where it is (metres from home): a slow wander, and the J it draws while it flashes (q: how far through)
vec2 flight(float wander, float my, float h1, float h2, float q) {
  float rise = 0.24 + 0.36 * fract(my * 7.3), dip = (0.04 + 0.34 * fract(my * 3.1)) * rise, u = clamp((q - 0.22) / 0.78, 0.0, 1.0);
  return vec2(wander * (0.65 * sin(0.8 * uTime + 6.28 * fract(my * 5.3)) + 0.35 * sin(1.3 * uTime + 6.28 * h1)),
              0.15 * sin(0.7 * uTime + 6.28 * h2) * sign(wander) - dip * sin(3.14159 * min(q / 0.42, 1.0)) + rise * u * u * (3.0 - 2.0 * u));
}
// one firefly, dv (picture heights) from this point, z metres off: a point (near the lens a soft disc), dimmed by what
// stands between it and the lens; and its light on what is round it (a pool that has fallen to a third at 0.3 m)
void drawFly(vec2 dv, float z, int kind, float glow, float warm, float hidden) {
  float d2 = dot(dv, dv), G = glow * pow(20.0 / z, 0.6), disc = 0.046 * max(0.0, 1.0 / z - 1.0 / 9.0), sg = 0.6 * gPx, light; float through = (z > 62.0 ? 1.0 - gStand : 1.0) * hidden * smoothstep(gZg * 1.3 + 3.0, gZg * 1.05, z) * exp(-gOd * clamp((z - 16.5) / max(min(gZg, 113.0) - 16.5, 1.0), 0.0, 1.0));
  if (disc < sg) light = 0.28 * G * exp(-0.5 * d2 / (sg * sg));
  else { float r = disc + sg, dl = sqrt(d2); light = min(0.56 * G * sg * sg / (r * r), 1.25 * glow * sqrt(0.004 / r)) * (1.0 - smoothstep(r - sg, r + sg, dl)) * (0.6 + 0.4 * smoothstep(0.35, 0.95, dl / r)); }
  gDots += mix(FLY, HOT, clamp(0.4 * G * G + 0.45 * warm - 0.1, 0.0, 1.0)) * light * through;     // (at this size a point is mostly its halo)
  float pr = max((kind == 2 ? 0.5 : 0.3) * F / z, 1.5 * gPx), q2 = d2 / (pr * pr); if (q2 < 2.25) gPool += glow * (1.0 - q2 / 2.25) * (1.0 - q2 / 2.25) / ((1.0 + q2) * (1.0 + q2)) * vec4(1.0, exp(-pow((gZg - 1.15 * z) / (0.35 * z + 1.0), 2.0)), kind == 2 ? 1.0 : 0.0, kind == 3 ? 1.0 : 0.0);
}

vec3 scene(vec2 uv) {
  vec2 p = (uv - 0.5) * vec2(uAspect, 1.0);
  float t = uTime, px = 1.0 / uRes.y;
  // --- the sky, as it stood at the start, turned about the pole since; the moon with it
  float th = 0.04363 * sin(6.28319 * t / 2400.0), ct = cos(th), st = sin(th);
  vec3 ax = vec3(0.76604, 0.64279, 0.0), md = vec3(0.62 / F, (0.27 - HZ) / F, 1.0), dir = vec3(p.x / F, (p.y - HZ) / F, 1.0);
  vec3 mr = md * ct + cross(ax, md) * st + ax * dot(ax, md) * (1.0 - ct), was = dir * ct - cross(ax, dir) * st + ax * dot(ax, dir) * (1.0 - ct);
  vec2 moon = vec2(F * mr.x / mr.z, HZ + F * mr.y / mr.z), s = vec2(F * was.x / was.z, HZ + F * was.y / was.z), dm = p - moon;
  float moonAmt = exp(-1.5 * cloudAt(moon)), cl = cloudAt(p), e = max((p.y - HZ) / F, 0.0), dd = length(dm), west = p.x - (moon.x + 0.35 * SUN.x);
  vec3 sky = mix(LOWSKY, ZENITH * (1.0 - 0.9 * e), 1.0 - exp(-e * 5.5)) + TWILIGHT * (exp(-e * 6.5) * exp(-west * west / 0.9));
  sky += vec3(0.80, 0.86, 1.0) * (0.0075 * texture(uMilky, (s - SKY_LO) / (SKY_HI - SKY_LO)).r * exp(-0.11 / (e + 0.035))); sky += MOONLIGHT * moonAmt * (0.0030 / (1.0 + dd * dd / 0.0016) + 0.0011 * exp(-dd / 0.28));
  sky = mix(sky, ZENITH * 0.25 + vec3(0.0028, 0.0042, 0.0066) + MOONLIGHT * (0.012 / (1.0 + dd * dd / 0.0049) + 0.0030 * exp(-dd / 0.40)), 1.0 - exp(-1.7 * cl));
  // a star to a patch of sky, the brightest of its share of the field and of the Milky Way; none smaller than a texel
  vec2 cs = vec2(0.10, 0.085), ci = floor(s / cs); vec3 sh = hash3(uint(int(ci.x) + 64) * 131u + uint(int(ci.y) + 16) + 101u);
  vec2 sp = (ci + 0.25 + 0.5 * sh.xy) * cs, mwd = sp - vec2(-0.06, 0.20);
  float mag = 2.0 * log(max(sh.z, 1e-6) / (0.0049 + 0.0784 * exp(-pow(dot(mwd, vec2(0.8321, 0.5547)) / 0.06, 2.0) * 0.5) * step(abs(dot(mwd, vec2(-0.5547, 0.8321))), 0.8))) / log(10.0), es = max((sp.y - HZ) / F, 0.0);
  float tw = t * mix(5.0, 11.0, sh.x) + sh.y * 64.0, tf = fract(tw), shake = mix(hash3(uint(tw) * 7u + uint(sh.z * 1e6)).x, hash3(uint(tw + 1.0) * 7u + uint(sh.z * 1e6)).x, tf * tf * (3.0 - 2.0 * tf)) - 0.5;
  float flux = min(pow(10.0, -0.4 * mag) * exp(-0.11 / (es + 0.035)) * (1.0 + 2.0 * mix(0.15, 0.6, exp(-es * 7.0)) * shake), 0.507), sg = 0.7 * px, sd = length(s - sp);
  sky += exp(-3.2 * cl) * smoothstep(0.0, 0.10, e) * mix(vec3(1.0, 0.86, 0.7), vec3(0.85, 0.92, 1.1), sh.x) * (2.7e-6 * flux / (6.2832 * sg * sg) * exp(-sd * sd / (2.0 * sg * sg)));
  // the moon: a thin crescent, the rest of its disc in earthshine (nine looks a texel: it is four texels across)
  for (int k = 0; k < 9 && dd < 0.03; k++) {
    vec2 m = (dm + (vec2(k % 3, k / 3) - 1.0) * px / 3.0) / 0.0125;
    float rp = 0.0375 / px, rr = length(m), u = dot(m, SUN), w = dot(m, vec2(-SUN.y, SUN.x)), limb = sqrt(max(1.0 - w * w, 0.0)), lit = clamp((u - 0.7 * limb) / (0.3 * limb + 1e-3), 0.0, 1.0);
    sky += mix(vec3(0.0034, 0.0046, 0.0070) * (1.0 - 0.35 * rr * rr), MOON_DISC * 1.665 * pow(lit, 0.6), clamp((u - 0.7 * limb) * rp * 0.7 + 0.5, 0.0, 1.0)) * clamp((1.0 - rr) * rp + 0.5, 0.0, 1.0) * exp(-1.2 * cl) / 9.0;
  }
  // --- the trees: the stand on the knoll and the far wood, solid up to their skylines, fraying into leaves
  vec4 grain = texture(uGrain, uv * uRes / 256.0); float fray = grain.r - 0.5, rag = grain.g - 0.5;
  vec2 tops = vec2(texture(uSky, vec2(uv.x + rag * 4.0 * px / uAspect, 0.5)).r, texture(uSky, vec2(uv.x, 0.5)).g) * vec2(1.0, 0.4) - vec2(0.2, 0.15);
  float standC = smoothstep(0.0, 1.0, ((tops.x - p.y) * 60.0 / F + 0.6) / 1.4 + fray * 0.8), woodC = smoothstep(0.0, 1.0, ((tops.y - p.y) * 118.0 / F + 0.6) / 1.4 + fray * 0.8);
  // --- the ground each point sees, and the mist in front of it
  vec4 land = texture(uLand, vec2(uv.x, min(uv.y / 0.6, 1.0))); float zg = 1.5 * exp(land.r * 4.536), xg = p.x * zg / F, zw = min(zg, 60.0);
  float wisp = nz(vec2(p.x * zw / F * 0.05 + t * 0.012, (p.y - HZ) * zw / F * 0.4 - t * 0.004) * 0.25).g;
  float od = 0.12 * clamp((zg - 16.5) / 93.5, 0.0, 1.0) + 3.0 * land.g * (0.10 + 1.9 * smoothstep(0.34, 0.80, 0.5 + 0.75 * (wisp - 0.5))), veil = 1.0 - exp(-od);
  vec3 air = MISTCOL * (0.4 + 0.6 * moonAmt), moonlight = MOONLIGHT * 0.04 * moonAmt;
  // --- the swarm's clocks this moment: the round (80 s), how far into step it has pulled them
  float tc = t + 14.0, cyc = floor(tc / 80.0), c = tc - 80.0 * cyc, lockA = smoothstep(26.0, 40.0, c), ur = clamp((c - 62.0) / 6.0, 0.0, 1.0); vec3 L1 = leader(cyc); gC = c; gCyc = cyc; gLock = lockA; gUr = ur; gRel = 6.0 * (ur * ur * ur - 0.5 * ur * ur * ur * ur) + max(c - 68.0, 0.0);
  gL1 = L1; gL0 = leader(cyc - 1.0); gPx = px; gZg = zg; gOd = od; gStand = standC; gDots = vec3(0.0); gPool = vec4(0.0);
  // the crest of a wave going by (the front, weighed over ten metres): how much of the swarm is alight among the grass here
  float zc = clamp(zg, 9.0, 104.0), dtw = (fract((c - distance(vec2(p.x * zc / F, zc), L1.xy) / VW) / PW + L1.z - 0.07 + 0.5) - 0.5) * PW;
  float alight = lockA * (1.0 - smoothstep(62.0, 74.0, c)) * 0.75 * exp(-dtw * dtw / 0.16), crest = min(alight, 0.9) * smoothstep(0.20, 0.65, alight) * smoothstep(8.0, 11.0, zg) * smoothstep(116.0, 108.0, zg);
  // the flies of the list: a point looks at those of its own cell of the picture
  int cell = clamp(int(uv.y * ${NBY}.0), 0, ${NBY - 1}) * ${NBX} + clamp(int(uv.x * ${NBX}.0), 0, ${NBX - 1}); vec4 bin = texelFetch(uFly, ivec2(cell & 255, cell >> 8), 0) * 255.0; int first = int(bin.r + 0.5) * 256 + int(bin.g + 0.5), count = int(bin.b + 0.5);
  for (int k = 0; k < ${MAXB}; k++) {
    if (k >= count) break; int e = 2 * (first + k);
    vec4 a = texelFetch(uFly, ivec2(e & 255, 2 + (e >> 8)), 0) * 255.0, b = texelFetch(uFly, ivec2((e + 1) & 255, 2 + ((e + 1) >> 8)), 0);
    vec2 home = (vec2(a.r * 8.0 + floor(a.g / 32.0), mod(a.g, 32.0) * 64.0 + floor(a.b / 4.0)) / 2047.0 * 1.5 - 0.75) * vec2(uAspect, 1.0); int kind = int(mod(a.b, 4.0) + 0.5);
    float z = 1.5 * exp(a.a * (4.536 / 255.0)), reach = max(1.5 * max((kind == 2 ? 0.5 : 0.3) * F / z, 1.5 * px), 2.2 * px), wander = kind == 1 ? 0.0 : kind == 3 ? 0.5 : 0.6;
    if (abs(p.x - home.x) > wander * F / z + reach || abs(p.y - home.y) > (kind == 1 ? 0.05 : 0.8) * F / z + reach) continue;
    vec2 fl = flash(vec2(home.x * z / F, z), kind, (b.g - 0.5) * 0.24, b.b, b.a) * vec2(b.r, 1.0);
    if (fl.x >= 0.003) drawFly(p - home - F * flight(wander, b.b, b.a, b.g, fl.y) / z, z, kind, fl.x, kind == 1 ? 0.0 : fract(b.b * 13.7), kind == 1 ? 0.3 + 0.5 * fract(b.b * 11.3) : 1.0);
  }
  // the far swarm: over the far meadow and along the far wood two fireflies to a cell of 5 × 5 pixels, from their cell's
  // own numbers, on the same clock, their depth from how high they are over the ground. Too far off to stray or climb
  // more than a pixel or two, so a point need look only at the four cells nearest it.
  if (uv.y > 0.15 && uv.y < 0.53) {
    vec2 c0 = floor((p + vec2(0.5 * uAspect, 0.5)) / (5.0 * px) - 0.5);
    for (int k = 0; k < 8; k++) {
      vec2 ci = c0 + vec2(k & 1, (k >> 1) & 1); vec4 r = texelFetch(uGrain, ivec2(mod(ci + float(k >> 2) * vec2(61.0, 47.0), 128.0)), 0);
      vec2 home = (ci + 0.5 + (r.xy - 0.5) * 0.4) * 5.0 * px - vec2(0.5 * uAspect, 0.5);
      vec4 band = texture(uBand, vec2((home.y + 0.34) / 0.36, 0.5));            // who is out there at this height of the picture
      if (r.w > band.b + band.a) continue; int kind = r.w < band.b ? 0 : 2; float z = kind == 0 ? 32.0 + 72.0 * band.r + 72.0 * band.g * (r.z - 0.5) : 98.0 + 13.0 * r.z;
      float own = fract(r.x * 13.7 + r.w * 7.1), my = fract(r.y * 11.3 + r.z * 5.7), ph0 = fract(r.w * 17.3 + r.x * 3.3);
      vec2 fl = flash(vec2(home.x * z / F, z), kind, (own - 0.5) * 0.24, my, ph0);
      if (fl.x >= 0.003) drawFly(p - home - flight(1.1 * z / F * px, my, ph0, own, fl.y) * vec2(1.0, min(1.0, 2.0 * z * px / F)) * F / z, z, kind, fl.x * mix(0.75, 1.0, own), fract(my * 13.7), 1.0);
    }
  }
  // --- the meadow in the moon: blades (their picture runs up the meadow by the logarithm of the distance: long at the
  // lens, short far off), the gusts' sheen and lean running over them, the fireflies' light and a wave's glow on them
  float sway = breeze(xg, zg); vec4 bl = mix(texture(uBlades, vec2((p.x - sway * 0.4 * F / zg) * uRes.y / 256.0, 0.76 * log(zg))), vec4(0.06, 0.45, 0.0, 0.0), smoothstep(22.0, 75.0, zg));
  vec3 grass = moonlight * ((0.085 + 0.45 * bl.r * (0.5 + 33.0 * sway)) * mix(0.8, 1.0, smoothstep(7.5, 18.0, zg)) * mix(1.0, 0.45, smoothstep(30.0, 90.0, zg)))
             + flyOn(gPool.y * 0.35, 0.15 + 0.85 * bl.g * bl.r) + LEAF * (0.008 * crest * (0.3 + 0.7 * bl.g));
  vec3 woodCol = veil * air + flyOn(gPool.z * 0.5, 0.08), standCol = (0.05 + (1.0 - exp(-od)) * smoothstep(0.42, 0.30, uv.y)) * air + flyOn(gPool.z, 0.16);   // its foot in the mist
  // far to near: the sky, the far wood, the meadow before it, the stand, the meadow before that
  vec3 col = mix(mix(sky, woodCol, woodC), grass * (1.0 - veil) + veil * air, smoothstep(118.0, 100.0, zg + rag * 12.0));
  col = mix(col, standCol, standC * smoothstep(48.0, 70.0, zg + rag * 20.0)) + LEAF * (0.04 * gPool.x * veil + 0.006 * crest * (0.12 + 0.88 * veil)) + gDots;
  // --- the stems at the lens, leaning in over the bottom corners and swaying with the breeze (their tops the most)
  if (uv.y < 0.64 && abs(uv.x - 0.5) > 0.16) {
    float ss = clamp((uv.y + 0.442) * 2.656, 0.0, 3.0), sw = breeze(p.x * 1.328, 2.258), u = uv.x - sw * 0.376 * min(ss * sqrt(ss), 0.6 + 0.9 * ss) / uAspect;
    float cover = texture(uStems, vec2(u < 0.5 ? clamp(u + 0.04, 0.0, 0.372) * 1.34375 : 0.5 + clamp(u - 0.667, 0.0, 0.372) * 1.34375, uv.y / 0.64)).r;
    col = mix(col, moonlight * 0.05 * (0.5 + 33.0 * sw) + flyOn(gPool.w * 2.0, 0.45), cover);
  }
  return col * (1.0 - 0.20 * dot(p, p) / (0.25 * uAspect * uAspect + 0.25));     // the lens gives its corners a little less light
}`;

export const SCENE = Object.freeze({
  name: 'firefly',
  glsl: GLSL,
  uniforms(T) {
    const on = (data, w, h, linear = true, wrap = false) => {
      const tex = new T.DataTexture(data, w, h, T.RGBAFormat, T.UnsignedByteType); tex.magFilter = tex.minFilter = linear ? T.LinearFilter : T.NearestFilter; tex.wrapS = tex.wrapT = wrap ? T.RepeatWrapping : T.ClampToEdgeWrapping; tex.generateMipmaps = false; tex.needsUpdate = true;
      return {value: tex};
    };
    const [R, G, noise] = billows();
    return {uMilky: on(milky(R, G), 32, 16), uLand: on(land(R), 8, 40), uSky: on(skylines(R), 256, 1), uNoise: on(noise, 32, 32, true, true),
            uGrain: on(grainTexture(), 128, 128, true, true), uBand: on(bandTexture(), 64, 1), uFly: on(flyTexture(), 256, FLY_ROWS, false),
            uStems: on(stemTexture(), 256, 104), uBlades: on(bladeTexture(), 256, 64, true, true)};
  },
});
