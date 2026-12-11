// The wood along the top of the bank, and the nearer stand on the knoll: drawn ONCE
// when the scene is built. A tree here is a lumpy canopy whose edge is single sprays
// of leaves, there or not, so the skyline frays and has sky in it the way leaves do,
// with no outline anywhere.
//   r  the moon on it: only leaves on the edges that face the moon
//   g  how each leaf takes a firefly's light
//   b  how far off it is (kept; not used yet)          a  cover
#include "lib/noise.glsl"
#include "world.glsl"
in vec2 uv;
out vec4 color;
uniform vec2 uRes;
uniform vec2 uBakeBand;
uniform int uWhich;           // 0 the far wood, 1 the stand

const vec2 MOON_DIR = vec2(0.55, 0.835);

float smoothMin(float a, float b, float k) { float h = max(k - abs(a - b), 0.0) / k; return min(a, b) - h * h * k * 0.25; }

// metres outside (+) or inside (-) one tree's canopy, before the leaves roughen it
float canopy(vec2 q, uint id, float Ht, bool spruce) {
    vec3 h0 = hash3u(id * 17u + 3u);
    if (spruce) {
        float u = clamp(q.y / Ht, 0.0, 1.2);
        float tiers = mix(8.0, 13.0, h0.x);
        float f = fract(u * tiers + h0.y);
        float halfw = Ht * mix(0.12, 0.17, h0.z) * pow(max(1.0 - u, 0.0), 0.85) * (0.6 + 0.4 * (1.0 - f) * (1.0 - f));
        return max(abs(q.x - (h0.x - 0.5) * 0.05 * q.y) - halfw, q.y - Ht);
    }
    float Rc = Ht * mix(0.30, 0.42, h0.x);
    vec2 cc = vec2((h0.y - 0.5) * 0.15 * Ht, Ht - Rc * 0.95);
    float d = 1e9;
    for (int b = 0; b < 9; b++) {
        vec3 h = hash3u(id * 31u + uint(b) * 7u + 1u);
        float ang = 6.2832 * h.x, rad = Rc * 0.8 * sqrt(h.y);
        vec2 c = cc + vec2(cos(ang) * rad * 1.2, sin(ang) * rad * 0.8);
        float r = Rc * mix(0.28, 0.6, h.z);
        d = smoothMin(d, length((q - c) / vec2(1.0, mix(0.65, 0.95, h.x))) - r, 1.6);
    }
    return d;
}

// the canopy over this spot from one row of trees: metres outside (+) / inside (-)
float rowCanopy(vec2 p, float zr, float cw, uint salt, int which, out float metres) {
    float xw = p.x * zr / FOCAL;
    float c0 = floor(xw / cw);
    float d = 1e9;
    metres = zr / FOCAL;
    for (int i = -2; i <= 2; i++) {
        float c = c0 + float(i);
        uint id = uint(int(c) + 4096) * 2654435761u + salt;
        vec3 h = hash3u(id);
        float xt = (c + 0.5 + (h.x - 0.5) * 0.9) * cw, zt = zr + (h.y - 0.5) * 6.0;
        float Ht, under;
        bool spruce = hash1u(id + 77u) < (which == 0 ? 0.16 : 0.10);
        if (which == 0) {
            // the skyline: long rises and dips, a saddle right of the middle where the sky comes lower
            float line = 0.70 + 0.50 * vnoise(vec2(xt * 0.019 + 3.0, 1.0)) - 0.22 * exp(-pow((xt - 30.0) / 24.0, 2.0));
            Ht = mix(11.0, 17.5, h.z * h.z) * line * (spruce ? 1.25 : 1.0);
            under = 0.55 * Ht;
        } else {
            float here = smoothstep(-13.0, -27.0, xt);
            if (here < 0.02) continue;
            Ht = mix(15.0, 24.0, h.z) * (0.45 + 0.55 * here) * (spruce ? 1.1 : 1.0);
            under = 0.42 * Ht;
        }
        vec2 foot = project(vec3(xt, ground(xt, zt) - 0.4, zt));
        vec2 q = (p - foot) * zt / FOCAL;
        if (abs(q.x) > Ht * 0.75 + 4.0 || q.y > Ht + 5.0) continue;
        d = smoothMin(d, canopy(q, id, Ht, spruce), 1.2);
        // under the crowns the wood is one dark body: more trunks, shrubs, the trees behind
        d = smoothMin(d, max(q.y - under, abs(q.x) - cw * 0.9), 2.5);
    }
    return d;
}

