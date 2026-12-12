// Every frame, at the size the air's smoke is kept: the smoke as light. Smoke has no
// light of its own: it shows where the fire's light falls on it (firelight.glsl).
// Out 0: that light, to be added to the picture. Out 1: how far the hot air here bends
// the light from behind it (picture heights): light bends toward cooler air.
#include "lib/color.glsl"
#include "firelight.glsl"
in vec2 uv;
layout(location = 0) out vec4 light;
layout(location = 1) out vec4 bend;
uniform sampler2D uGas;         // r smoke, g heat
uniform sampler2D uPos;         // b: 1 where there is bed
uniform float uBendOn;          // above 0: the bending is wanted
const float BEND = 0.00013;     // picture heights the light is bent by, for each unit of heat per picture height across it
const float BEND_MOST = 0.0034; // ... and the most it is ever bent (about 7 pixels of 2160 lines)

void main() {
    vec4 gas = textureLod(uGas, uv, 0.0);
    // (the slope of the heat, taken over a few thousandths of a picture height: air has no sharp
    // edges to bend light at)
    vec2 slope = vec2(0.0);
    for (int k = 1; k <= 2 && uBendOn > 0.0; k++) {
        float reach = k == 1 ? 0.0016 : 0.0045;
        vec2 o = reach / uSpan;
        slope += vec2(textureLod(uGas, uv + vec2(o.x, 0.0), 0.0).g - textureLod(uGas, uv - vec2(o.x, 0.0), 0.0).g,
                      textureLod(uGas, uv + vec2(0.0, o.y), 0.0).g - textureLod(uGas, uv - vec2(0.0, o.y), 0.0).g) / (4.0 * reach);
    }
    bend = vec4(-BEND * slope / (1.0 + BEND * length(slope) / BEND_MOST), 0.0, 1.0);
    float thick = 1.0 - exp(-1.5 * gas.r);
    if (thick < 1e-4) { light = vec4(0.0); return; }
    // against the glowing bed thin smoke does not show: it is seen where the dark is behind it
    float against = smoothstep(0.25, 1.0, clamp(textureLod(uPos, uv, 0.0).b, 0.0, 1.0));
    // Hot copper inside a rising curl, a lighter veil of ash on its
    // cooled edges. Both live on the light arriving from below.
    vec3 lit = fireLight(uv);
    float cool = (1.0 - smoothstep(0.0, 0.22, gas.g)) * smoothstep(0.38, 0.84, uv.y);
    vec3 edge = mix(lit, vec3(1.0, 0.66, 0.47) * max(lit.r, 0.0), 0.35 * cool);
    light = vec4(edge * thick * (1.22 - 1.03 * against), thick);
}
