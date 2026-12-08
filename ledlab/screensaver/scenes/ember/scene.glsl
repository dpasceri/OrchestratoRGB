// The coal bed as a solid shape, for the one-time bake: lumps of charcoal placed by
// Python (a storage buffer and a grid to find them), split by shrinkage cracks.
// Lengths are in lumps: 1.0 is about one lump of coal across.
#include "lib/hash.glsl"
#include "lib/noise.glsl"

struct Lump {
    vec4 c_r;       // centre, corner radius
    vec4 h_id;      // half sizes (a log: half length, radius, -), a random number
    vec4 q;         // rotation, world -> local (quaternion)
    vec4 m;         // kind (0 chunk, 1 log), crack scale, crack depth, heat bias (lower = hotter)
    vec4 e;         // height of the pile's surface where it lies; a log: crack cells per radian round its end, radius of its burnt-out heart, rows of blocks round it
    vec4 cut[3];    // three flat breaks: normal (lump's frame), distance from the centre
};
layout(std430, binding = 0) readonly buffer Lumps { Lump lumps[]; };
layout(std430, binding = 1) readonly buffer Grid { int grid[]; };
uniform sampler3D uVoro;        // tiling cells: r = distance to the cell's wall, g = to its centre, b,a = two random numbers
uniform vec4 uGridBox;          // x0, z0, cells per unit, slots per cell
uniform vec2 uGridSize;
uniform vec3 uCamPos;
uniform float uPitch;           // radians, positive looks down
uniform float uFocal;           // focal length in picture heights

const float Y_TOP = 2.3;        // nothing of the bed is above this
const float REACH = 0.3;        // lumps not listed in a grid cell are at least this far from it
const float VORO_CELLS = 8.0;   // cells per period of uVoro
const float FLOOR_Y = -0.62;

vec3 qrot(vec4 q, vec3 v) { return v + 2.0 * cross(q.xyz, cross(q.xyz, v) + q.w * v); }

vec3 camRay(vec2 p) {            // p in picture heights from the centre
    float c = cos(uPitch), s = sin(uPitch);
    return normalize(vec3(p.x, p.y * c - uFocal * s, uFocal * c + p.y * s));
}
float camDepth(vec3 world) {
    return dot(world - uCamPos, vec3(0.0, -sin(uPitch), cos(uPitch)));
}

// the lumps are bent a little so no two are the same simple shape
vec3 warp(vec3 p) {
    return p + 0.085 * vec3(gnoise(p * 0.83 + 11.0), gnoise(p * 0.91 + 37.0), gnoise(p * 0.87 + 71.0));
}

float sdLump(Lump L, vec3 p, out vec3 loc) {
    loc = qrot(L.q, p - L.c_r.xyz);
    vec3 h = L.h_id.xyz;
    float r = L.c_r.w, d;
    if (L.m.x < 0.5) {
        vec3 a = abs(loc) - (h - r);
        d = length(max(a, 0.0)) + min(max(a.x, max(a.y, a.z)), 0.0);
    } else {
        vec2 a = vec2(length(loc.yz) - (h.y - r), abs(loc.x) - (h.x - r));
        d = length(max(a, 0.0)) + min(max(a.x, a.y), 0.0);
    }
    for (int i = 0; i < 3; i++) d = max(d, dot(loc, L.cut[i].xyz) - (L.cut[i].w - r));
    d -= r;
    if (L.e.z > 0.0) {      // a log burns out along its heart: a ragged tube
        float a = atan(loc.z, loc.y);
        float hole = L.e.z * (1.0 + 0.30 * sin(a * 3.0 + loc.x * 2.3 + L.h_id.w * 40.0) + 0.18 * sin(a * 7.0 - loc.x * 5.1));
        d = max(d, hole - length(loc.yz));
    }
    return d;
}

// the deep bed: crumbled embers, small knobs
float floorHeight(vec2 xz) {
    vec4 knob = texture(uVoro, vec3(xz * 0.62, 0.37));
    return FLOOR_Y + 0.22 * vnoise(xz * 1.7 + 5.0) + 0.10 * smoothstep(0.0, 0.3, knob.r) + 0.03 * vnoise(xz * 13.0);
}

// what map() found
int gIdx;          // nearest lump, -1 = the deep bed
vec3 gLoc;         // the point in that lump's own frame
float gD1;         // distance to it (no cracks)
float gD2;         // distance to the next nearest thing

