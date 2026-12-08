// Smooth noise. Gradient noise returns about -1..1; value noise and fbm 0..1.
#ifndef LIB_NOISE
#define LIB_NOISE
#include "lib/hash.glsl"

float vnoise(vec2 p) {                       // value noise, 0..1, quintic fade
    vec2 i = floor(p), f = fract(p);
    vec2 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    return mix(mix(hash12(i), hash12(i + vec2(1, 0)), u.x),
               mix(hash12(i + vec2(0, 1)), hash12(i + vec2(1, 1)), u.x), u.y);
}

vec2 _grad2(vec2 i) { float a = 6.28318530718 * hash12(i); return vec2(cos(a), sin(a)); }
float gnoise(vec2 p) {                       // gradient (Perlin) noise, about -1..1
    vec2 i = floor(p), f = fract(p);
    vec2 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    float a = dot(_grad2(i), f), b = dot(_grad2(i + vec2(1, 0)), f - vec2(1, 0));
    float c = dot(_grad2(i + vec2(0, 1)), f - vec2(0, 1)), d = dot(_grad2(i + vec2(1, 1)), f - vec2(1, 1));
    return 1.4142 * mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}

vec3 _grad3(vec3 i) { vec3 h = hash33(i) * 2.0 - 1.0; return normalize(h + 1e-4); }
float gnoise(vec3 p) {                       // 3D gradient noise, about -1..1
    vec3 i = floor(p), f = fract(p);
    vec3 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    float n000 = dot(_grad3(i), f), n100 = dot(_grad3(i + vec3(1, 0, 0)), f - vec3(1, 0, 0));
    float n010 = dot(_grad3(i + vec3(0, 1, 0)), f - vec3(0, 1, 0)), n110 = dot(_grad3(i + vec3(1, 1, 0)), f - vec3(1, 1, 0));
    float n001 = dot(_grad3(i + vec3(0, 0, 1)), f - vec3(0, 0, 1)), n101 = dot(_grad3(i + vec3(1, 0, 1)), f - vec3(1, 0, 1));
    float n011 = dot(_grad3(i + vec3(0, 1, 1)), f - vec3(0, 1, 1)), n111 = dot(_grad3(i + vec3(1, 1, 1)), f - vec3(1, 1, 1));
    return 1.6 * mix(mix(mix(n000, n100, u.x), mix(n010, n110, u.x), u.y),
                     mix(mix(n001, n101, u.x), mix(n011, n111, u.x), u.y), u.z);
}

// Simplex noise (2D), about -1..1: no grid directions showing, cheaper than gnoise(vec3)
float snoise(vec2 p) {
    const float F = 0.36602540378, G = 0.21132486540;
    vec2 i = floor(p + (p.x + p.y) * F), a = p - i + (i.x + i.y) * G;
    vec2 o = a.x > a.y ? vec2(1, 0) : vec2(0, 1);
    vec2 b = a - o + G, c = a - 1.0 + 2.0 * G;
    vec3 h = max(0.5 - vec3(dot(a, a), dot(b, b), dot(c, c)), 0.0);
    h = h * h * h * h;
    vec3 n = h * vec3(dot(a, _grad2(i) ), dot(b, _grad2(i + o)), dot(c, _grad2(i + 1.0)));
    return 70.0 * (n.x + n.y + n.z);
}

// Layered noise, 0..1. `gain` is how much each finer layer counts (0.5 is natural).
float fbm(vec2 p, int octaves, float gain) {
    float sum = 0.0, amp = 0.5, total = 0.0;
    for (int i = 0; i < octaves; i++) {
        sum += amp * gnoise(p); total += amp;
        p = mat2(1.6, 1.2, -1.2, 1.6) * p + 17.3; amp *= gain;
    }
    return 0.5 + 0.5 * sum / total;
}
float fbm(vec3 p, int octaves, float gain) {
    float sum = 0.0, amp = 0.5, total = 0.0;
    for (int i = 0; i < octaves; i++) {
        sum += amp * gnoise(p); total += amp;
        p = p * 2.02 + vec3(31.4, 47.1, 12.9); amp *= gain;
    }
    return 0.5 + 0.5 * sum / total;
}

// A flow with no sources or sinks (things carried by it never bunch up): the curl of
// a noise field. `t` moves the field through time.
vec2 curl(vec2 p, float t) {
    const float e = 0.01;
    float a = gnoise(vec3(p + vec2(0, e), t)), b = gnoise(vec3(p - vec2(0, e), t));
    float c = gnoise(vec3(p + vec2(e, 0), t)), d = gnoise(vec3(p - vec2(e, 0), t));
    return vec2(a - b, d - c) / (2.0 * e);
}

// Cell (Worley) noise: x = distance to the nearest point, y = to the second nearest,
// both in cells; `id` gets a random number for the nearest cell.
vec2 cells(vec2 p, out float id) {
    vec2 i = floor(p), f = fract(p);
    float d1 = 8.0, d2 = 8.0; id = 0.0;
    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
        vec2 g = vec2(x, y), o = hash22(i + g);
        float d = length(g + o - f);
        if (d < d1) { d2 = d1; d1 = d; id = hash12(i + g + 91.7); } else if (d < d2) d2 = d;
    }
    return vec2(d1, d2);
}
#endif
