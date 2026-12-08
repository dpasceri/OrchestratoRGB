// Drawing helpers: crisp edges at any size, soft lights, distances to simple shapes.
#ifndef LIB_SHAPE
#define LIB_SHAPE
// 1 inside (d < 0), 0 outside, with an edge exactly one pixel soft: no jaggies, no blur.
// `d` must be a distance in the same units fwidth() measures (so: any smooth field).
float edge(float d) { float w = max(fwidth(d), 1e-6); return clamp(0.5 - d / w, 0.0, 1.0); }
// a line of half-width `r` round the zero of d, one-pixel-soft edges
float stroke(float d, float r) { return edge(abs(d) - r); }

float sdCircle(vec2 p, float r) { return length(p) - r; }
float sdSegment(vec2 p, vec2 a, vec2 b) {
    vec2 pa = p - a, ba = b - a;
    return length(pa - ba * clamp(dot(pa, ba) / dot(ba, ba), 0.0, 1.0));
}
float sdBox(vec2 p, vec2 half_size) { vec2 q = abs(p) - half_size; return length(max(q, 0.0)) + min(max(q.x, q.y), 0.0); }
// smooth joins: two shapes melting together over a distance k
float smin(float a, float b, float k) { float h = max(k - abs(a - b), 0.0) / k; return min(a, b) - h * h * h * k / 6.0; }
float smax(float a, float b, float k) { return -smin(-a, -b, k); }

// A point light's glow: 1 at the centre, falling off like real glare (never a hard disc).
// `r` is where it has dropped to a quarter.
float glow(float dist, float r) { float q = dist / r; return 1.0 / (1.0 + 3.0 * q * q); }
// The same but reaching exactly 0 at `reach`, so it can be drawn on a small quad
float glowCut(float dist, float r, float reach) {
    float q = dist / r, fade = clamp(1.0 - dist / reach, 0.0, 1.0);
    return fade * fade / (1.0 + 3.0 * q * q);
}
mat2 rot(float a) { float c = cos(a), s = sin(a); return mat2(c, s, -s, c); }
#endif