float mapCoarse(vec3 p0) {
    float above = p0.y - Y_TOP;
    gIdx = -1; gD2 = 9.0; gLoc = p0;
    if (above > REACH) { gD1 = above; return above; }
    vec3 p = warp(p0);
    float d = p.y - floorHeight(p.xz);
    vec2 g = (p.xz - uGridBox.xy) * uGridBox.z;
    ivec2 cell = ivec2(floor(g));
    ivec2 gridSize = ivec2(uGridSize);
    if (cell.x < 0 || cell.y < 0 || cell.x >= gridSize.x || cell.y >= gridSize.y) {
        gD1 = d; return min(d, REACH);
    }
    int slots = int(uGridBox.w), base = (cell.y * gridSize.x + cell.x) * slots;
    for (int s = 0; s < slots; s++) {
        int i = grid[base + s];
        if (i < 0) break;
        vec3 loc;
        float dl = sdLump(lumps[i], p, loc);
        if (dl < d) { gD2 = d; d = dl; gIdx = i; gLoc = loc; }
        else if (dl < gD2) gD2 = dl;
    }
    gD1 = d;
    return min(d, REACH);
}

// --- the cracks ---------------------------------------------------------------
// Charcoal shrinks as it burns and splits into blocks. On the round of a log this is
// "alligatoring" (alligator below): long cracks along the grain, shorter ones across
// that stop at them, from gaping to hairline, blocks of very different sizes, corners
// chipped off, here and there a block fallen out. On a log's broken end and on the
// loose lumps the split is a 3D cell pattern read in the lump's frame (cells below).
const vec3 GRAIN = vec3(3.4, 6.2, 6.2);
const float GAP = 0.017;         // half width of a gaping crack on a log's round, lumps
const float DEEP = 0.115;        // ... and how deep it goes

struct Crack {
    float wall;      // distance to the middle of the crack that matters here, in lumps
    float width;     // that crack's half width
    float edge;      // distance from the nearest crack's lip, out on the block's face (0 inside a crack)
    vec2 rnd;        // two random numbers of the block
    float groove;    // 1 inside a crack, 0 on a block's face
    float deep;      // how far down the crack's wall: 0 at the lip .. 1 at the bottom
    float gape;      // how open the crack is that cuts deepest here: 0 a hairline .. 1 gaping
    float lipGape;   // the same for the crack whose lip is nearest (the one `edge` is measured from)
    float hair;      // 1 in a hairline crack
    float hollow;    // 1 where a block has fallen out
    float disp;      // how far the surface is cut in here
};

// the lump's frame as the wood grew: along the grain, out from the heart, round it
vec3 woodFrame(Lump L, vec3 loc) {
    if (L.m.x < 0.5) return loc;
    return vec3(loc.x, length(loc.yz), atan(loc.z, loc.y));
}

float rnd2(float a, float b) { return hash1u(uint(int(a) * 7919 + int(b) * 104729 + 15485863)); }
float wave(float x, float seed) {                 // smooth, -1..1, along one line
    float i = floor(x), f = x - i;
    f = f * f * (3.0 - 2.0 * f);
    return mix(rnd2(i, seed), rnd2(i + 1.0, seed), f) * 2.0 - 1.0;
}

// one crack's cut at distance d from its middle: (how far in, 1 inside it)
vec2 cut(float d, float k, float ragged) {
    float w = GAP * k * (0.8 + 0.4 * ragged);
    float g = 1.0 - smoothstep(0.42 * w, w, d);
    return vec2(DEEP * pow(k, 0.6) * g, g);
}

