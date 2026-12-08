// The breeze at a spot of the meadow: slow gusts rolling across from the left, cat's
// paws running ahead of them, a faint flutter riding on both. The baked slabs take
// it a row each (wind.frag); the live grass takes it plant by plant (field.frag).
#ifndef FIREFLY_BREEZE
#define FIREFLY_BREEZE
#include "lib/noise.glsl"
uniform float uTime;
uniform vec2 uFlutter;           // two phases (radians), wrapped by __init__.py
uniform float uBreeze;           // how much of it there is, 0..1 and a little over
// x metres across, z metres away -> x: the sway at a blade's tip (m), y: the gust alone 0..1, z: the cat's paw 0..1
vec3 breeze(float x, float z) {
    float gust = fbm(vec2(x * 0.085 - uTime * 0.21, z * 0.06 + uTime * 0.027), 3, 0.5);      // crests ~12 m apart, 2.5 m/s
    gust = smoothstep(0.30, 0.78, gust);
    float small = gnoise(vec2(x * 0.9 - uTime * 0.8, z * 0.5 + 3.0));
    float flutter = sin(uFlutter.x + x * 2.1 + z * 1.3) * 0.5 + sin(uFlutter.y + x * 3.3 - z * 0.7) * 0.5;
    // cat's paws: narrower breaths running over the grass ahead of the gusts (their sheen is what shows)
    float paw = smoothstep(0.42, 0.72, fbm(vec2(x * 0.30 - uTime * 0.75, z * 0.20 + uTime * 0.05), 2, 0.5));
    float sway = uBreeze * (0.010 + 0.050 * gust + 0.024 * paw * (0.35 + gust) + 0.010 * small * (0.4 + gust)
                            + 0.004 * flutter * (0.3 + gust));
    return vec3(sway, gust, paw);
}
#endif
