// The colour of glowing charcoal. T is how hot: below 0 the glow dies away into
// black, 0 is the deep red a coal just shows in the dark, 1 is gold, 1.3 the pale
// core of a spark. The stops are the lights' own ember palette, written with the
// monitor's wider primaries and lifted into its highlights. Never white.
#ifndef EMBER_GLOW
#define EMBER_GLOW
#include "lib/color.glsl"
vec3 emberGlow(float T) {
    const vec3 c0 = fromP3(vec3(0.0319, 0.0, 0.0));               // (50, 0, 0)
    const vec3 c1 = fromP3(vec3(0.402, 0.0024, 0.0));             // (170, 8, 0)
    const vec3 c2 = fromP3(vec3(1.0, 0.0262, 0.0)) * 1.25;        // (255, 45, 0)
    const vec3 c3 = fromP3(vec3(1.0, 0.1714, 0.0012)) * 2.0;      // (255, 115, 4)
    const vec3 c4 = fromP3(vec3(1.0, 0.4564, 0.0176)) * 3.0;      // (255, 180, 36) gold
    const vec3 c5 = fromP3(vec3(1.0, 0.7605, 0.3050)) * 3.3;      // (255, 226, 150) a spark's core
    if (T <= 0.0) {
        float k = smoothstep(-0.34, 0.0, T);
        return c0 * k * k * k;
    }
    if (T < 0.28) return mixOklab(c0, c1, T / 0.28);
    if (T < 0.52) return mixOklab(c1, c2, (T - 0.28) / 0.24);
    if (T < 0.76) return mixOklab(c2, c3, (T - 0.52) / 0.24);
    if (T < 1.00) return mixOklab(c3, c4, (T - 0.76) / 0.24);
    return mixOklab(c4, c5, clamp((T - 1.0) / 0.3, 0.0, 1.0));
}
#endif