Crack alligator(Lump L, vec3 loc) {
    Crack c;
    float radius = L.h_id.y, rows = L.e.w, a = loc.x;
    float pitch = 6.2831853 * radius / rows;                    // a row's mean width, as arc at the log's skin
    float s = (atan(loc.z, loc.y) + 3.14159265) * radius;
    float seed0 = floor(L.h_id.w * 977.0);
    float ragged = gnoise(vec2(a * 31.0, s * 31.0)) + 0.5 * gnoise(vec2(a * 80.0, s * 80.0));
    // the long cracks: each wanders by itself, and along its length goes from gaping to a hairline and back
    float j0 = floor(s / pitch), lo = -1e3, hi = 1e3, row = 0.0, kLo = 0.0, kHi = 0.0;
    for (int i = -1; i <= 2; i++) {
        float j = j0 + float(i), id = mod(j, rows) + seed0;
        float b = (j + 0.34 * (rnd2(id, 1.0) - 0.5)) * pitch
                + pitch * (0.20 * wave(a * 0.8, id) + 0.07 * wave(a * 2.9, id + 500.0));
        float k = mix(0.13, 1.0, smoothstep(-0.45, 0.2, wave(a * 0.5, id + 900.0))) * (0.5 + 0.5 * rnd2(id, 2.0));
        if (b <= s && b > lo) { lo = b; row = id; kLo = k; }
        if (b > s && b < hi) { hi = b; kHi = k; }
    }
    float dLo = s - lo, dHi = hi - s, across = hi - lo, mid = 0.5 * (lo + hi);
    // the cross cracks of this row: its own spacing, each a little askew, some of them only hairlines
    float span = pitch * (1.15 + 2.5 * pow(rnd2(row, 3.0), 1.5)), phase = rnd2(row, 4.0) * span;
    float m0 = floor((a + phase) / span), dLeft = 1e3, dRight = 1e3, kLeft = 0.0, kRight = 0.0, block = 0.0;
    for (int i = -1; i <= 1; i++) {
        float m = m0 + float(i);
        float at = (m + 0.5 + 0.7 * (rnd2(m, row + 5.0) - 0.5)) * span - phase
                 + (s - mid) * 0.9 * (rnd2(m, row + 6.0) - 0.5) + 0.012 * wave(s * 14.0, m + row);
        float pick = rnd2(m, row + 7.0), k = pick < 0.24 ? 0.13 : pick < 0.6 ? 0.45 : 1.0;
        float d = a - at;
        if (d >= 0.0 && d < dLeft) { dLeft = d; kLeft = k; block = m; }
        if (d < 0.0 && -d < dRight) { dRight = -d; kRight = k; }
    }
    c.rnd = vec2(rnd2(block, row + 8.0), rnd2(block, row + 9.0));
    // every crack round this point cuts in; the deepest cut wins
    vec2 best = cut(dLo, kLo, ragged);
    c.wall = dLo; c.gape = kLo; c.lipGape = kLo;
    float lip = dLo - GAP * kLo;
    #define TRY(d, k) { vec2 t = cut(d, k, ragged); if (t.x > best.x) { best = t; c.wall = d; c.gape = k; } if (d - GAP * k < lip) { lip = d - GAP * k; c.lipGape = k; } }
    TRY(dHi, kHi) TRY(dLeft, kLeft) TRY(dRight, kRight)
    // a crack of its own inside a wide block, and hairlines along the grain
    if (c.rnd.x > 0.5 && across > 0.85 * pitch)
        TRY(abs(s - lo - across * (0.35 + 0.3 * c.rnd.y) - 0.01 * wave(a * 6.0, block + row)), 0.30)
    float fine = abs(gnoise(vec2(a * 4.0 + row, s * 55.0)));
    c.hair = (1.0 - smoothstep(0.0, 0.035, fine)) * smoothstep(0.1, 0.5, gnoise(vec2(a * 1.3, s * 6.0 + row)));
    // corners chipped off where two open cracks meet
    float dl = min(dLo, dHi), kl = dLo < dHi ? kLo : kHi, dc = min(dLeft, dRight), kc = dLeft < dRight ? kLeft : kRight;
    float corner = rnd2(block + (dLeft < dRight ? 0.0 : 1.0), row + (dLo < dHi ? 10.0 : 11.0));
    if (kl > 0.4 && kc > 0.4 && corner > 0.4) {
        float chip = (max(dl - GAP * kl, 0.0) + max(dc - GAP * kc, 0.0)) * 0.7071 - (0.010 + 0.034 * (corner - 0.4));
        float g = smoothstep(0.004, -0.004, chip);
        if (DEEP * 0.6 * g > best.x) { best = vec2(DEEP * 0.6 * g, g); c.wall = 0.0; c.gape = 0.8; }
        if (chip < lip) { lip = chip; c.lipGape = 0.8; }
    }
    // a block fallen out: a hollow with a rough floor
    c.hollow = 0.0;
    if (rnd2(block, row + 12.0) < 0.06 && min(kLo, kHi) > 0.3 && min(kLeft, kRight) > 0.3) {
        float inside = smoothstep(-0.002, 0.010, lip);
        float floorCut = DEEP * (0.75 + 0.25 * ragged * 0.5) * inside;
        if (floorCut > best.x) { best = vec2(floorCut, 1.0); c.wall = 0.0; c.gape = 1.0; }
        c.hollow = 1.0; c.lipGape = 1.0;
    }
    c.width = GAP * c.gape;
    c.edge = max(lip, 0.0);
    c.groove = max(best.y, c.hollow * smoothstep(-0.002, 0.004, lip));
    c.deep = clamp(best.x / DEEP, 0.0, 1.0);
    // each block lies at its own height and tilt: plates, not a tiled skin
    float lift = 0.004 + 0.020 * c.rnd.y + 0.018 * (c.rnd.x - 0.5) * clamp((s - mid) / max(across, 1e-3), -0.5, 0.5) + 0.009;
    c.disp = max(best.x, lift * (1.0 - best.y)) + 0.0035 * c.hair * (1.0 - best.y);
    return c;
}

