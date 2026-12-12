// Every frame: the picture. Each pixel looks up how hot the fire is at its point
// of the bed and takes the bed's baked appearance at that heat; then the flames,
// and their light on the coals.
#include "flame.glsl"
#include "air.glsl"
in vec2 uv;
out vec4 color;
uniform sampler3D uBasis;        // the bed through the lens at uLevels heats
uniform sampler2D uHeat;
uniform sampler2D uPos;
uniform sampler2D uFlameLit;     // how much each flame lights each point of the bed
uniform sampler2D uMatte;        // where the bed stands in front of the first three flames
uniform vec3 uFlameGlow;         // how bright each of the three flames that light the bed is now
uniform float uFlameAny;         // above 0 while there is gas in any tile
uniform vec2 uRes;
uniform vec2 uBakeSize;
uniform vec2 uShift;             // the picture's slow drift inside the bake, including fractions of a pixel
uniform float uMargin;
uniform float uLevels;
uniform float uHeatMax;
uniform vec2 uShimmer;           // how far the fast shimmer's two layers have come past their whole cells, uWhole[0] and [1]
uniform vec4 uCreep;             // ... and the grain's two creeping patterns (x, y each), past uWhole[2], [3] and [4], [5]
uniform int uWhole[6];           // the whole cells of the noise each has come (`pattern_travel` in __init__.py)
uniform float uTestHeat;
uniform sampler2D uSmoke;        // the smoke over the bed, as light (smoke.frag)
uniform sampler2D uBend;         // how far the hot air bends the light from behind it, picture heights
uniform vec4 uGrain;             // above 0: the glow also wavers grain by grain; the lens's blur at infinity (picture heights), its focus distance, its focal length
uniform vec2 uCamY;              // the lens's height, and how far down the picture's middle looks at one lump's distance
uniform vec2 uAirOn;             // above 0: the smoke is drawn; the hot air bends what is behind it

// The shared gradient noise (lib/noise.glsl) at p + cell, with `cell` a whole number of its cells kept
// as integers: a pattern that moves for as long as the scene runs keeps its place exactly and never
// jumps (a float that only grows loses its place within hours; one wrapped round to stay small jumps).
vec2 gradAt(ivec2 i) {
    uvec2 q = pcg2(uvec2(i));
    float a = 6.28318530718 * (float(q.x ^ q.y) * (1.0 / 4294967296.0));
    return vec2(cos(a), sin(a));
}
vec3 gradAt(ivec3 i) { vec3 h = vec3(pcg3(uvec3(i))) * (1.0 / 4294967296.0) * 2.0 - 1.0; return normalize(h + 1e-4); }
float gnoise(vec2 p, ivec2 cell) {
    ivec2 i = ivec2(floor(p)) + cell;
    vec2 f = fract(p), u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    float a = dot(gradAt(i), f), b = dot(gradAt(i + ivec2(1, 0)), f - vec2(1, 0));
    float c = dot(gradAt(i + ivec2(0, 1)), f - vec2(0, 1)), d = dot(gradAt(i + ivec2(1, 1)), f - vec2(1, 1));
    return 1.4142 * mix(mix(a, b, u.x), mix(c, d, u.x), u.y);
}
float gnoise(vec3 p, ivec3 cell) {
    ivec3 i = ivec3(floor(p)) + cell;
    vec3 f = fract(p), u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    float n000 = dot(gradAt(i), f), n100 = dot(gradAt(i + ivec3(1, 0, 0)), f - vec3(1, 0, 0));
    float n010 = dot(gradAt(i + ivec3(0, 1, 0)), f - vec3(0, 1, 0)), n110 = dot(gradAt(i + ivec3(1, 1, 0)), f - vec3(1, 1, 0));
    float n001 = dot(gradAt(i + ivec3(0, 0, 1)), f - vec3(0, 0, 1)), n101 = dot(gradAt(i + ivec3(1, 0, 1)), f - vec3(1, 0, 1));
    float n011 = dot(gradAt(i + ivec3(0, 1, 1)), f - vec3(0, 1, 1)), n111 = dot(gradAt(i + ivec3(1, 1, 1)), f - vec3(1, 1, 1));
    return 1.6 * mix(mix(mix(n000, n100, u.x), mix(n010, n110, u.x), u.y),
                     mix(mix(n001, n101, u.x), mix(n011, n111, u.x), u.y), u.z);
}

