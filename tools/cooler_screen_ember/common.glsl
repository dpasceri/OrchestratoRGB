// Shared by the screen's shaders: noise that repeats exactly over the loop, and the
// lights' own ember palette (looks.EMBER_PALETTE and spark_color), in linear light.
#ifndef EMBER_SCREEN_COMMON
#define EMBER_SCREEN_COMMON
#include "lib/hash.glsl"
const float TAU = 6.28318530718;

vec3 grad3(ivec3 i) {
    vec3 h = vec3(pcg3(uvec3(i))) * (1.0 / 4294967296.0) * 2.0 - 1.0;
    return normalize(h + 1e-4);
}
// a lattice that wraps after n cells (n = 0: never); GLSL's % is undefined below 0
int wrap1(int i, int n) { return n > 0 ? i - n * int(floor(float(i) / float(n))) : i; }
ivec3 wrap3(ivec3 i, ivec3 n) { return ivec3(wrap1(i.x, n.x), wrap1(i.y, n.y), wrap1(i.z, n.z)); }

// gradient noise, about -1..1, repeating every `per` cells along each axis that has one
float pnoise(vec3 p, ivec3 per) {
    vec3 fl = floor(p);
    ivec3 i = ivec3(fl);
    vec3 f = p - fl;
    vec3 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    float n000 = dot(grad3(wrap3(i, per)), f);
    float n100 = dot(grad3(wrap3(i + ivec3(1, 0, 0), per)), f - vec3(1, 0, 0));
    float n010 = dot(grad3(wrap3(i + ivec3(0, 1, 0), per)), f - vec3(0, 1, 0));
    float n110 = dot(grad3(wrap3(i + ivec3(1, 1, 0), per)), f - vec3(1, 1, 0));
    float n001 = dot(grad3(wrap3(i + ivec3(0, 0, 1), per)), f - vec3(0, 0, 1));
    float n101 = dot(grad3(wrap3(i + ivec3(1, 0, 1), per)), f - vec3(1, 0, 1));
    float n011 = dot(grad3(wrap3(i + ivec3(0, 1, 1), per)), f - vec3(0, 1, 1));
    float n111 = dot(grad3(wrap3(i + ivec3(1, 1, 1), per)), f - vec3(1, 1, 1));
    return 1.6 * mix(mix(mix(n000, n100, u.x), mix(n010, n110, u.x), u.y),
                     mix(mix(n001, n101, u.x), mix(n011, n111, u.x), u.y), u.z);
}

// layers of it, each twice as fine (its repeat twice as many cells, so the same span)
float pfbm(vec3 p, ivec3 per, int octaves, float gain) {
    float sum = 0.0, amp = 0.5, total = 0.0;
    for (int k = 0; k < octaves; k++) {
        sum += amp * pnoise(p, per);
        total += amp;
        p = p * 2.0 + vec3(0.0, 13.7, 0.0);
        per *= 2;
        amp *= gain;
    }
    return sum / total;
}

vec3 lin8(vec3 c) { return pow(c / 255.0, vec3(2.2)); }

// heat 0 (a dull coal) .. 1 (gold) .. 1.3 (a spark's core), as the lights colour it; the
// stops are the palette's 8-bit colours taken to linear light with a 2.2 gamma (final.frag
// takes them back the same way, so an ember alone shows the lights' very colour)
vec3 ember(float T) {
    const vec3 c0 = vec3(0.02776, 0.0, 0.0);            // (50, 0, 0)
    const vec3 c1 = vec3(0.40983, 0.00049, 0.0);         // (170, 8, 0)
    const vec3 c2 = vec3(1.0, 0.02201, 0.0);             // (255, 45, 0)
    const vec3 c3 = vec3(1.0, 0.17344, 0.00011);         // (255, 115, 4)
    const vec3 c4 = vec3(1.0, 0.46474, 0.01347);         // (255, 180, 36)
    const vec3 c5 = vec3(1.0, 0.76674, 0.31118);         // (255, 226, 150)
    if (T <= 0.0) return c0 * clamp(1.0 + T / 0.3, 0.0, 1.0);
    if (T < 0.28) return mix(c0, c1, T / 0.28);
    if (T < 0.52) return mix(c1, c2, (T - 0.28) / 0.24);
    if (T < 0.76) return mix(c2, c3, (T - 0.52) / 0.24);
    if (T < 1.00) return mix(c3, c4, (T - 0.76) / 0.24);
    return mix(c4, c5, clamp((T - 1.0) / 0.3, 0.0, 1.0));
}
#endif