// boughs: the canopy's edge pushed in and out by a few metres
float boughs(vec2 q) { return 3.4 * (fbm(q * 0.38, 3, 0.55) - 0.5); }

// Leaves: one to a cell, each a small pointed oval lying its own way and of its own
// size, there or not (`sure` 0..1: how surely, 1 deep in the canopy). True where this
// spot is inside one; `id` is then that leaf's own number. Neighbouring cells are
// looked at too, so leaves overlap as they like and nothing is cut along a cell's side.
bool leafAt(vec2 p, float sure, float salt, out float id) {
    vec2 cell = floor(p), f = fract(p);
    id = 0.0;
    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
        vec2 g = vec2(x, y);
        vec3 h = hash33(vec3(cell + g, salt)), k = hash33(vec3(cell + g, salt + 31.0));
        if (h.z >= sure) continue;
        vec2 v = f - g - h.xy;
        float turn = 6.2832 * k.x;
        vec2 along = vec2(cos(turn), sin(turn));
        float la = dot(v, along) / mix(0.55, 0.95, k.y), lb = dot(v, vec2(-along.y, along.x)) / mix(0.28, 0.52, k.z);
        if (abs(lb) < 1.0 - la * la) { id = fract(k.y * 7.0 + h.z * 3.0); return true; }
    }
    return false;
}

void main() {
    float aspect = uRes.x / uRes.y;
    vec4 sum = vec4(0.0);
    const int N = 8;
    for (int s = 0; s < N; s++) {
        vec2 jitter = (vec2(fract(float(s) * 0.7548776662 + 0.5), fract(float(s) * 0.5698402910 + 0.5)) - 0.5) / uRes;
        vec2 st = uv + jitter * vec2(1.0, 1.0 / (uBakeBand.y - uBakeBand.x));
        vec2 p = vec2((st.x - 0.5) * aspect, mix(uBakeBand.x, uBakeBand.y, st.y) - 0.5);
        int rows = uWhich == 0 ? 3 : 2;
        for (int r = 0; r < rows; r++) {
            float zr = uWhich == 0 ? 114.0 + 9.5 * float(r) : 58.0 + 7.0 * float(r);
            float cw = uWhich == 0 ? 5.2 + 0.6 * float(r) : 6.0 + 0.8 * float(r);
            uint salt = uint(11 + 13 * r + 40 * uWhich);
            float m;
            float d = rowCanopy(p, zr, cw, salt, uWhich, m);
            if (d > 5.0) continue;
            vec2 q = p * m + vec2(float(r) * 37.0 + float(uWhich) * 91.0, 0.0);      // metres, a different leaf pattern per row
            d += boughs(q);
            // The edge of a wood is leaves. Each cell here is one spray of them: it is there
            // or not, more surely the deeper into the canopy, in clumps; so the skyline
            // frays into single leaves and has sky in it, and no line is drawn anywhere.
            float clumpId, leafId;
            cells(q * 1.9, clumpId);
            float deep = smoothstep(1.2, -1.3, d + (clumpId - 0.5) * 1.6);
            float sure = pow(deep, 1.25);
            vec2 grain = uWhich == 0 ? vec2(6.0, 5.0) : vec2(8.5, 7.0);               // leaves to the metre, across and up
            bool there = d < -2.0 || leafAt(q * grain, sure, 3.0, leafId) || leafAt(q * grain + 17.3, sure, 23.0, leafId)
                                  || leafAt(q * grain * 1.8 + 40.0, sure * 0.85, 11.0, leafId);
            if (!there) continue;
            // the moon is beyond the trees: it catches only leaves on the edges turned toward it
            float m2;
            float toward = rowCanopy(p + MOON_DIR * 1.0 / m, zr, cw, salt, uWhich, m2) + boughs(q + MOON_DIR * 1.0);
            float rim = clamp((toward - d) / 1.3, 0.0, 1.0) * exp(-max(-d, 0.0) / 1.1);
            float glint = leafId;
            float moon = rim * glint * glint * (r == 0 ? 1.0 : r == 1 ? 0.7 : 0.5);
            float fly = (0.15 + 0.85 * fract(leafId * 3.17 + 0.3)) * smoothstep(-6.0, 0.5, d);
            float haze = uWhich == 0 ? 0.8 + 0.1 * float(r) : 0.25 + 0.1 * float(r);
            sum += vec4(moon, fly, haze, 1.0);
            break;
        }
    }
    color = sum / float(N);
}