Crack cells(Lump L, vec3 loc) {
    Crack c;
    float scale = L.m.y;
    vec3 v;
    if (L.m.x < 0.5) {
        v = (loc + L.h_id.w * vec3(13.1, 7.7, 3.3)) * GRAIN * scale;
    } else {
        // a log's end splits along its rays and its rings: the cells wrapped round the heart
        vec3 w = woodFrame(L, loc);
        v = vec3((w.x + L.h_id.w * 13.1) * GRAIN.x * scale, w.y * GRAIN.y * scale * 0.6 + 0.37, w.z * L.e.y);
        v.yz += vec2(0.35 * gnoise(loc * 2.1 + 31.0), 0.9 * gnoise(loc * 1.3 + 5.0));
    }
    vec3 vn = loc * GRAIN * scale;
    v += 0.32 * vec3(gnoise(vn * 0.31 + 3.0), gnoise(vn * 0.29 + 19.0), gnoise(vn * 0.33 + 41.0));    // the rows wander
    vec3 size = vec3(textureSize(uVoro, 0));
    vec4 t = texture(uVoro, v / VORO_CELLS);
    vec4 tn = texelFetch(uVoro, ivec3(mod(floor(v / VORO_CELLS * size), size)), 0);
    c.rnd = tn.ba;
    float perUnit = 1.0 / (5.0 * scale);                       // cells -> lumps, about
    float texel = VORO_CELLS / size.x;                         // the texture cannot hold less than this
    float wide = smoothstep(-0.5, 0.6, gnoise(vn * 0.55 + 7.0));
    c.width = (0.0035 + 0.010 * c.rnd.x * c.rnd.x + 0.016 * wide * wide) / scale;
    float ragged = gnoise(vn * 7.0) + 0.5 * gnoise(vn * 19.0);
    c.wall = max(t.r - 0.7 * texel, 0.0) * perUnit + 0.22 * c.width * ragged;
    float open = 1.0 - smoothstep(0.0, c.width, max(c.wall, 0.0));
    float shoulder = 1.0 - smoothstep(0.0, c.width * 2.0, c.wall);
    vec3 v2 = (loc.xzy * vec3(1.0, 1.0, -1.0) + 5.0 + L.h_id.w * 3.0) * GRAIN * scale * 1.8;
    float fine = max(texture(uVoro, v2 / VORO_CELLS).r - 0.7 * texel, 0.0) * perUnit / 1.8;
    c.hair = (1.0 - smoothstep(0.0, 0.0035 / scale, fine)) * step(0.62, c.rnd.y) * (1.0 - open);
    c.groove = open;
    c.deep = open * open;
    c.edge = max(c.wall - c.width, 0.0);
    c.gape = smoothstep(0.004, 0.022, c.width * scale);
    c.lipGape = c.gape;
    c.hollow = 0.0;
    c.disp = max(L.m.z * (0.90 * open * open + 0.10 * shoulder * shoulder), 0.014 * c.rnd.y * (1.0 - open)) + 0.008 * c.hair;
    return c;
}

Crack crackAt(Lump L, vec3 loc) {
    if (L.m.x < 0.5) return cells(L, loc);
    // a log: alligatoring on its round, the cell pattern on its broken ends; between them
    // (a band round the rim) both fade out
    float end = smoothstep(L.h_id.x - 0.20, L.h_id.x - 0.07, abs(loc.x));
    Crack c;
    if (end < 0.5) c = alligator(L, loc); else c = cells(L, loc);
    float keep = abs(2.0 * end - 1.0);
    c.groove *= keep; c.deep *= keep; c.disp *= keep; c.hair *= keep; c.hollow *= step(0.5, keep);
    c.edge += 0.2 * (1.0 - keep);
    return c;
}

Crack gCrack;
float mapFine(vec3 p) {
    float d = mapCoarse(p);
    if (gD1 > 0.2) return d;
    if (gIdx < 0) {
        gCrack.groove = 0.0; gCrack.wall = 1.0; gCrack.width = 0.01; gCrack.edge = 1.0; gCrack.hair = 0.0; gCrack.deep = 0.0;
        gCrack.gape = 0.0; gCrack.lipGape = 0.0; gCrack.hollow = 0.0; gCrack.rnd = vec2(0.5); gCrack.disp = 0.0;
        return gD1;
    }
    gCrack = crackAt(lumps[gIdx], gLoc);
    // the wood's grain: fine ridges along the lump's x (on a log's end: its rings)
    vec3 w = woodFrame(lumps[gIdx], gLoc);
    float grain = lumps[gIdx].m.x < 0.5 ? 0.0035 * gnoise(w.yz * 46.0 + w.x * 1.7)
                : 0.003 * gnoise(vec2(w.y * 60.0, w.z * 9.0 * (0.3 + w.y)) + w.x * 1.7);
    return gD1 + gCrack.disp + grain * (1.0 - gCrack.groove);
}