void main() {
    vec2 bakeUv = (gl_FragCoord.xy + uMargin + uShift) / uBakeSize;
    vec4 heat = texture(uHeat, bakeUv);
    vec4 where = texture(uPos, bakeUv);
    // Above the bed there is only air. Spare the grain and both noise
    // fields there, keeping the full lens, flame and smoke passes below.
    float H = heat.r;
    if (where.b >= 0.02) {
        vec2 bed = where.rg / max(where.b, 1e-3);
        // the fast shimmer of moving air over hot coal: stronger where the wind is
        float shimmer = gnoise(vec3(bed * 6.5, uShimmer.x), ivec3(0, 0, uWhole[0]))
                      + 0.6 * gnoise(vec3(bed * 15.0 + 9.0, uShimmer.y), ivec3(0, 0, uWhole[1]));
        H += shimmer * (0.022 + 0.10 * heat.g);
        if (uGrain.x > 0.0) {
            // ... and finer still, grain by grain, where the lens is sharp enough to show a grain: a coal's glow
            // is never even from close to, and a breath of air sets the whole face of it crawling. (The point's
            // height comes from where its line of sight meets its distance: an upright face has grain too.)
            float blur = uGrain.y * abs(1.0 - uGrain.z / where.a) * uRes.y;
            float sharp = where.b / (1.0 + 0.04 * blur * blur);
            if (sharp > 0.02) {
                float height = uCamY.x + ((gl_FragCoord.y + uShift.y - 0.5 * uRes.y) / uRes.y - uCamY.y) * bed.y / uGrain.w;
                vec2 q = bed + height * vec2(0.6, 0.8);
                // (two flat patterns creeping across each other: a third of the card's time of one that churns in place)
                float fine = gnoise(q * 34.0 + uCreep.xy, ivec2(uWhole[2], uWhole[3]))
                           + 0.7 * gnoise(q * 81.0 + 5.0 + uCreep.zw, ivec2(uWhole[4], uWhole[5]));
                H += fine * sharp * (0.050 + 0.11 * heat.g);
            }
        }
    }
    if (uTestHeat > 0.0) H = uTestHeat;
    float layer = clamp(H / uHeatMax, 0.0, 1.0) * (uLevels - 1.0);
    vec2 swim = heat.ba * uRes.y / uBakeSize;                     // the hot air's bending of the far bed
    // ... and the air's own plumes (air_gas.frag) bend whatever lies behind them: not the things at the lens
    vec2 haze = uAirOn.y > 0.0 ? textureLod(uBend, bakeUv, 0.0).rg : vec2(0.0);
    swim += haze * smoothstep(3.7, 6.0, min(where.a, 20.0)) * uRes.y / uBakeSize;
    vec3 c = fromP3(texture(uBasis, vec3(bakeUv + swim, (layer + 0.5) / uLevels)).rgb);       // kept in the monitor's primaries

    const vec3 flameLight = vec3(1.08, 0.50, 0.10);
    c += flameLight * dot(texture(uFlameLit, bakeUv).rgb, uFlameGlow);
    if (uFlameAny > 0.0) {
        vec2 p = (gl_FragCoord.xy + uShift - 0.5 * uRes) / uRes.y;
        vec3 matte = texture(uMatte, bakeUv).rgb;
        for (int k = 0; k < 6; k++) {
            if (uFlameTile[k].w <= 0.0) continue;
            vec3 flame = flameAt(p + haze * smoothstep(3.7, 6.0, uFlameTile[k].z), k);
            if (flame.r <= 0.0) continue;
            // the bed in front of it hides it: a baked, lens-soft edge for the near three; for the
            // rest the bed's depth, read a few times across the width of the lens's blur there
            float hidden = k < 3 ? matte[k] : 0.0;
            if (k >= 3) {
                vec2 r = uFlameBase[k].w * uRes.y / uBakeSize;
                float far = uFlameTile[k].z;
                hidden = (step(texture(uPos, bakeUv).a, far) * 2.0 + step(texture(uPos, bakeUv + vec2(r.x, 0.0)).a, far)
                        + step(texture(uPos, bakeUv - vec2(r.x, 0.0)).a, far) + step(texture(uPos, bakeUv + vec2(0.0, r.y)).a, far)
                        + step(texture(uPos, bakeUv - vec2(0.0, r.y)).a, far) + step(texture(uPos, bakeUv + 0.7 * r).a, far)
                        + step(texture(uPos, bakeUv - 0.7 * r).a, far)) / 8.0;
            }
            c += flame * (1.0 - hidden);
        }
    }
    if (uAirOn.x > 0.0) c += softRead(uSmoke, bakeUv).rgb;
    color = vec4(c, 1.0);
}
