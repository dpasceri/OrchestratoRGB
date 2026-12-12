// The colour of glowing charcoal. T is how hot: below 0 the glow dies away into
// black, 0 is the deep red a coal just shows in the dark, 1 is gold, 1.3 the pale
// core of a spark. The stops are the lights' own ember palette, written with the
// monitor's wider primaries and lifted into its highlights. Never white.
#ifndef EMBER_GLOW
#define EMBER_GLOW
#include "lib/color.glsl"
vec3 emberGlow(float T) {
    const vec3 c0 = fromP3(vec3(0.0176, 0.00243, 0.00212));               // (36, 8, 7)
    const vec3 c1 = fromP3(vec3(0.282, 0.00243, 0.00152));             // (145, 8, 5)
    const vec3 c2 = fromP3(vec3(0.905, 0.0185, 0.00030)) * 1.25;        // (244, 37, 1)
    const vec3 c3 = fromP3(vec3(1.0, 0.1845, 0.00182)) * 2.0;      // (255, 119, 6)
    const vec3 c4 = fromP3(vec3(1.0, 0.4851, 0.0222)) * 3.0;      // (255, 185, 41) gold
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
